"""Explicit one-shot decision B. This is risk authorization, never an unsent proof."""
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from .contracts import read
from .engine import signature
from .legacy_snapshot import digest
from .reconciliation_proof import request_id

DECISION_COMMIT = '6e27bef41056691b3b36f9559cc7b04dd6cc82be'
APPROVED = {
    'parent_commit': '015320c97da5db8afffd6f503ea78fed656d6b94',
    'run_id': 'PROD_CONTINUE_C74BFD', 'query_case_id': '028250.txt', 'variant': 'BASELINE',
    'search_query_id': 'aeb75026889a1d6d75c788b09a098269aa71995e70d6378765725768057b3cf2',
    'logical_id': 'c4052ebb8d6c6f6ac866233721f2afe398d1ba30287345e5df9d89fdb829467c',
    'attempt_id': '4266aac9d0fc42a1aabe0a30dd512143',
    'request_id': 'e16998d684c17a7a69f426f90b2fc57bf09b63f47ea8d8d0251487a1cb435b17',
    'manifest_sha256': '281ef0c42e32aefea9a063548697f4a9d9c16e15f0fa6a50737385b8ad080615',
    'checkpoint_sha256': 'cf003c0ac739f20ff46a58e830c66415d7af9bc579075c597e231306b9df7553',
    'bundle_sha256': '72ef6d3cf55eabb6d25f9ee88fd9360d6c34f08e902744ce7a2939830ed58ec6',
    'intent_sha256': 'd2118bbabc21acd7c6268e9dc7adff5c99fb7e07e01150673fc9dc0e73f09e0e',
}
# All real paths, including proof, must converge on this external authority.
REAL_REGISTRY_ROOT = Path.home()/'.codex'/'cm4-b2-continuation-registry'

def enforce_real_registry(state):
    if state['bundle']['mode']=='mock':
        expected=Path(state['snapshot']).resolve().parent/'registry'
        if Path(state['policy']['registry_root']).resolve()!=expected:
            raise ValueError('Synthetic parent requires fixed sibling registry root')
    if state['bundle']['mode']=='real' and state['unresolved'][0]['id']==APPROVED['attempt_id']:
        state['parent_key']=fingerprint([APPROVED['parent_commit'],APPROVED['bundle_sha256'],'2554255173f3bafddd47558c88e9d2f1132f6cdd07111dbee4adca3918159f61'])
        if Path(state['policy']['registry_root']).resolve()!=REAL_REGISTRY_ROOT.resolve():
            raise ValueError('Approved parent requires fixed canonical registry root')

def decision(config,state):
    options=config['replacement_b']
    if options.get('mode')=='real':return real_decision(config,state)
    if set(options)!={'mode','reconciliation'}:
        raise ValueError('Unexpected replacement configuration')
    if options['mode']!=state['bundle']['mode']:
        raise ValueError('Mock and real replacement modes cannot be mixed')
    if options['mode']=='real':
        return real_decision(config,state)
    if options['mode']!='mock':raise ValueError('Unknown replacement mode')
    if config.get('proof'):raise ValueError('Choose proof recovery or B, never both')
    row=state['unresolved'][0];arm=state['arms'][row['logical']]
    path=Path(options['reconciliation']).resolve();record=read(path)
    expected={
        'schema':'CM4_REPLACEMENT_MOCK_V1','mode':'mock','decision_commit':DECISION_COMMIT,
        'parent_digest':state['parent_digest'],'parent_key':state['parent_key'],
        'attempt_id':row['id'],'logical_id':row['logical'],
        'request_id':request_id(arm,state['bundle']['scorer']),
        'registry_root':str(Path(state['policy']['registry_root']).resolve()),
        'writer_stopped':True,'backend_checked':True,'active':False,
        'admission_found':False,'submission_found':False,'receipt_found':False,
    }
    if record!=expected:raise ValueError('Replacement reconciliation binding/state mismatch')
    directory=Path(state['snapshot'])/state['manifest']['measurement']/'attempts'/row['id']
    if {p.name for p in directory.iterdir()}!={'intent.json'} or row['state']!='INTENT':
        raise ValueError('B requires isolated INTENT; use recovery for receipt or call')
    if path.is_relative_to(Path(state['snapshot'])):raise ValueError('Reconciliation must be external')
    return {'status':'REPLACEMENT_AUTHORIZED','evidence_binding':digest(path),
            'decision_commit':DECISION_COMMIT,'replacement_for':row['id'],
            'original_usage':'UNKNOWN','selected_winner':'replacement'}

def intent(state,resolution,logical,attempt,reservation):
    value={'logical_id':logical,'attempt_id':attempt,'reservation':reservation}
    if resolution['status']=='REPLACEMENT_AUTHORIZED' and logical==state['unresolved'][0]['logical']:
        value.update(replacement_for=state['unresolved'][0]['id'],decision_commit=DECISION_COMMIT,
                     signature=signature(state['arms'][logical],state['bundle']))
    return value

def real_audit(config):
    """Normalize only the exact approved capture; no writes to source or working DB."""
    import csv,json,sqlite3,shutil,tempfile
    from .legacy_snapshot import audit,file_inventory,LEGACY_COMMIT
    options=config['replacement_b']
    required={'mode','reconciliation','snapshot_manifest','checkpoint'}
    if set(options)!=required:raise ValueError('Real B configuration schema mismatch')
    if digest(options['snapshot_manifest'])!=APPROVED['manifest_sha256'] or digest(options['checkpoint'])!=APPROVED['checkpoint_sha256']:
        raise ValueError('Approved capture/checkpoint hash mismatch')
    capture=read(options['snapshot_manifest']);checkpoint=read(options['checkpoint'])
    if capture['source_commit']!=LEGACY_COMMIT or capture['file_count']!=726 or capture['total_bytes']!=457368030:
        raise ValueError('Approved capture metadata differs')
    snapshot=Path(config['snapshot']).resolve()
    entries=capture['files'];files={}
    for entry in entries:
        relative=Path(entry['relpath'])
        if relative.is_absolute() or '..' in relative.parts or relative.as_posix() in files:
            raise ValueError('Duplicate/unsafe capture file')
        path=snapshot/relative
        if path.stat().st_size!=entry['size']:raise ValueError('Capture file size mismatch')
        files[relative.as_posix()]=entry['sha256']
    if len(files)!=726 or sum((snapshot/name).stat().st_size for name in files)!=457368030 or file_inventory(snapshot)!=files:
        raise ValueError('Complete capture inventory mismatch')
    if digest(snapshot/'b2_bundle.json')!=APPROVED['bundle_sha256']:
        raise ValueError('Approved bundle mismatch')
    intent=snapshot/'measurement/attempts'/APPROVED['attempt_id']/'intent.json'
    if digest(intent)!=APPROVED['intent_sha256']:raise ValueError('Approved original INTENT mismatch')
    if checkpoint['source_measurement_untouched'] is not True:raise ValueError('Parent mutation reported')
    inventory=read(config['inventory'])
    scopes=inventory['scopes']
    fields=('run_id','query_case_id','search_query_id','need_id')
    scopes=sorted(scopes,key=lambda r:tuple(r[k] for k in fields))
    if any(set(r)!=set(fields) for r in scopes) or fingerprint({'scopes':scopes})!='2554255173f3bafddd47558c88e9d2f1132f6cdd07111dbee4adca3918159f61':
        raise ValueError('Pinned independent inventory differs')
    # Temporary adapter metadata contains no new authority; original byte hashes above are fixed.
    with tempfile.TemporaryDirectory(prefix='r27e1-adapter-') as tmp:
        tmp=Path(tmp);copy=tmp/'dbcopy';shutil.copytree(snapshot/'measurement',copy)
        if file_inventory(snapshot)!=files:raise ValueError('Capture changed while copying')
        db=sqlite3.connect((copy/'journal.sqlite3').as_uri()+'?mode=ro',uri=True)
        try:
            if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('SQLite integrity failed')
            original=json.loads(db.execute('SELECT value FROM manifest').fetchone()[0])
        finally:db.close()
        bundle=read(snapshot/'b2_bundle.json')
        def write(name,value):
            path=tmp/name;path.write_text(json.dumps(value,sort_keys=True),encoding='utf-8');return path
        inv=write('inventory.json',{'scopes':scopes})
        manifest=write('capture.json',dict(parent_commit=LEGACY_COMMIT,files=files,parent_digest=fingerprint(files),bundle='b2_bundle.json',measurement='measurement',inventory_sha256=digest(inv)))
        policy=dict(capture_sha256=digest(manifest),inventory_sha256=digest(inv),bundle_sha256=APPROVED['bundle_sha256'],parent_commit=LEGACY_COMMIT,
            scorer=bundle['scorer'],mode='real',registry_root=str(REAL_REGISTRY_ROOT.resolve()),issuers={},
            legacy_code=original['code'],legacy_reused_sources=original['reused_sources'],expected_counts=dict(success=100,aliases=23,unresolved=1,pending=29))
        state=audit(snapshot,manifest,inv,write('policy.json',policy))
    state['policy_path']=str(Path(options['snapshot_manifest']).resolve())
    return state

def real_decision(config,state):
    options=config['replacement_b'];row=state['unresolved'][0];arm=state['arms'][row['logical']]
    if row['id']!=APPROVED['attempt_id'] or row['logical']!=APPROVED['logical_id'] or request_id(arm,state['bundle']['scorer'])!=APPROVED['request_id']:
        raise ValueError('Approved replacement request identity differs')
    if any(arm[key]!=APPROVED[key] for key in ('run_id','query_case_id','search_query_id','variant')):
        raise ValueError('Approved replacement arm differs')
    if config.get('proof'):raise ValueError('B cannot be combined with proof')
    record=read(options['reconciliation'])
    expected=dict(schema='CM4_REPLACEMENT_REAL_V1',mode='real',decision_commit=DECISION_COMMIT,
        manifest_sha256=APPROVED['manifest_sha256'],checkpoint_sha256=APPROVED['checkpoint_sha256'],
        parent_digest=state['parent_digest'],attempt_id=row['id'],logical_id=row['logical'],request_id=APPROVED['request_id'],
        registry_root=str(REAL_REGISTRY_ROOT.resolve()),writer_stopped=True,backend_checked=True,active=False,
        admission_found=False,submission_found=False,receipt_found=False)
    expected['conclusion']='INTENT_ONLY_UNKNOWN_ACCEPTED_B'
    limitations=record.get('coverage_limitations')
    if not isinstance(limitations,list) or not limitations or any(not isinstance(v,str) or not v for v in limitations):
        raise ValueError('Explicit backend coverage limitations required')
    expected['coverage_limitations']=limitations
    for key in ('checked_utc','evidence_refs'):
        expected[key]=record.get(key)
    expected.update(runner_stopped=True,registry_checked=True,call_id_found=False)
    from datetime import datetime,timezone
    stamp=record.get('checked_utc')
    if not isinstance(stamp,str) or not stamp.endswith('Z'):
        raise ValueError('Fresh reconciliation UTC timestamp required')
    when=datetime.fromisoformat(stamp.replace('Z','+00:00'))
    generated=read(options['snapshot_manifest'])['generated_utc']
    if when<datetime.fromisoformat(generated.replace('Z','+00:00')):
        raise ValueError('Reconciliation predates capture')
    if when>datetime.now(timezone.utc):raise ValueError('Reconciliation timestamp is in the future')
    refs=record.get('evidence_refs')
    if not isinstance(refs,dict) or not refs:raise ValueError('AG reconciliation evidence references required')
    for name,checksum in refs.items():
        if digest(name)!=checksum:raise ValueError('AG fresh evidence reference changed')
    for key,value in expected.items():
        if isinstance(value,bool) and type(record.get(key)) is not bool:
            raise ValueError('Reconciliation statuses require JSON booleans')
    if record!=expected:raise ValueError('Fresh AG reconciliation differs; collect or stop')
    from .contracts import costs
    if costs(arm)['pairs']!=89 or costs(arm)['batches']!=12 or costs(arm)['tokens']!=39735 or sum(arm['pair_tokens'])!=25219:
        raise ValueError('Approved interrupted reservation differs')
    counts={variant:sum(r['state']=='SUCCESS' and state['arms'][r['logical']]['variant']==variant for r in state['rows']) for variant in ('BASELINE','PROPOSITION','CONTEXT')}
    if counts!={'BASELINE':41,'PROPOSITION':40,'CONTEXT':19}:raise ValueError('Physical parent variant counters differ')
    if sum(v['receipt']['input_tokens'] for k,v in state['success'].items() if 'alias_of' not in v)!=2824552:
        raise ValueError('Physical parent raw usage differs')
    directory=Path(state['snapshot'])/'measurement/attempts'/row['id']
    if {p.name for p in directory.iterdir()}!={'intent.json'} or row['state']!='INTENT':
        raise ValueError('Original request requires recovery, not B')
    resolution=dict(status='REPLACEMENT_AUTHORIZED',evidence_binding=digest(options['reconciliation']),decision_commit=DECISION_COMMIT,
                replacement_for=row['id'],original_usage='UNKNOWN',selected_winner='replacement')
    validate_real_forecast(state,resolution)
    return resolution

def validate_real_forecast(state,resolution):
    from .continuation import forecast
    plan=forecast(state,resolution)
    expected={'requests':24,'pairs':1827,'batches':242,'tokens':1005272,'attempts':24,'retries':0}
    if plan['remaining_reservations']!=expected or plan['remaining_aliases']!=6 or plan['raw_tokens']!=765476:
        raise ValueError('Approved remaining B counters differ')
    variants={v:sum(a['variant']==v and a['action']!='ALIAS' for a in plan['per_arm']) for v in ('BASELINE','PROPOSITION','CONTEXT')}
    if variants!={'BASELINE':10,'PROPOSITION':10,'CONTEXT':4}:raise ValueError('Remaining variant allocation differs')
    for key,value in {'requests':100,'pairs':7610,'batches':998,'tokens':3891263}.items():
        if plan['parent_completed'][key]!=value:raise ValueError('Completed parent counters differ')
