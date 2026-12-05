"""One explicit retry after a proven pre-execution source-audit failure.

The original owner, failed invocation grants and paid checkpoint stay intact.
This envelope authorizes no additional allowance and no alternative child ID.
"""
from copy import deepcopy
from pathlib import Path

from pipeline_v2.agent_harness.contracts import fingerprint,encode
from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as core,worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained
from . import live_checkpoint_service as base

STAGE='live-checkpoint-retry'
VERSION='cm4-live-checkpoint-preexecution-retry-v1'
ATTESTATION_VERSION='cm4-live-checkpoint-preexecution-failure-v1'
OLD_CALL='fc-01M8TQHZE99JFWHC7FEZ6AZ0HD'
OLD_MANIFEST='9f37d217d486b4e9791a5a5ace7bf769910597e48a479d1e726dc9e47e1e58f0'
OLD_CONFIG='2e981581ac0a7668c9aa109ef82e1c99b5f0aa1b1e262010702226e31e36649c'
OLD_CONFIG_BINDING='66f81822d679448fade4421c2f065d5e50b6ee043a213a896d5ea7820806af3f'
OLD_INPUT='in-01M8TQHZF2AESWH8DE4P0SP7A5:1796193451510-0'
OLD_GRAPH_INPUT='in-01M8TQHZF2AESWH8DE4P0SP7A5'
OLD_TASK='ta-01M8TTPTF0EEAKQNQ9153XH7KR'
FENCE='live-checkpoint-preexecution-retry-once:'+OLD_CALL
_TERMINAL={'GENERIC_STATUS_TERMINATED','GENERIC_STATUS_SUCCESS','GENERIC_STATUS_FAILURE','GENERIC_STATUS_TIMEOUT'}


def require(value,message):
    if not value:raise RuntimeError('Checkpoint retry: '+message)


def grant_key(contract):return FENCE+':source-tip:'+base.tip(contract)['sha256']
tip=base.tip
restore_source=base.restore_source


def build_attestation(snapshot,original_launch):
    """Pure construction from read-only operator evidence; no remote calls."""
    value={'version':ATTESTATION_VERSION,'predecessor_launch':deepcopy(original_launch),
        'snapshot':deepcopy(snapshot),'snapshot_sha256':fingerprint(snapshot)}
    validate_attestation(value)
    return value


def validate_attestation(value):
    require(isinstance(value,dict)and set(value)=={'version','predecessor_launch','snapshot','snapshot_sha256'}
        and value['version']==ATTESTATION_VERSION,'closed predecessor attestation')
    snapshot=value['snapshot'];old=value['predecessor_launch']
    require(isinstance(snapshot,dict)and set(snapshot)=={'workspace','environment','function_id','call_id',
        'input_id','manifest_sha256','config_sha256','owners','takeover_edges','call_graph','tasks','failure','target_absent'}
        and fingerprint(snapshot)==value['snapshot_sha256'],'closed evidence snapshot/hash')
    base.validate_config(old,OLD_MANIFEST,core.TARGET)
    require(fingerprint(old)==OLD_CONFIG_BINDING and snapshot['config_sha256']==OLD_CONFIG
        and snapshot['manifest_sha256']==OLD_MANIFEST and snapshot['call_id']==OLD_CALL
        and snapshot['workspace']=='vanmmm400'and snapshot['environment']=='main'
        and snapshot['function_id']==core.fresh_case.FUNCTION_IDS['cpu']
        and snapshot['input_id']==OLD_INPUT
        and snapshot['target_absent']is True,'pinned failed launch and absent target')
    owners=snapshot['owners'];contract=old['source_contract']
    require(isinstance(owners,dict)and set(owners)==set(contract['source_grants'])|{base.FENCE,base.grant_key(contract)},
        'exact original owner and failed invocation grants')
    base.verify_owner(owners,contract)
    failed=owners[base.FENCE]
    expected={'version':base.VERSION,'target_run_id':core.TARGET,'manifest_sha256':OLD_MANIFEST,
        'source_contract':contract,'retained_owner':contract['source_owner'],
        'allowance_reset':False,'max_new_controller_calls':1014}
    require(isinstance(failed,dict)and set(failed)==set(expected)|{'worker_restart'}
        and all(failed[k]==v for k,v in expected.items())
        and failed==owners[base.grant_key(contract)],'failed invocation grants differ')
    restart=failed['worker_restart']
    require(set(restart)=={'version','input_id','function_call_id','initial_task_id','config_sha256'}
        and restart['version']==worker_restart.VERSION and restart['function_call_id']==OLD_CALL
        and restart['input_id']==OLD_INPUT and restart['initial_task_id']==OLD_TASK
        and restart['config_sha256']==OLD_CONFIG_BINDING,
        'failed invocation restart binding')
    worker_restart.validate_identity({'input_id':snapshot['input_id'],'function_call_id':OLD_CALL,
        'task_id':restart['initial_task_id']})
    failure=snapshot['failure']
    require(isinstance(failure,dict)and set(failure)=={'type','message'}and failure['type']=='HarnessError'
        and isinstance(failure['message'],str)
        and 'source changed after contract was pinned'in failure['message'],'exact pre-execution failure')
    graph=snapshot['call_graph']
    require(isinstance(graph,list)and len(graph)==1,'one failed CPU graph root')
    node=graph[0]
    require(set(node)=={'call_id','input_id','status','task_id','children'}and node['call_id']==OLD_CALL
        and node['input_id']==OLD_GRAPH_INPUT and node['status']=='FAILURE'and node['children']==[],
        'terminal failed CPU with no child provider calls')
    edges=snapshot['takeover_edges'];require(isinstance(edges,dict),'takeover edge map')
    task=restart['initial_task_id'];seen=set();used=set()
    while True:
        require(task not in seen,'old takeover cycle');seen.add(task)
        key=base.FENCE+':restart-after:'+task
        if key not in edges:break
        edge=edges[key];used.add(key)
        require(isinstance(edge,dict)and edge.get('predecessor_task_id')==task
            and edge.get('input_id')==snapshot['input_id']and edge.get('function_call_id')==OLD_CALL
            and edge.get('config_sha256')==OLD_CONFIG_BINDING,'old takeover binding')
        task=edge.get('task_id')
        require(isinstance(task,str)and task.startswith('ta-'),'old takeover task')
    # Modal call graph task_id is best-effort and may be empty. Trusted writer
    # ownership comes from the exact fence and complete terminal TaskGetInfo chain.
    require(used==set(edges)and node['task_id']in('',task),'complete old takeover chain')
    tasks=snapshot['tasks'];require(isinstance(tasks,dict)and set(tasks)==seen,'all old tasks accounted')
    apps=set()
    for task_id,info in tasks.items():
        require(isinstance(info,dict)and set(info)=={'task_id','app_id','finished_at','status'}
            and info['task_id']==task_id and isinstance(info['app_id'],str)and info['app_id']
            and type(info['finished_at'])in(int,float)and info['finished_at']>0
            and info['status']in _TERMINAL,'old task not positively terminal')
        apps.add(info['app_id'])
    require(len(apps)==1,'old tasks belong to different apps')
    return value


def launch(manifest_sha,contract,predecessor_attestation):
    validate_attestation(predecessor_attestation)
    require(contract==predecessor_attestation['predecessor_launch']['source_contract'],'unchanged paid source contract')
    return {**base.launch(manifest_sha,contract),'version':VERSION,
        'predecessor_attestation':deepcopy(predecessor_attestation)}


def validate_config(config,manifest_sha,run_id):
    require(isinstance(config,dict)and encode(config)==encode(launch(manifest_sha,config['source_contract'],
        config['predecessor_attestation']))and run_id==core.TARGET,'exact finite retry launch')
    return config


def verify_owner(owners,contract):base.verify_owner(owners,contract)


def lineage(config):
    """Service-only lineage; never changes the frozen worker source contract."""
    attestation=config['predecessor_attestation']
    return {'version':VERSION,'predecessor_attestation_sha256':fingerprint(attestation),
        'predecessor_call_id':OLD_CALL,'predecessor_input_id':OLD_INPUT,
        'predecessor_manifest_sha256':OLD_MANIFEST,'predecessor_config_sha256':OLD_CONFIG,
        'predecessor_source_proof_sha256':attestation['snapshot_sha256']}


def _graph():
    import modal
    def node(value):
        return {'call_id':value.function_call_id,'input_id':value.input_id,
            'status':getattr(value.status,'name',str(value.status)),'task_id':value.task_id,
            'children':[node(child)for child in value.children]}
    return [node(value)for value in modal.FunctionCall.from_id(OLD_CALL).get_call_graph()]


def _failure():
    import modal
    try:modal.FunctionCall.from_id(OLD_CALL).get(timeout=0)
    except Exception as exc:return {'type':type(exc).__name__,'message':str(exc)}
    raise RuntimeError('Failed predecessor unexpectedly returned a result')


def inspect_predecessor(config,owners,state_root=None,current_invocation=None,*,
        inspect_task=None,load_graph=None,load_failure=None,target_absent=None):
    """Read-only recheck of the pinned failed writer before claim/provider."""
    validate_config(config,config['manifest_sha256'],core.TARGET)
    pinned=config['predecessor_attestation']['snapshot'];contract=config['source_contract']
    verify_owner(owners,contract)
    for key,value in pinned['owners'].items():require(owners.get(key)==value,'predecessor grant changed: '+key)
    # Discover the complete current chain, including any unpinned late takeover.
    actual_edges={};task=pinned['owners'][base.FENCE]['worker_restart']['initial_task_id'];seen=set()
    while True:
        require(task not in seen,'current predecessor takeover cycle');seen.add(task)
        key=base.FENCE+':restart-after:'+task;edge=owners.get(key)
        if edge is None:break
        actual_edges[key]=edge;task=edge.get('task_id')
        require(isinstance(task,str),'invalid current old takeover')
    require(actual_edges==pinned['takeover_edges'],'predecessor takeover chain changed')
    for task_id,expected in pinned['tasks'].items():
        require((inspect_task or worker_restart.task_info)(task_id)==expected,'predecessor task proof changed')
    current=deepcopy(pinned);current['call_graph']=(load_graph or _graph)()
    # The graph's task_id is best-effort: an empty captured value may later
    # become the exact terminal writer task. All graph semantics stay strict.
    build_attestation(current,config['predecessor_attestation']['predecessor_launch'])
    require((load_failure or _failure)()==pinned['failure'],'predecessor failure changed')
    if current_invocation is None:
        absent=(target_absent()if target_absent is not None else
            not contained(state_root,'runs/'+core.TARGET).exists())
        require(absent is True,'target must be absent before first retry')
    return {'status':'VERIFIED_PREEXECUTION_FAILURE','attestation_sha256':fingerprint(config['predecessor_attestation'])}


def claim(owners,config,*,invocation=None,inspect_task=None,state_root=Path('/state'),
        predecessor_inspector=None):
    require(invocation is not None,'trusted current retry invocation required')
    worker_restart.validate_identity(invocation)
    existing=owners.get(FENCE)
    inspector=predecessor_inspector or inspect_predecessor
    inspector(config,owners,state_root,current_invocation=invocation if existing is not None else None)
    candidate={'version':VERSION,'target_run_id':core.TARGET,'manifest_sha256':config['manifest_sha256'],
        'source_contract':deepcopy(config['source_contract']),
        'predecessor_attestation_sha256':fingerprint(config['predecessor_attestation']),
        'retained_owner':deepcopy(config['source_contract']['source_owner']),
        'allowance_reset':False,'max_new_controller_calls':1014}
    grant,restarting=worker_restart.admit(owners,FENCE,candidate,invocation,config,
        inspect_task=inspect_task or worker_restart.task_info)
    key=grant_key(config['source_contract'])
    require(owners.put(key,grant,skip_if_exists=True)or owners.get(key)==grant,'retry source-tip grant differs')
    inspector(config,owners,state_root,current_invocation=invocation if restarting else None)
    return grant,restarting


def finish(owners,config,grant,result):
    require(result.get('live_checkpoint',{}).get('contract')==config['source_contract'],'missing paid result lineage')
    require(owners.get(FENCE)==grant and owners.get(grant_key(config['source_contract']))==grant,'retry grant changed')
    verify_owner(owners,config['source_contract'])
    return False


def execute_resume(bundle_id,run_id,spec_relative,**kwargs):
    from .restart_service import execute
    return execute(STAGE,bundle_id,run_id,spec_relative,**kwargs)
