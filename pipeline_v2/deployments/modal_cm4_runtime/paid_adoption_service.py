"""New control input resumes the exact old paid execution bundle and profile."""
from copy import deepcopy
from pathlib import Path
import shutil

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import paid_adoption as core,worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once
from .delta_checkpoints import DeltaCheckpoints
from . import live_checkpoint_retry_service as previous,live_checkpoint_service as original

STAGE='paid-run-adopt'
FENCE='paid-run-adoption-once:'+core.RUN
launch=core.launch
validate_config=core.validate_config


def adoption_fence(config):
    return FENCE+':after:'+config['repair']['predecessor_call_id']if 'repair'in config else FENCE


def _repair_terminal(value,repair):
    core.require(isinstance(value,dict)and value.get('status')=='unknown'
        and value.get('safe_to_resume')is False and value.get('prediction')is None
        and value.get('error')==repair['error']
        and value.get('cost')=={'input_tokens':None,'output_tokens':None,'latency_ms':None},
        'exact lazy-call terminal error required')


def prepare_repair(work,m3,config,checkpoint):
    """Archive only the known zero-call failure, including after restore."""
    from pipeline_v2.agent_harness.ledger import Ledger,RunState
    work=Path(work);repair=config['repair'];history=work/'repair-history/lazy-call-v1'
    marker=history/'prepared.json';names=('native-result.json','paid-adoption-result.json')
    expected={'version':'cm4-lazy-call-repair-v1','repair':deepcopy(repair),'files':{}}
    for name in names:
        old=history/name
        if not old.exists():
            core.require(not marker.exists(),'repair archive missing')
            _repair_terminal(read_json(work/name),repair)
            old.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(work/name,old)
        _repair_terminal(read_json(old),repair);expected['files'][name]=digest(old)
    if marker.exists():core.require(read_json(marker)==expected,'repair marker changed')
    else:
        core.audit_restored(work,m3,config['adoption_contract'],initial=False)
        snapshot=config['adoption_contract']['snapshot'];state=RunState(Ledger(work/'native/session').read())
        core.require(state.usage()==snapshot['source_usage']and not state.active_action
            and state.in_flight and fingerprint(state.in_flight)==snapshot['paid_request']['admission_sha256'],
            'repair paid admission/accounting changed')
        folder=contained(work/'effects',snapshot['paid_request']['effect'])
        core.require(not(folder/'raw.json').exists()and not(folder/'returned.json').exists(),
            'repair paid result unexpectedly present')
        core.require(read_json(folder/'submission.json')['call_id']==snapshot['paid_request']['call_id'],
            'repair paid call identity changed')
        helpers=core.source.SourceAuditRPCJournal(work/'helper-rpc',
            read_json(work/'cloud-spec.json')['live_checkpoint']['contract']['source_helper_limits']).usage()
        core.require(helpers==snapshot['source_helper_usage'],'repair helper accounting changed')
        for name in ('service-native-result.json','worker-terminal-result.json'):
            core.require(not(work/name).exists(),'unexpected repair terminal artifact')
        for name in names:
            core.require(not(work/name).exists()or digest(work/name)==expected['files'][name],
                'repair initial terminal bytes changed')
        write_once(marker,expected)
    # Delta checkpoints retain old file descriptors until fresh results replace
    # them. A restored exact old error is quarantined again on every entry.
    for name in names:
        path=work/name
        if path.exists()and digest(path)==expected['files'][name]:path.unlink()
    checkpoint('lazy_call_repair_prepared',changes={'files':[
        'work/repair-history/lazy-call-v1/'+name for name in(*names,'prepared.json')],
        'databases':[],'stores':[],'writer_quiescent':True})
    return {'version':expected['version'],'predecessor_call_id':repair['predecessor_call_id'],
        'source_tip':deepcopy(repair['source_tip']),'terminal_sha256':deepcopy(expected['files'])}


def verify_owner(owners,contract):
    core.validate_contract(contract)
    for key,value in contract['snapshot']['owners'].items():
        core.require(owners.get(key)==value,'retained owner/grant changed: '+key)


def _graph():
    import modal
    def node(value):return {'call_id':value.function_call_id,'input_id':value.input_id,
        'task_id':value.task_id,'status':getattr(value.status,'name',str(value.status)),
        'children':[node(child)for child in value.children]}
    return [node(value)for value in modal.FunctionCall.from_id(core.EXECUTION_CALL).get_call_graph()]


def _failure():
    import modal
    try:modal.FunctionCall.from_id(core.EXECUTION_CALL).get(timeout=0)
    except Exception as exc:return {'type':type(exc).__name__,'message':str(exc)}
    raise RuntimeError('Paid predecessor unexpectedly returned successfully')


def _paid_call_get(call_id):
    import modal
    return modal.FunctionCall.from_id(call_id).get(timeout=0)


def checkpoint(state_root,roots,commit):
    return DeltaCheckpoints(contained(state_root,'runs/'+core.RUN),roots,commit,
        {'bundle_sha256':core.EXECUTION_MANIFEST,'run_id':core.RUN})


def inspect_predecessor(config,owners,state_root=Path('/state'),*,initial=True,
        inspect_task=None,load_graph=None,load_failure=None,load_tip=None,paid_call_get=None):
    core.validate_config(config,config['manifest_sha256'],core.RUN)
    repair=config.get('repair')
    if repair is not None:
        old=deepcopy(config);old.pop('repair');old['manifest_sha256']=repair['predecessor_grant']['control_manifest_sha256']
        inspect_predecessor(old,owners,state_root,initial=False,inspect_task=inspect_task,
            load_graph=load_graph,load_failure=load_failure,load_tip=lambda:core.TIP,paid_call_get=paid_call_get)
        core.require(owners.get(FENCE)==repair['predecessor_grant'],'failed adoption grant changed')
        terminal=(paid_call_get or _paid_call_get)(repair['predecessor_call_id'])
        core.require(isinstance(terminal,dict)and terminal.get('bundle_id')=='696b5e6b7328ac4480567c2d'
            and terminal.get('stage')==STAGE and terminal.get('run_id')==core.RUN,
            'failed adoption result identity changed')
        _repair_terminal(terminal.get('result'),repair)
        task=(inspect_task or worker_restart.task_info)(repair['task_id'])
        apps={row['app_id']for row in config['adoption_contract']['snapshot']['tasks'].values()}
        core.require(task.get('task_id')==repair['task_id']and task.get('app_id')in apps
            and type(task.get('finished_at'))in(int,float)and task['finished_at']>0
            and task.get('status')=='GENERIC_STATUS_SUCCESS','failed adoption task is not verified terminal')
    contract=config['adoption_contract'];snapshot=contract['snapshot'];verify_owner(owners,contract)
    # Old CPU ownership is unchanged; no new or unobserved takeover may appear.
    task=snapshot['owners'][previous.FENCE]['worker_restart']['initial_task_id'];edges={};seen=set()
    while task not in seen:
        seen.add(task);key=previous.FENCE+':restart-after:'+task;edge=owners.get(key)
        if edge is None:break
        edges[key]=edge;task=edge.get('task_id')
    core.require(edges==snapshot['takeover_edges'],'old takeover edges changed')
    for task_id,expected in snapshot['tasks'].items():
        core.require((inspect_task or worker_restart.task_info)(task_id)==expected,'old writer task proof changed')
    graph=(load_graph or _graph)();expected=snapshot['call_graph']
    core.require(len(graph)==1 and len(expected)==1,'one old CPU graph required')
    current=deepcopy(graph[0]);task_id=current.pop('task_id',None);wanted=deepcopy(expected[0]);wanted.pop('task_id',None)
    core.require(current==wanted and task_id in('',*snapshot['tasks']),'old CPU terminal graph changed')
    core.require((load_failure or _failure)()==snapshot['failure'],'old terminal failure changed')
    paid=snapshot['paid_request']
    raw=(paid_call_get or _paid_call_get)(paid['call_id'])
    core.validate_paid_raw(raw,paid)
    if load_tip is not None:tip=load_tip()
    elif initial:
        paths=snapshot['saved_paths']
        latest=checkpoint(state_root,{'work':Path(paths['workdir']),
            'm3_runtime':Path(paths['data_root'])/'pipeline_v2/artifacts/m3_full_search_runtime_v1'},lambda:None).latest()
        tip=None if latest is None else{k:latest[k]for k in('ordinal','sha256')}
    else:
        # A later interrupted publication is handled only after admit() proves
        # the preceding adoption writer terminal. Pin the original seal here;
        # recover_interrupted_publication/restore validate the entire new chain.
        pinned=repair['source_tip']if repair else core.TIP
        path=contained(state_root,'runs/'+core.RUN+'/generations/'+f'{pinned["ordinal"]:020d}.json')
        core.require(digest(path)==pinned['sha256']
            and path.with_suffix('.sha256').read_text().strip()==pinned['sha256'],'original paid seal changed')
        tip=pinned
    expected=repair['source_tip']if repair else core.TIP
    core.require(isinstance(tip,dict)and type(tip.get('ordinal'))is int
        and (tip==expected if initial else tip['ordinal']>=expected['ordinal']),
        'paid checkpoint tip differs')
    return {'status':'VERIFIED_PAID_PREDECESSOR','lineage':core.lineage(config)}


def claim(owners,config,*,invocation,state_root=Path('/state'),inspect_task=None,predecessor_inspector=None):
    worker_restart.validate_identity(invocation)
    fence=adoption_fence(config);existing=owners.get(fence);inspect=predecessor_inspector or inspect_predecessor
    inspect(config,owners,state_root,initial=existing is None)
    candidate={'version':core.VERSION,'run_id':core.RUN,'control_manifest_sha256':config['manifest_sha256'],
        'execution_manifest_sha256':core.EXECUTION_MANIFEST,
        'adoption_contract_sha256':fingerprint(config['adoption_contract']),'allowance_reset':False,
        'remaining_new_controller_requests':968}
    grant,restarting=worker_restart.admit(owners,fence,candidate,invocation,config,
        inspect_task=inspect_task or worker_restart.task_info)
    inspect(config,owners,state_root,initial=not restarting)
    return grant,restarting


def accounting(result,config,paid_receipt=None):
    snapshot=config['adoption_contract']['snapshot'];usage=result.get('components',{}).get('controller')
    if not usage:return {'native_new_delta_scope':'original invocation baseline95',
        'new_provider_admissions_delta':None,'adoption_delta':None,'recovered_paid_receipt_known_usage':None}
    old=snapshot['source_usage'];helpers=snapshot['source_helper_usage']
    floor=result.get('campaign_known_cost_floor',result.get('new_known_cost_floor',{}))
    return {'native_new_delta_scope':'original invocation baseline95; includes pre-adoption work',
        'new_provider_admissions_delta':usage['requests']-old['requests'],
        'adoption_delta':{'requests':usage['requests']-old['requests'],'actions':usage['actions']-old['actions'],
            'known_input_tokens':floor['input_tokens']-old['reported_input_tokens']-
                sum(row['known_input_tokens']for row in helpers.values()),
            'known_output_tokens':floor['output_tokens']-old['reported_output_tokens']-
                sum(row['known_output_tokens']for row in helpers.values())},
        'recovered_paid_receipt_known_usage':None if not paid_receipt else{
            'input_tokens':paid_receipt['input_tokens'],'output_tokens':paid_receipt['output_tokens'],
            'scope':'already generated before adoption; recovery adds no provider admission'}}


def execute_adoption(bundle_id,run_id,spec_relative,*,manifest_path,manifest,owners,commit,
        scratch_factory,failure_factory,inputs_root=Path('/inputs'),state_root=Path('/state')):
    import modal
    from .app import check_scratch_space
    from .qdrant_service import sidecar,verify_snapshot_database
    from pipeline_v2.experiments.cm4_modal_runtime import runtime
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    config=validate_config(read_json(contained(inputs_root,'specs/'+spec_relative)),digest(manifest_path),run_id)
    core.require(bundle_id==digest(manifest_path)[:24]and modal.Workspace.from_context().hydrate().name=='vanmmm400',
        'control bundle/workspace changed')
    endpoint=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    core.require(endpoint.object_id==core.source.fresh_case.FUNCTION_IDS['cpu'],'CPU endpoint changed')
    identity=worker_restart.runtime_identity();grant,restarting=claim(owners,config,invocation=identity,state_root=state_root)
    fence=adoption_fence(config);repair=config.get('repair');repair_lineage=None
    execution_path=contained(inputs_root,'bundles/'+core.EXECUTION_MANIFEST[:24]+'/manifest.json')
    core.require(digest(execution_path)==core.EXECUTION_MANIFEST,'exact old execution manifest missing')
    execution_manifest=read_json(execution_path)
    with scratch_factory(run_id)as directory:
        scratch=Path(directory);check_scratch_space(scratch,execution_manifest)
        root=extract_bundle(resolve_archive(execution_path.parent,inputs_root),scratch/'root',execution_path)
        mutable=root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
        if mutable.exists():shutil.move(str(mutable),scratch/'historical_m3')
        mutable.mkdir(parents=True);work=scratch/'work';work.mkdir()
        cp=checkpoint(state_root,{'work':work,'m3_runtime':mutable},commit)
        if restarting:
            cp.recover_interrupted_publication(worker_restart.takeover_proof(owners,fence,identity,cp.binding))
        cp.restore()
        core.require(digest(cp.destination/'generations'/f'{core.TIP["ordinal"]:020d}.json')==core.TIP['sha256'],
            'original paid generation no longer matches')
        spec=core.audit_restored(work,mutable,config['adoption_contract'],initial=not restarting and repair is None)
        def durable(reason,changes=None):
            if repair is not None and changes is not None:
                changes=deepcopy(changes)
                for index,item in enumerate(changes.get('files',[])):
                    name=item if isinstance(item,str)else item['path']
                    if name in ('work/native-result.json','work/paid-adoption-result.json'):
                        changes['files'][index]={'path':name,'replace':True}
            return cp.write(reason,changes=changes)
        if repair is not None:repair_lineage=prepare_repair(work,mutable,config,durable)
        saved_paths=config['adoption_contract']['snapshot']['saved_paths']
        core.require(Path(saved_paths['data_root'])==root.resolve()and Path(saved_paths['workdir'])==work.resolve(),
            'scratch paths differ from exact old spec')
        source_manifest=contained(inputs_root,'bundles/'+core.source.SOURCE_BUNDLE[:24]+'/manifest.json')
        core.require(Path(saved_paths['source_manifest_path']).resolve()==source_manifest.resolve(),
            'original Modal Input Volume path differs')
        original.restore_source(state_root,scratch/'source',spec['live_checkpoint']['contract'])
        saved=work/'paid-adoption-result.json'
        with failure_factory(work,cp,scratch/'qdrant/server.log'):
            if saved.exists():result=read_json(saved)
            else:
                terminal=next((work/name for name in('service-native-result.json','native-result.json','worker-terminal-result.json')
                    if(work/name).exists()),None)
                if terminal is not None:result=read_json(terminal)
                else:
                    hit=find_verified_snapshot(execution_manifest,inputs_root,state_root,commit=commit)
                    core.require(hit is not None,'verified existing full snapshot missing')
                    with sidecar(scratch/'qdrant',snapshot=hit['path'],collection=execution_manifest['retrieval']['collection']):
                        verify_snapshot_database(execution_manifest)
                        result=runtime.run_native(root,execution_path,work/'cloud-spec.json',work,durable,
                            max_new_controller_calls=config['execution_scope_controller_calls'],
                            allow_materialization=True,restart_worker=True,**({'worker_entrypoint':
                                Path(__file__).with_name('modal_call_bootstrap.py')}if repair else{}))
                write_once(saved,result)
                durable('paid_adoption_result_durable',changes={'files':['work/paid-adoption-result.json'],
                    'databases':[],'stores':[],'writer_quiescent':True})
        verify_owner(owners,config['adoption_contract'])
        core.require(owners.get(fence)==grant,'adoption grant changed')
        from pipeline_v2.agent_harness.ledger import Ledger,RunState
        paid_id=config['adoption_contract']['snapshot']['paid_request']['request_id']
        receipt=RunState(Ledger(work/'native/session').read()).receipts.get(paid_id)
        if receipt and receipt.get('status')=='success':
            core.require(receipt.get('input_tokens')==6778 and receipt.get('output_tokens')==116,
                'recovered paid receipt differs from verified provider result')
        else:receipt=None
        return {'bundle_id':bundle_id,'execution_bundle_id':core.EXECUTION_MANIFEST[:24],
            'run_id':run_id,'stage':STAGE,'result':result,'adoption_lineage':core.lineage(config),
            'owner_retained_for_inspection':True,'allowance_reset':False,**accounting(result,config,receipt),
            **({'repair_lineage':repair_lineage}if repair else{})}
