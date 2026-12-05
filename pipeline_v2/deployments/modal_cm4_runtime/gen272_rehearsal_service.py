"""Pinned CPU-only delta gate after cancellation at gen272; no solver/model."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import uuid

from .delta_checkpoints import DeltaCheckpoints
from .checkpoints import digest
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,write_once
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.experiments.context_manager_v2 import citation_contract

RUN='cpu-delta-gen272-rehearsal-20261130-01'
STAGE='delta-gen272-rehearsal'
SOURCE_RUN='cpu-pre-effect-20261130-01'
GEN='9038e29d47d93866b277ad6ba9ae31b1b9c460b7612d9cb2ab606791e05f7b11'
BUNDLE='c80a9a091efc3d15d0c695c95db091343a3827feb5fa0e627d9fc95201dcf6f6'
DB='55944c44aae1a8a90275267051eed23a64d9c76e146b62e53d73e8df3f5cbcd1'
DB_BYTES=469667840
SOURCE_CALL='fc-01M8NZKJ9X62A5AVXFSWJPQEBH'
SOURCE_INPUT='in-01M8NZKJBB1RTYZ8GZR4KMVTK5'
EVENT_COUNT=2053
FILES=7046
BYTES=2010031338
OLD_REQUEST='31a15d6dcb71916526cfaa2d92d57d56b249218a60a8dd10f692a39b40ec89b5'
LAST_REQUEST='b1e586d976e5e40ab5be7fbe5143e3b4d8ddf0a64985eb57dd8cfa51fe556885'
GATE_KEY='delta-gen272-rehearsal:'+GEN
STATUS='PASS_CPU_DELTA_PERSIST_RESTORE_ACTUAL2053_EVENTS'


def validate_source_metadata(meta,*,latest=272,actual_sha256=None,seal=None):
    """Validate parsed metadata plus caller-verified source tip/hash/seal."""
    if (latest!=272 or actual_sha256!=GEN or seal!=GEN
            or meta.get('version')!='cm4-cloud-checkpoint-v1' or meta.get('ordinal')!=272
            or meta.get('reason')!='stage_failed'
            or meta.get('binding')!={'run_id':SOURCE_RUN,'bundle_sha256':BUNDLE}
            or not isinstance(meta.get('files'),dict) or len(meta['files'])!=FILES):
        raise ValueError('Pinned gen272 source metadata/tip/seal differs')
    total=0
    for name,info in meta['files'].items():
        # No paths from an unvalidated descriptor are ever opened.
        from .checkpoints import safe_relative
        safe_relative(name)
        if (not isinstance(info,dict) or type(info.get('bytes'))is not int or info['bytes']<0
                or not isinstance(info.get('sha256'),str) or not re.fullmatch('[0-9a-f]{64}',info['sha256'])):
            raise ValueError('Gen272 source descriptor differs')
        total+=info['bytes']
    if (total!=BYTES or meta['files'].get('work/native/session/events.sqlite3')!={'sha256':DB,'bytes':DB_BYTES}):
        raise ValueError('Gen272 source DB/inventory bytes differ')
    return meta


def validate_source_terminal(graph):
    """Only positive terminal evidence; missing children imply nothing."""
    rows=[]
    def visit(nodes,parent=None):
        for node in nodes:
            if isinstance(node,dict):
                row=dict(node);row.setdefault('parent_input_id',parent)
                children=row.pop('children',[])
            else:
                row={'function_call_id':node.function_call_id,'input_id':node.input_id,
                    'parent_input_id':parent,'status':getattr(node.status,'name',str(node.status))}
                children=node.children
            rows.append(row);visit(children,row['input_id'])
    visit(graph)
    roots=[row for row in rows if row.get('parent_input_id')is None]
    if (len(roots)!=1 or roots[0].get('function_call_id')!=SOURCE_CALL
            or roots[0].get('input_id')!=SOURCE_INPUT or roots[0].get('status')!='TERMINATED'
            or any(row.get('status')not in ('SUCCESS','FAILURE','TERMINATED')for row in rows)):
        raise ValueError('Exact cancelled source CPU terminal proof required; no resend')
    return rows


def validate_old_owner(owner):
    if (not isinstance(owner,dict) or set(owner)!={'run_id','bundle_id','stage','nonce'}
            or owner['run_id']!=SOURCE_RUN or owner['bundle_id']!=BUNDLE[:24]
            or owner['stage']!='continue-pre-effect' or not isinstance(owner['nonce'],str)
            or not re.fullmatch('[0-9a-f]{32}',owner['nonce'])):
        raise ValueError('Exact retained gen272 global owner required')
    return deepcopy(owner)


def _source(state_root):
    source=contained(Path(state_root),'runs/'+SOURCE_RUN)
    generations=source/'generations'
    ordinals=[int(p.stem)for p in generations.glob('*.json')if p.stem.isdigit()]
    path=generations/'00000000000000000272.json'
    raw=path.read_bytes();seal=path.with_suffix('.sha256').read_text().strip()
    meta=validate_source_metadata(json.loads(raw),latest=max(ordinals,default=-1),
        actual_sha256=sha256(raw).hexdigest(),seal=seal)
    return source,meta


def _blob(source,meta,name):
    info=meta['files'][name];path=contained(source/'blobs',info['sha256'])
    if path.stat().st_size!=info['bytes']or digest(path)!=info['sha256']:
        raise ValueError('Pinned gen272 source blob differs: '+name)
    return path


def _owners_snapshot(owners,source,meta):
    current=validate_old_owner(owners.get('global-cpu-owner'))
    ready=json.loads(_blob(source,meta,'work/pre-effect-ready.json').read_bytes())
    old=json.loads(_blob(source,meta,
        'work/pre-effect-source/restored/work/account-migration-ready.json').read_bytes())
    grant=ready['grant'];prior=old['grant']
    if (ready['status']!='PASS_PRE_EFFECT_CONTINUATION_SOURCE' or ready['manifest_sha256']!=BUNDLE
            or grant['value']['target_run_id']!=SOURCE_RUN or grant['value']['target_manifest_sha256']!=BUNDLE
            or grant['value']['allowance_reset']is not False or grant['value']['prior_grant']!=prior
            or grant['key']!='native-pre-effect:'+ready['source_checkpoint_sha256']
            or prior['value']['allowance_reset']is not False
            or owners.get(grant['key'])!=grant['value']or owners.get(prior['key'])!=prior['value']):
        raise ValueError('Retained source campaign grants differ')
    return {'global-cpu-owner':current,grant['key']:deepcopy(grant['value']),prior['key']:deepcopy(prior['value'])}


def summarize_rows(rows):
    events=[{'seq':seq,**json.loads(raw)}for seq,raw in rows]
    if len(events)!=EVENT_COUNT or [e['seq']for e in events]!=list(range(1,EVENT_COUNT+1)):
        raise ValueError('Gen272 source event sequence differs')
    state=RunState(events);usage=state.usage();receipt=state.receipts[OLD_REQUEST]
    if (usage['requests']!=515 or usage['actions']!=509 or state.pending_action or state.active_action
            or state.in_flight or state.final is not None or len(state.verified_pre_provider_aborts)!=1
            or OLD_REQUEST not in state.verified_pre_provider_aborts
            or receipt['status']!='unknown' or receipt['received_response']is not False
            or receipt['transport_metadata']['call_id']is not None
            or state.requests[OLD_REQUEST]['admitted_input_tokens']!=2325
            or state.requests[OLD_REQUEST]['output_token_cap']!=1024
            or usage['charged_input_tokens']-usage['reported_input_tokens']!=2325
            or usage['charged_output_tokens']-usage['reported_output_tokens']!=1024
            or usage['unresolved_unknown_receipts']!=0
            or state.last_receipt['request_id']!=LAST_REQUEST or state.last_receipt['seq']!=2051
            or events[-1]['kind']!='action_result' or events[-1].get('status')!='success'):
        raise ValueError('Gen272 clean action boundary/unknown reserve differs')
    projection=RuntimeSnapshot(None)
    for event in events:projection._apply(event,already_applied=False)
    context=next(e['cm_context']for e in reversed(events)if 'cm_context'in e)
    citation=citation_contract.reduce(context)
    if projection.state.usage()!=usage or citation_contract.reduce(projection.context)!=citation:
        raise ValueError('Gen272 full/incremental projection differs')
    return {'usage':usage,'citation':citation,'pending_action':None,'active_action':None,'in_flight':None,
        'final':None,'verified_pre_provider_aborts':deepcopy(state.verified_pre_provider_aborts),
        'canonical_prefix_sha256':projection.prefix_sha256}


def execute_rehearsal(bundle_id,run_id,*,manifest_path,manifest,owners,commit,scratch_factory,
        state_root=Path('/state'),terminal_loader=None):
    if run_id!=RUN or bundle_id!=digest(manifest_path)[:24]:
        raise ValueError('Exact gen272 CPU rehearsal namespace/bundle required')
    root=Path(__file__).resolve().parents[3]
    required={'pipeline_v2/deployments/modal_cm4_runtime/'+name for name in
        ('gen272_rehearsal_service.py','app.py','delta_checkpoints.py')}
    if not required<=set(manifest.get('code',{})):
        raise ValueError('CPU rehearsal implementation pins missing from manifest')
    for name,h in manifest['code'].items():
        if digest(contained(root,name))!=h:raise RuntimeError('Mounted CPU rehearsal code differs: '+name)
    source,meta=_source(state_root)
    if terminal_loader is None:
        import modal
        terminal_loader=lambda:modal.FunctionCall.from_id(SOURCE_CALL).get_call_graph()
    terminal=validate_source_terminal(terminal_loader())
    original_owners=_owners_snapshot(owners,source,meta)
    db_path=_blob(source,meta,'work/native/session/events.sqlite3')
    with closing(sqlite3.connect(db_path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True))as db:
        rows=db.execute('SELECT seq,record FROM events ORDER BY seq').fetchall()
        definitions=db.execute("SELECT type,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'").fetchall()
    before=summarize_rows(rows)
    target=contained(Path(state_root),'runs/'+run_id)
    if target.exists()and any(target.iterdir()):raise RuntimeError('Gen272 CPU rehearsal state already exists; collect same call')
    grant={'run_id':run_id,'bundle_id':bundle_id,'stage':STAGE,'source_generation_sha256':GEN,
        'source_call_id':SOURCE_CALL,'old_global_owner':original_owners['global-cpu-owner'],
        'nonce':uuid.uuid4().hex,'new_model_calls_authorized':0}
    if not owners.put(GATE_KEY,grant,skip_if_exists=True):
        raise RuntimeError('Gen272 CPU rehearsal already granted; collect same call, never resend')
    # Deliberately retain this grant on every outcome. Never pop the old owner.
    with scratch_factory(run_id)as temporary:
        scratch=Path(temporary);work=scratch/'work';db_path=work/'native/session/events.sqlite3';db_path.parent.mkdir(parents=True)
        schema=';'.join(sql for kind,sql in definitions if kind=='table')+';'+ ';'.join(sql for kind,sql in definitions if kind!='table')+';'
        cut=len(rows)-7
        with closing(sqlite3.connect(db_path))as db,db:
            db.executescript(schema);db.executemany('INSERT INTO events(seq,record)VALUES(?,?)',rows[:cut])
        cp=DeltaCheckpoints(target,{'work':work},commit,{'run_id':run_id,'bundle_sha256':digest(manifest_path)})
        measurements=[cp.write('gen272_rehearsal_base')]
        with closing(sqlite3.connect(db_path))as db,db:
            db.executemany('INSERT INTO events(seq,record)VALUES(?,?)',rows[cut:])
        for name in ('attempt','submitted','returned'):
            path=work/'fixtures'/(name+'.json');write_once(path,{'kind':'CPU_ONLY_FIXTURE','actual_model_call':False})
            measurements.append(cp.write('gen272_rehearsal_'+name,{'files':['work/fixtures/'+path.name],
                'databases':[],'stores':[],'writer_quiescent':True}))
        if any(row['metrics']['sqlite_backup_bytes']!=0 for row in measurements[1:]):
            raise RuntimeError('Gen272 normal barrier unexpectedly backed up full SQLite')
        restored=scratch/'restored'
        DeltaCheckpoints(target,{'work':restored},lambda:None,cp.binding).restore()
        with closing(sqlite3.connect((restored/'native/session/events.sqlite3').resolve().as_uri()+'?mode=ro&immutable=1',uri=True))as db:
            actual=db.execute('SELECT seq,record FROM events ORDER BY seq').fetchall()
        if actual!=rows or summarize_rows(actual)!=before:
            raise RuntimeError('Gen272 delta restore changed raw rows/state/projection')
        _,after_meta=_source(state_root)
        if after_meta!=meta or _owners_snapshot(owners,source,meta)!=original_owners or owners.get(GATE_KEY)!=grant:
            raise RuntimeError('Gen272 source/owner/grants changed during CPU rehearsal')
        value={'status':STATUS,'bundle_id':bundle_id,'run_id':run_id,'stage':STAGE,
            'source_generation_sha256':GEN,'source_db_sha256':DB,'events':EVENT_COUNT,
            'usage':before['usage'],'citation_summary':before['citation'],'raw_rows_exact':True,
            'state_projection_exact':True,'source_terminal':terminal,'checkpoints':measurements,
            'source_and_old_owners_unchanged':True,'grant_key':GATE_KEY,'grant_retained':True,
            'new_model_calls':0,'new_solver_function_inputs':0,'CPU_function_inputs':1,
            'billing_known':False,'semantics_assessed':False,
            'not_assessed':'Preemption/restart across containers; actual solver/model or GPU utilization.'}
        write_once(target/'rehearsal-result.json',value);commit()
    return value
