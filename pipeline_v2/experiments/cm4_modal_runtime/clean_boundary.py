"""Continue the sealed gen272 clean boundary without repeating an old effect."""
from copy import deepcopy
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3

from pipeline_v2.agent_harness.contracts import encode,fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.checkpoint_tracking import file_written
from pipeline_v2.deployments.modal_cm4_runtime import gen272_rehearsal_service as source
from .bundle import contained,digest,read_json

VERSION='cm4-clean-boundary-continuation-v1'
CONTRACT_VERSION='cm4-clean-boundary-source-v1'
GATE_RESULT='eb46b95efc285c0382586b1132f5e055423aa3fb38c69a5cdb68d0b1c6669895'
GATE_BUNDLE='d550b50cf3ed4653c7478bc228d0da2749122443238180f741c568d91cec9a9d'
GATE_CALL='fc-01M8PKZE7MFAWRYE7MCGDSXSKK'
BACKEND=('pipeline_v2/deployments/modal_cm4_runtime/delta_checkpoints.py','pipeline_v2/checkpoint_tracking.py',
    'pipeline_v2/agent_harness/ledger.py','pipeline_v2/experiments/cm4_modal_runtime/bundle.py',
    'pipeline_v2/experiments/context_manager_v1/core.py')
EVIDENCE_NAMES=('source-manifest.json','gate/result.json','gate/gate-validation.json','gate/submission.json',
    'gate/admission.json','gate/manifest.json')


def require(ok,message):
    if not ok:raise ValueError('Clean-boundary source: '+message)


def read_events(path):
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro&immutable=1',uri=True))as db:
        return [{'seq':seq,**json.loads(raw)}for seq,raw in db.execute('SELECT seq,record FROM events ORDER BY seq')]


def verify_gate(root,evidence):
    root,evidence=Path(root),Path(evidence)
    require(digest(evidence/'gate/result.json')==GATE_RESULT,'exact cloud gate result')
    result=read_json(evidence/'gate/result.json');gate=result['result'];sub=read_json(evidence/'gate/submission.json')
    validation=read_json(evidence/'gate/gate-validation.json')
    require(validation['status']=='PASS_GEN272_CPU_GATE_RESULT_BINDING' and validation['result_sha256']==GATE_RESULT
        and validation['source_generation_sha256']==source.GEN and validation['bundle_id']==GATE_BUNDLE[:24]
        and validation['solver_execution_authorized']is False,'gate validation')
    require(sub=={'call_id':GATE_CALL,'run_id':source.RUN,'bundle_id':GATE_BUNDLE[:24],'stage':source.STAGE}
        and result['receipt']['call_id']==GATE_CALL and result['receipt']['request_id']==source.RUN,'gate call binding')
    require(gate['status']==source.STATUS and gate['source_generation_sha256']==source.GEN and gate['source_db_sha256']==source.DB
        and gate['bundle_id']==GATE_BUNDLE[:24] and gate['run_id']==source.RUN and gate['events']==2053
        and gate['new_model_calls']==gate['new_solver_function_inputs']==0 and gate['CPU_function_inputs']==1
        and gate['raw_rows_exact']is True and gate['state_projection_exact']is True
        and gate['source_and_old_owners_unchanged']is True,'cloud persist/restore scope')
    require(len(gate['checkpoints'])==4 and all(x['metrics']['sqlite_backup_bytes']==0 for x in gate['checkpoints'][1:])
        and sum(x['metrics']['tail_rows']for x in gate['checkpoints'][1:])==7,'actual suffix and normal barriers')
    require(digest(evidence/'gate/manifest.json')==GATE_BUNDLE,'tested bundle manifest')
    tested=read_json(evidence/'gate/manifest.json')
    for name in BACKEND:require(digest(contained(root,name))==tested['code'][name],'tested backend changed: '+name)
    admission=read_json(evidence/'gate/admission.json');owner=source.validate_old_owner(admission['old_global_owner'])
    require(admission['source_generation_sha256']==source.GEN and admission['bundle_id']==GATE_BUNDLE[:24]
        and admission['run_id']==source.RUN and admission['stage']==source.STAGE,'gate admission')
    return owner


def inspect_source(root,envelope,evidence):
    root,envelope,evidence=map(Path,(root,envelope,evidence));work=envelope/'restored/work'
    require(digest(envelope/'generation.json')==(envelope/'generation.sha256').read_text().strip()==source.GEN,'source generation seal')
    meta=read_json(envelope/'generation.json')
    source.validate_source_metadata(meta,actual_sha256=source.GEN,seal=source.GEN)
    def verified(name):
        path=contained(envelope/'restored',name);info=meta['files'][name]
        require(path.stat().st_size==info['bytes']and digest(path)==info['sha256'],'source file: '+name)
        return path
    old_owner=verify_gate(root,evidence)
    require(digest(evidence/'source-manifest.json')==source.BUNDLE,'source manifest')
    source_manifest=read_json(evidence/'source-manifest.json');spec=read_json(verified('work/cloud-spec.json'))
    require(spec['manifest_sha256']==source.BUNDLE and spec['code']==source_manifest['code'],'source spec lineage')
    db=verified('work/native/session/events.sqlite3');require(digest(db)==source.DB,'source DB')
    events=read_events(db);state=RunState(events);usage=state.usage()
    require(len(events)==2053 and [e['seq']for e in events]==list(range(1,2054)),'event prefix')
    require(usage['requests']==515 and usage['actions']==509 and not state.in_flight and not state.pending_action
        and not state.active_action and state.final is None,'clean action boundary')
    require(events[1696]['kind']=='request_aborted_before_provider' and events[1696]['request_id']==source.OLD_REQUEST
        and usage['verified_pre_provider_abort_requests']==1 and usage['unknown_receipts']==1
        and usage['unresolved_unknown_receipts']==0,'original abort/unknown preserved')
    require(usage['charged_input_tokens']==2296777 and usage['charged_output_tokens']==52664
        and usage['reported_input_tokens']==2294452 and usage['reported_output_tokens']==51640,'cumulative conservative charge')
    require(state.last_receipt['request_id']==source.LAST_REQUEST and state.last_receipt['status']=='success'
        and events[-1]['seq']==2053 and events[-1]['kind']=='action_result' and events[-1]['status']=='success','completed last action')
    caps=spec['controller_budget'];require(caps['max_requests']-usage['requests']==814 and caps['max_actions']-usage['actions']==815,'finite remaining controller allowance')
    ready=read_json(verified('work/pre-effect-ready.json'));prior=read_json(verified('work/pre-effect-source/restored/work/account-migration-ready.json'))
    require(ready['manifest_sha256']==source.BUNDLE and ready['grant']['value']['prior_grant']==prior['grant'],'grant lineage')
    helpers=[name for name in meta['files']if name.startswith(('work/helper-rpc/','work/waves/','work/helper-allowance.json'))]
    for name in helpers:verified(name)
    campaign=deepcopy(spec['campaign']);require(campaign['known_input_tokens']==2840156 and campaign['known_output_tokens']==58592,'prior known floor')
    campaign.update(known_input_tokens=3217108,known_output_tokens=65845,
        charged_controller_slots=campaign['charged_controller_slots']+89,
        remaining_child_allowance={'controller':814,'embedding':7,'reranker':8})
    return {'source_spec':spec,'controller_baseline':usage,'campaign':campaign,'events':events,
        'old_owner':old_owner,'source_grants':[ready['grant'],prior['grant']],
        'proof':{'generation':272,'source_generation_sha256':source.GEN,'db_sha256':source.DB,'events':2053,
            'events_sha256':fingerprint(events),'usage':usage,'last_completed_action_seq':2053,
            'old_owner':old_owner,'new_abort_event_needed':False,'helper_files':len(helpers),
            'gate_result_sha256':GATE_RESULT,'evidence':{n:digest(contained(evidence,n))for n in EVIDENCE_NAMES}}}


def source_contract_from(value):
    return {'version':CONTRACT_VERSION,'source_checkpoint_sha256':source.GEN,'source_manifest_sha256':source.BUNDLE,
        'source_db_sha256':source.DB,'source_run_id':source.SOURCE_RUN,'source_cpu_call_id':source.SOURCE_CALL,
        'source_generation':272,'source_event_count':2053,'source_usage':value['controller_baseline'],
        'source_proof_sha256':fingerprint(value['proof']),'source_old_owner':value['old_owner'],
        'source_grants':value['source_grants'],'gate_result_sha256':GATE_RESULT}


def source_contract(root,envelope,evidence):return source_contract_from(inspect_source(root,envelope,evidence))


def verified_source(root,envelope,evidence,contract):
    value=inspect_source(root,envelope,evidence)
    require(contract==source_contract_from(value),'exact source contract')
    return value


def continued_spec(root,manifest_path,workdir,envelope,evidence,contract,*,authorized=False):
    manifest=read_json(manifest_path);value=verified_source(root,envelope,evidence,contract)
    spec=deepcopy(value['source_spec'])
    for key in ('recovery','migration','account_migration','pre_effect','clean_boundary'):spec.pop(key,None)
    spec.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'),checkpoint_format='delta-v1',manifest_sha256=digest(manifest_path),
        code=manifest['code'],campaign=value['campaign'],allow_provider_execution=bool(authorized),
        clean_boundary={'contract':deepcopy(contract),'source_envelope':str(Path(envelope).resolve()),'evidence':str(Path(evidence).resolve())})
    return spec


def validate_spec(spec,manifest,root,workdir,*,allow_execution=False):
    require(type(spec.get('allow_provider_execution'))is bool and(not allow_execution or spec['allow_provider_execution']),'execution authorization')
    part=spec['clean_boundary'];value=verified_source(root,part['source_envelope'],part['evidence'],part['contract'])
    expected=deepcopy(value['source_spec'])
    for key in ('recovery','migration','account_migration','pre_effect','clean_boundary'):expected.pop(key,None)
    expected.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'),checkpoint_format='delta-v1',manifest_sha256=spec['manifest_sha256'],
        code=manifest['code'],campaign=value['campaign'],allow_provider_execution=spec['allow_provider_execution'],clean_boundary=deepcopy(part))
    require(spec==expected,'unchanged model/config/budgets/prompt behavior')
    for name,pin in manifest['code'].items():require(digest(contained(root,name))==pin,'current code pin: '+name)
    from .account_migration import validate_target
    validate_target(root,spec['execution_target'])
    return spec


def historical_manifests(spec):
    part=spec['clean_boundary'];evidence=Path(part['evidence']);work=Path(part['source_envelope'])/'restored/work'
    return [evidence/'source-manifest.json',work/'pre-effect-evidence/source-manifest.json',work/'pre-effect-evidence/oldwave-manifest.json']


def seed_engine(engine,root,manifest,contract,envelope,evidence):
    value=verified_source(root,envelope,evidence,contract);events=value['events'];ledger=engine.harness.ledger
    rows=ledger.read();require(len(rows)==1 and rows[0]['kind']=='run_created'
        and rows[0]['initial_result']==events[0]['initial_result']and rows[0]['full_query']==events[0]['full_query'],'fresh matching child')
    source_work=Path(envelope)/'restored/work';inventory=read_json(Path(envelope)/'generation.json')['files']
    for path in (source_work/'native/session/manifests').rglob('*'):
        if not path.is_file():continue
        name='work/native/session/manifests/'+path.relative_to(source_work/'native/session/manifests').as_posix()
        require(name in inventory and not path.is_symlink() and digest(path)==inventory[name]['sha256'],'frozen manifest')
        target=contained(ledger.path/'manifests',path.relative_to(source_work/'native/session/manifests').as_posix())
        target.parent.mkdir(parents=True,exist_ok=True)
        with path.open('rb')as src,target.open('xb')as dst:shutil.copyfileobj(src,dst)
        file_written(target)
    with ledger.writer()as db:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',[(e['seq'],encode({k:v for k,v in e.items()if k!='seq'}))for e in events[1:]])
        require(ledger.read(db)[1:]==events[1:],'exact imported source prefix')
    engine._runtime.invalidate();state=engine.state()
    require(state.usage()==value['controller_baseline'] and not state.final and not state.in_flight
        and not state.pending_action and not state.active_action,'unchanged source usage/clean boundary')
    return {'status':'SEEDED_CLEAN_BOUNDARY_WITHOUT_NEW_ABORT','imported_event_count':2053,
        'controller_baseline':state.usage(),'new_abort_event_added':False,'last_action_redispatched':False,'provider_calls':0}
