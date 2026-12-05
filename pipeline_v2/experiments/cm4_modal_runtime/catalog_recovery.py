"""Pinned continuation after the v5 host catalog crash; no new allowance.

The historical ledger, query decisions, helper receipts and cache are preserved.
Only the decoder/descriptor ownership repair and explicit recovery plumbing may
change. Source artifacts are never edited or presented as new model output.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import shutil

from pipeline_v2.agent_harness.contracts import HarnessError,encode,fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.checkpoint_tracking import database_written,file_written
from .bundle import read_json,digest,contained
from .compute import storage
from . import fresh_case,runtime_profile

VERSION='cm4-v5-catalog-recovery-v1'
CONTRACT_VERSION='cm4-v5-catalog-recovery-source-v1'
SOURCE_RUN='cpu-fresh-053591-query-token448-20261204-01'
SOURCE_CALL='fc-01M8ZBKVGS3J3EAJTBDF2VSASW'
SOURCE_TASK='ta-01M8ZBKXG06Z32XFYHNNCP49AR'
SOURCE_BUNDLE='ea28fe3a43c24dc8d0895d52b9fbc187394a528f488679cb28e417843b76ef48'
SOURCE_ORDINAL=358
SOURCE_HEAD='f0eda8ce8d6591063c1474fa86238f9462cbce957a8e0d4b0b6805d67a9ae461'
TARGET='cpu-v5-catalog-recovery-053591-20261204-01'
OLD_GRANT='independent-experiment:source-attribution-retrieval-query-token-budget-v2:'+fresh_case.QUERY+':'+fresh_case.QUERY_SHA
OWNER={'run_id':SOURCE_RUN,'bundle_id':SOURCE_BUNDLE[:24],'stage':'fresh-case','nonce':'050184d376df4fec89985e18b551f6c0'}
_RUNTIME=('pipeline_v2/experiments/cm4_modal_runtime/','pipeline_v2/deployments/modal_cm4_runtime/')
ENGINE='pipeline_v2/experiments/context_manager_v2/engine.py'
_ENGINE_PIN='b5d2ce07dd44f09f44023ffc5295456a77f83d247ca7bbeb1b4eeb6fbe5eb0e0'


def require(ok,message):
    if not ok:raise HarnessError('Catalog recovery: '+message)


def helper_limits(spec):
    return {name:{**deepcopy(spec[name+'_budget']),'max_logical_items':spec[name+'_budget']['max_requests']}
            for name in ('embedding','reranker')}


def _inventory(directory):
    from .live_checkpoint import inventory
    return inventory(directory)


def inspect_source(root,source_work,source_m3,source_manifest_path,contract=None):
    """Inspect exact paid data, including all immutable wave/result seals."""
    root,work,m3=map(Path,(root,source_work,source_m3))
    require(digest(source_manifest_path)==SOURCE_BUNDLE,'source manifest differs')
    manifest=read_json(source_manifest_path);spec=read_json(work/'cloud-spec.json')
    require(spec['version']=='cm4-independent-fresh-case-v5'and spec['manifest_sha256']==SOURCE_BUNDLE
            and spec['code']==manifest['code'],'original fresh v5 spec')
    require(spec['runtime_profile']==runtime_profile.fresh_descriptor(),'runtime profile changed')
    require(spec['query_id']==fresh_case.QUERY and spec['fresh_case']==fresh_case.contract(),'query/model purpose changed')
    require(spec['controller_budget']['max_requests']==1109 and spec['controller_budget']['max_actions']==1109
            and spec['controller_budget']['max_payload_tokens']==8500 and spec['controller_budget']['max_output_tokens']==1024
            and spec['embedding_budget']==runtime_profile.ALLOWANCE['embedding']
            and spec['reranker_budget']==runtime_profile.ALLOWANCE['reranker'],'cumulative budgets changed')
    for name,pin in manifest['code'].items():
        if name.startswith(_RUNTIME):continue
        if name==ENGINE:
            require(digest(root/name)==_ENGINE_PIN,'unreviewed solver repair')
        elif name not in manifest.get('layer',{}).get('historical_compatibility_files',[]):
            require(digest(root/name)==pin,'non-runtime behavior changed: '+name)
    raw=(root/'data/task1_train_files_2026/cases'/fresh_case.QUERY).read_bytes()
    require(sha256(raw).hexdigest()==fresh_case.QUERY_SHA,'source bytes changed')
    events=Ledger(work/'native/session').read();state=RunState(events)
    require(events and [e['seq']for e in events]==list(range(1,len(events)+1)),'incomplete ledger prefix')
    require(not(state.in_flight or state.pending_action or state.active_action or state.final),'unclean source boundary')
    usage=state.usage()
    require(usage['requests']==29 and usage['actions']==29 and usage['reported_input_tokens']==191302
            and usage['reported_output_tokens']==4962 and not usage['retries']and not usage['unknown_receipts'],
            'unexpected paid controller usage')
    snapshot=RuntimeSnapshot(Ledger(work/'native/session'));snapshot.sync();context=deepcopy(snapshot.context)
    require(context['survey']['phase']=='retrieval','survey not closed')
    from .retrieval_policy import verify_accepted,QUERY_SOURCE_POLICY
    verify_accepted(context,events,QUERY_SOURCE_POLICY)
    from .live_checkpoint import SourceAuditRPCJournal
    limits=helper_limits(spec);require(storage.read(work/'helper-allowance.json')==limits,'helper allowance differs')
    helpers=SourceAuditRPCJournal(work/'helper-rpc',limits).usage()
    for name,count,tokens in (('embedding',31,2278),('reranker',21,422195)):
        row=helpers[name]
        require(row['physical_requests']==count and row['completed']==count and row['known_input_tokens']==tokens
                and not(row['unknown_calls']or row['invalid_calls']),'unverified paid helper receipts')
    require(helpers['reranker']['reserved_pair_tokens']==10436608,'rank reservation changed')
    effects=sorted((work/'effects').glob('*/attempt.json'))
    require(len(effects)==29,'controller effect count changed')
    for path in effects:
        folder=path.parent;attempt=read_json(path)
        require(attempt['component']=='controller'and (folder/'submission.json').is_file()
                and read_json(folder/'returned.json')['raw_sha256']==digest(folder/'raw.json')
                and fingerprint(attempt['payload'])==attempt['payload_sha256'],'unresolved or changed effect')
    failure=read_json(work/'service-native-result.json')
    require(failure['status']=='failure'and failure['error']=={'type':'KeyError','message':"'reason'"}
            and not failure['whole_case_complete']and failure['final']is None,'source is not the reviewed host-only failure')
    bindings=[];items=0;waves=[]
    from .compute.cache import HiddenCache
    for path in sorted((work/'waves').glob('*/plan.json')):
        plan=storage.read(path)
        require(plan['runtime']['limits']==limits and plan['retrieval_policy']==QUERY_SOURCE_POLICY,'wave policy/caps changed')
        cache=HiddenCache(path.parent,plan)
        for item in plan['items']:
            value=storage.read(cache.path(item['item_id']))
            require(value['item_id']==item['item_id']and value['binding']==item['binding']
                    and value['plan_sha256']==fingerprint(plan),'unsealed cached item')
            for name,pin in plan['bindings'].get('code',{}).items():
                require(manifest['code'].get(name)==pin,'source wave code outside pinned manifest')
            items+=1
        if plan['bindings']not in bindings:bindings.append(deepcopy(plan['bindings']))
        waves.append({'path':path.relative_to(work).as_posix(),'sha256':digest(path),'items':len(plan['items'])})
    require(items==21,'not all 21 paid results are materialized')
    proof={'version':CONTRACT_VERSION,'source_run_id':SOURCE_RUN,'source_call_id':SOURCE_CALL,
           'source_task_id':SOURCE_TASK,'source_manifest_sha256':SOURCE_BUNDLE,'source_ordinal':SOURCE_ORDINAL,
           'source_head_sha256':SOURCE_HEAD,'source_event_count':len(events),'source_events_sha256':fingerprint(events),
           'source_context_sha256':fingerprint(context),'source_state_sha256':fingerprint(state.snapshot()),
           'source_controller_usage':usage,'source_helper_usage':helpers,'source_helper_limits':limits,
           'source_files':_inventory(work),'source_m3_files':_inventory(m3)if m3.exists()else {},'source_waves':waves,
           'cache_bindings':bindings,'materialized_items':items,'old_owner':OWNER,
           'old_grant_key':OLD_GRANT,'remaining':{'controller':1080,'embedding':15,'reranker':3},
           'cumulative_input_known':615775,'cumulative_output_known':4962,'allowance_reset':False}
    if contract is not None:require(fingerprint(proof)==fingerprint(contract),'source contract changed')
    return {'contract':proof,'spec':spec,'events':events,'usage':usage,'context':context,'state':state,'manifest':manifest}


def accepted_cache_bindings(root,manifest,part):
    proof=inspect_source(root,part['source_work'],part['source_m3'],part['source_manifest_path'],part['contract'])
    return deepcopy(proof['contract']['cache_bindings'])


def make_spec(root,manifest_path,workdir,part,*,authorized=False):
    proof=inspect_source(root,part['source_work'],part['source_m3'],part['source_manifest_path'],part['contract'])
    result=deepcopy(proof['spec']);result.pop('fresh_case');result.pop('fresh_case_restart',None)
    result.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'),manifest_sha256=digest(manifest_path),
        code=read_json(manifest_path)['code'],allow_provider_execution=bool(authorized),
        catalog_recovery=deepcopy(part),inherited_parent_state=True)
    return result


def validate_spec(spec,manifest,root,workdir,*,allow_execution=False):
    require(spec.get('version')==VERSION and type(spec.get('allow_provider_execution'))is bool
            and(not allow_execution or spec['allow_provider_execution']),'execution authorization')
    require(set(spec['catalog_recovery'])=={'contract','source_work','source_m3','source_manifest_path'},'closed source part')
    proof=inspect_source(root,**{k:v for k,v in spec['catalog_recovery'].items()if k!='contract'},contract=spec['catalog_recovery']['contract'])
    expected=deepcopy(proof['spec']);expected.pop('fresh_case');expected.pop('fresh_case_restart',None)
    expected.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'),manifest_sha256=spec['manifest_sha256'],code=manifest['code'],
        allow_provider_execution=spec['allow_provider_execution'],catalog_recovery=deepcopy(spec['catalog_recovery']),inherited_parent_state=True)
    require(fingerprint(spec)==fingerprint(expected),'source configuration/budget changed')
    from .bundle import verified_source_digest
    for name,pin in manifest['code'].items():require(verified_source_digest(root,name,pin,manifest)==pin,'new code pin differs')
    return spec


def carry_paid_state(part,workdir,m3_runtime):
    from .live_checkpoint import _copy_tree,logical_database
    work=Path(part['source_work']);workdir=Path(workdir)
    for name in ('helper-rpc','waves','effects','native/raw_requests'):
        if(work/name).is_dir():_copy_tree(work/name,workdir/name)
    for name in ('helper-allowance.json','helper-allowance.json.sha256','native/embedding_events.sqlite3'):
        source=work/name
        if not source.exists():continue
        target=workdir/name;target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():
            require(logical_database(target)==logical_database(source)if source.suffix=='.sqlite3'else digest(target)==digest(source),
                    'existing paid state differs')
        else:shutil.copyfile(source,target);file_written(target)
    if Path(part['source_m3']).exists():_copy_tree(part['source_m3'],m3_runtime)


def seed_engine(engine,root,manifest,part):
    proof=inspect_source(root,part['source_work'],part['source_m3'],part['source_manifest_path'],part['contract'])
    source=proof['events'];ledger=engine.harness.ledger;rows=ledger.read()
    require(len(rows)==1 and rows[0]['kind']=='run_created'and rows[0]['initial_result']==source[0]['initial_result']
            and rows[0]['full_query']==source[0]['full_query'],'matching fresh child header required')
    # Only the child header binds repaired code. All successful model receipts,
    # actions, source decisions and context snapshots retain their exact bytes.
    from .live_checkpoint import _copy_tree
    _copy_tree(Path(part['source_work'])/'native/session/manifests',ledger.path/'manifests')
    with ledger.writer()as db:
        with db:
            db.execute('BEGIN IMMEDIATE')
            db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',
                [(e['seq'],encode({k:v for k,v in e.items()if k!='seq'}))for e in source[1:]])
        database_written(db)
    engine._runtime.invalidate();require(ledger.read()[1:]==source[1:],'imported prefix differs')
    require(engine.state().usage()==proof['usage']and fingerprint(engine.context())==part['contract']['source_context_sha256'],
            'seed changed usage or source decisions')
    return {'imported_event_count':len(source),'controller_baseline':deepcopy(proof['usage']),
            'source_run_id':SOURCE_RUN,'source_events_sha256':part['contract']['source_events_sha256'],
            'materialized_items':21,'allowance_reset':False}
