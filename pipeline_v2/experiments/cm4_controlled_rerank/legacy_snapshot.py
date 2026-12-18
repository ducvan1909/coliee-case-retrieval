"""Read-only, externally anchored legacy snapshot validation."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import json, shutil, sqlite3, tempfile, subprocess
from functools import lru_cache
from pipeline_v2.agent_harness.contracts import fingerprint
from .contracts import read, validate, logical_id, costs
from .engine import receipt_valid, signature

LEGACY_COMMIT = '015320c97da5db8afffd6f503ea78fed656d6b94'

@lru_cache(maxsize=1)
def audited_source_hashes():
    """Known immutable Git object source, not caller-declared code provenance."""
    from .engine import REUSED_SOURCE_PATHS
    repo=Path(__file__).resolve().parents[3]
    package='pipeline_v2/experiments/cm4_controlled_rerank/'
    names=[name+'.py' for name in ('__init__','__main__','cli','contracts','engine','evaluation','importer','transport')]
    def variants(path):
        raw=subprocess.check_output(['git','show',LEGACY_COMMIT+':'+path],cwd=repo)
        return {sha256(raw).hexdigest(),sha256(raw.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')).hexdigest()}
    return ({name:variants(package+name) for name in names},
            {path:variants(path) for path in REUSED_SOURCE_PATHS})

def verify_source_anchor(policy):
    for field,expected in zip(('legacy_code','legacy_reused_sources'),audited_source_hashes()):
        declared=policy[field]
        if set(declared)!=set(expected) or any(declared[key] not in expected[key] for key in expected):
            raise ValueError('Legacy source differs from audited immutable commit')


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()

def canonical(path):
    return str(Path(path).resolve()).casefold()

def contained(path, root):
    return Path(path).resolve().is_relative_to(Path(root).resolve())

def file_inventory(root):
    root = Path(root).resolve()
    result = {}
    for path in root.rglob('*'):
        if path.is_symlink() or path.resolve().parent != path.parent.resolve():
            raise ValueError('Snapshot links forbidden')
        if path.is_file():
            result[path.relative_to(root).as_posix()] = digest(path)
    return result

def old_signature(arm, bundle):
    return fingerprint([{k: arm[k] for k in (
        'run_id','query_case_id','search_query_id','need_id','query_sha256',
        'documents_sha256','passages','pair_tokens')}, bundle['scorer'],bundle['mode']])

def lineage(arm):
    for name in ('preparation_binding','original_preparation_binding','admission_sha256'):
        value=arm.get(name)
        if not isinstance(value,str) or len(value)!=64 or any(c not in '0123456789abcdef' for c in value.lower()):
            raise ValueError('Missing independently bound lineage: '+name)
    if arm.get('new_mapping_status')!='VERIFIED_PRE_SEND':
        raise ValueError('Unverified pre-send mapping')

def validate_receipt(receipt,arm,logical,attempt,bundle,directory=None):
    receipt_valid(receipt,arm,logical,attempt,bundle,directory)
    expected=fingerprint([bundle['scorer'][k] for k in ('app_name','model','revision','instruction','max_tokens','batch_size','function_id')]+[arm['query'],arm['documents']])
    if ('request_id' in receipt or bundle['mode']=='real') and receipt.get('request_id')!=expected:
        raise ValueError('Receipt request fingerprint mismatch')


def audit(snapshot, manifest_path, inventory_path, policy_path):
    """Never open a parent database. Only a complete temporary working copy."""
    snapshot=Path(snapshot).resolve()
    policy_path=Path(policy_path).resolve()
    if contained(policy_path,snapshot):
        raise ValueError('Trust policy must be external')
    policy=read(policy_path); manifest=read(manifest_path); inventory=read(inventory_path)
    verify_source_anchor(policy)
    if digest(manifest_path)!=policy['capture_sha256'] or digest(inventory_path)!=policy['inventory_sha256']:
        raise ValueError('External snapshot/inventory anchor mismatch')
    if policy['parent_commit']!=LEGACY_COMMIT or manifest['parent_commit']!=LEGACY_COMMIT:
        raise ValueError('Unsupported parent commit')
    if manifest['inventory_sha256']!=policy['inventory_sha256']:
        raise ValueError('Capture inventory mismatch')
    files=file_inventory(snapshot)
    if files!=manifest['files']:
        raise ValueError('Snapshot file inventory mismatch (including WAL/artifacts)')
    if fingerprint(files)!=manifest['parent_digest']:
        raise ValueError('Parent digest mismatch')
    for name in ('bundle','measurement'):
        relative=Path(manifest[name])
        if relative.is_absolute() or '..' in relative.parts or not contained(snapshot/relative,snapshot):
            raise ValueError('Unsafe snapshot relative path')
    bundle=read(snapshot/manifest['bundle'])
    if digest(snapshot/manifest['bundle'])!=policy['bundle_sha256']:
        raise ValueError('Bundle anchor mismatch')
    if bundle['scorer']!=policy['scorer'] or bundle['mode']!=policy['mode']:
        raise ValueError('Parent scorer/mode mismatch')
    validate(bundle)
    arms={logical_id(a,bundle['scorer']):a for a in bundle['arms']}
    scopes={tuple(a[k] for k in ('run_id','query_case_id','search_query_id','need_id')) for a in bundle['arms']}
    expected={tuple(a[k] for k in ('run_id','query_case_id','search_query_id','need_id')) for a in inventory['scopes']}
    if len(inventory['scopes'])!=51 or len(expected)!=51 or scopes!=expected or len(arms)!=153:
        raise ValueError('Independent B2 inventory mismatch')
    if any({a['variant'] for a in bundle['arms'] if tuple(a[k] for k in ('run_id','query_case_id','search_query_id','need_id'))==scope}!={'BASELINE','PROPOSITION','CONTEXT'} for scope in scopes):
        raise ValueError('B2 requires complete triples')
    for arm in arms.values():
        lineage(arm)
    measurement=snapshot/manifest['measurement']
    if not contained(measurement,snapshot):
        raise ValueError('Measurement outside snapshot')
    with tempfile.TemporaryDirectory(prefix='r27e-read-copy-') as tmp:
        copy=Path(tmp)/'snapshot'
        shutil.copytree(snapshot,copy)
        if file_inventory(snapshot)!=files or file_inventory(copy)!=files:
            raise ValueError('Snapshot changed during copy')
        dbpath=copy/manifest['measurement']/'journal.sqlite3'
        db=sqlite3.connect(dbpath.as_uri()+'?mode=ro',uri=True)
        db.row_factory=sqlite3.Row
        try:
            if db.execute('PRAGMA integrity_check').fetchall()[0][0]!='ok':
                raise ValueError('SQLite integrity failed')
            saved=db.execute('SELECT value FROM manifest').fetchall()
            if len(saved)!=1:
                raise ValueError('Invalid parent manifest')
            original=json.loads(saved[0]['value'])
            if original['commit']!=LEGACY_COMMIT or original['bundle']!=fingerprint(bundle) or original['version']!=bundle['version'] or original['code']!=policy['legacy_code'] or original.get('reused_sources')!=policy['legacy_reused_sources']:
                raise ValueError('Legacy journal manifest binding')
            rows=[dict(r) for r in db.execute('SELECT * FROM attempts ORDER BY rowid')]
            aliases=[dict(r) for r in db.execute('SELECT * FROM aliases')]
        finally:
            db.close()
    if file_inventory(snapshot)!=files:
        raise ValueError('Parent changed during audit')
    sensitive={'intent.json','admission.json','submission.json','raw_receipt.json','server_receipt.json','result.json','failure.json'}
    for path in snapshot.rglob('*'):
        if path.is_file() and path.name in sensitive and not contained(path,measurement/'attempts'):
            raise ValueError('Orphan dispatch artifact outside attempt tree')
    ids=set();logical_attempts=set();calls=set();success={};unresolved=[]
    directories={p.name for p in (measurement/'attempts').iterdir() if p.is_dir()} if (measurement/'attempts').exists() else set()
    if directories!={r['id'] for r in rows}:
        raise ValueError('Orphan/missing attempt artifact')
    for row in rows:
        attempt=row['id']; logical=row['logical']
        if not isinstance(attempt,str) or len(attempt)!=32 or any(c not in '0123456789abcdef' for c in attempt) or attempt in ids or logical in logical_attempts or logical not in arms:
            raise ValueError('Duplicate/foreign legacy attempt')
        ids.add(attempt);logical_attempts.add(logical)
        arm=arms[logical]; lineage(arm)
        directory=measurement/'attempts'/attempt
        reservation=costs(arm)
        if read(directory/'intent.json')!={'logical_id':logical,'attempt_id':attempt,'reservation':reservation} or json.loads(row['reservation'])!=reservation:
            raise ValueError('Legacy intent/reservation mismatch')
        if row['state']=='SUCCESS':
            path=directory/'raw_receipt.json'
            if digest(path)!=row['receipt_sha']:
                raise ValueError('Legacy receipt checksum mismatch')
            receipt=read(path)
            validate_receipt(receipt,arm,logical,attempt,bundle,directory)
            call=receipt['call_id']
            if call in calls:raise ValueError('Duplicate backend call ID')
            calls.add(call);success[logical]={'receipt':receipt,'attempt_id':attempt,'origin':'parent','receipt_sha256':digest(path)}
        elif row['state'] in ('INTENT','UNKNOWN'):
            unresolved.append(row)
        else:
            raise ValueError('Unsupported legacy attempt state')
    alias_targets=set()
    row_by_id={r['id']:r for r in rows}
    for alias in aliases:
        target=alias['logical'];source=row_by_id.get(alias['source_attempt'])
        if target in logical_attempts or target in alias_targets or target not in arms or not source or source['state']!='SUCCESS':
            raise ValueError('Invalid legacy alias source/target')
        original_source=source['logical']
        if old_signature(arms[target],bundle)!=alias['signature'] or old_signature(arms[original_source],bundle)!=alias['signature']:
            raise ValueError('Legacy alias signature mismatch')
        lineage(arms[target]);lineage(arms[original_source])
        if signature(arms[target],bundle)!=signature(arms[original_source],bundle):
            raise ValueError('Legacy alias lacks current lineage equivalence')
        alias_targets.add(target);success[target]={**success[original_source],'alias_of':original_source}
    pending=set(arms)-set(success)-logical_attempts
    counts={'success':len(rows)-len(unresolved),'aliases':len(aliases),'unresolved':len(unresolved),'pending':len(pending)}
    if counts!=policy['expected_counts'] or counts!={'success':100,'aliases':23,'unresolved':1,'pending':29}:
        raise ValueError('Unexpected parent state counts/rollback')
    return dict(snapshot=str(snapshot),manifest=manifest,policy=policy,policy_path=str(policy_path),
        policy_sha256=digest(policy_path),inventory=inventory,bundle=bundle,arms=arms,rows=rows,aliases=aliases,
        success=success,unresolved=unresolved,pending=sorted(pending),parent_digest=manifest['parent_digest'],
        parent_key=fingerprint([LEGACY_COMMIT,policy['bundle_sha256'],policy['inventory_sha256']]),
        counts=counts)

