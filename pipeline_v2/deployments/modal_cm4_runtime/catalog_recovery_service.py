"""One pinned successor for the failed v5 catalog; retain paid owner/grant."""
from copy import deepcopy
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import catalog_recovery as core,worker_restart

VERSION='cm4-v5-catalog-recovery-launch-v1'
RUN=core.TARGET
STAGE='catalog-recovery'
FENCE='catalog-recovery-once:'+core.SOURCE_RUN
GRANT_KEY=FENCE
OLD_GRANT_SHA='044c18ad26cf49d505d535bdbdba6d106e66396a6e65578e96fe6cb62b6cc432'
SOURCE_CONTRACT_SHA='26904fcbaadb610d978bf7d9bb39a8ca113a90f77306d68814d6d8bafe1b9a3d'


def launch(manifest_sha,contract):
    return {'version':VERSION,'manifest_sha256':manifest_sha,'target_run_id':RUN,
        'source_contract':deepcopy(contract),'allow_provider_execution':True,'allow_materialization':True,
        'max_new_controller_calls':1080,'allowance_reset':False}


def validate_config(config,manifest_sha,run_id):
    contract=config.get('source_contract',{})
    if(fingerprint(contract)!=SOURCE_CONTRACT_SHA or contract.get('source_head_sha256')!=core.SOURCE_HEAD
            or config!=launch(manifest_sha,contract)or fingerprint(config)!=fingerprint(launch(manifest_sha,contract))
            or run_id!=RUN):raise ValueError('Exact failed-v5 continuation scope required')
    return config


def _graph():
    import modal
    def row(v):return {'call_id':v.function_call_id,'input_id':v.input_id,'task_id':v.task_id,
                       'status':getattr(v.status,'name',str(v.status)),'children':[row(x)for x in v.children]}
    return [row(v)for v in modal.FunctionCall.from_id(core.SOURCE_CALL).get_call_graph()]


def inspect_predecessor(config,owners,*,inspect_task=None,load_graph=None,target_absent=None,current_invocation=None):
    validate_config(config,config['manifest_sha256'],RUN)
    old=owners.get(core.OLD_GRANT)
    if fingerprint(old)!=OLD_GRANT_SHA:raise RuntimeError('Original paid grant changed; never clear/reset it')
    completed=owners.get(FENCE+':terminal')
    if completed is None and owners.get('global-cpu-owner')!=core.OWNER:
        raise RuntimeError('Original paid owner changed')
    if owners.get('independent-case-terminal:'+core.SOURCE_RUN)is not None:
        raise RuntimeError('Original failed run unexpectedly has a completion marker')
    inspect_task=inspect_task or worker_restart.task_info
    task=inspect_task(core.SOURCE_TASK)
    if(task.get('task_id')!=core.SOURCE_TASK or task.get('app_id')!='ap-GOTFEdmjO3lf6odaarQL3D'
            or type(task.get('finished_at'))not in(int,float)or task['finished_at']<=0
            or task.get('status')!='GENERIC_STATUS_SUCCESS'):
        raise RuntimeError('Original failed application call worker is not terminal')
    graph=(load_graph or _graph)()
    frozen=old['worker_restart']
    if(len(graph)!=1 or graph[0].get('call_id')!=core.SOURCE_CALL or graph[0].get('status')!='SUCCESS'
            or graph[0].get('children')!=[]or graph[0].get('task_id')not in('',core.SOURCE_TASK)
            or worker_restart.stable_input_id(graph[0].get('input_id'))!=worker_restart.stable_input_id(frozen['input_id'])):
        raise RuntimeError('Original CPU call graph is not the reviewed completed failure result')
    if current_invocation is None:
        if owners.get(FENCE)is not None:raise RuntimeError('Continuation already admitted; collect saved call')
        if target_absent is not None and not target_absent():raise RuntimeError('Continuation target already exists')
    return {'old_owner':deepcopy(core.OWNER),'old_grant_sha256':OLD_GRANT_SHA,'task':task,'source_call':core.SOURCE_CALL}


def claim(owners,config,*,invocation=None,state_root=None,inspect_task=None,load_graph=None):
    proof=inspect_predecessor(config,owners,inspect_task=inspect_task,load_graph=load_graph,current_invocation=invocation)
    grant={'version':VERSION,'run_id':RUN,'manifest_sha256':config['manifest_sha256'],
        'owner':deepcopy(core.OWNER),'source_contract_sha256':SOURCE_CONTRACT_SHA,'old_grant_sha256':OLD_GRANT_SHA,
        'controller_requests_remaining':1080,'cumulative_controller_cap':1109,'helper_requests_remaining':{'embedding':15,'reranker':3},
        'allowance_reset':False}
    restarting=False
    if invocation is not None:
        grant,restarting=worker_restart.admit(owners,FENCE,grant,invocation,config,
            inspect_task=inspect_task or worker_restart.task_info)
    elif not owners.put(FENCE,grant,skip_if_exists=True):raise RuntimeError('Continuation already admitted')
    # Retain the existing global owner throughout this successor. There is no
    # delete/re-acquire gap and no new copy of the original paid allowance.
    return ({'key':FENCE,'value':grant},restarting)if invocation is not None else {'key':FENCE,'value':grant}


def restore_source(state_root,destination,contract):
    from .delta_checkpoints import DeltaCheckpoints
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest
    source=Path(state_root)/'runs'/core.SOURCE_RUN
    cp=DeltaCheckpoints(source,{'work':Path(destination)/'work','m3_runtime':Path(destination)/'m3_runtime'},lambda:None,
        {'bundle_sha256':core.SOURCE_BUNDLE,'run_id':core.SOURCE_RUN})
    latest=cp.latest()
    if latest is None or cp.head!={'ordinal':core.SOURCE_ORDINAL,'sha256':core.SOURCE_HEAD}:
        raise RuntimeError('Paid source head changed; do not infer a newer cut')
    cp.restore();return Path(destination)/'work'


def finish(owners,config,grant,result):
    if(result.get('status')not in('complete','partial')or result.get('error')
            or result.get('unknown_cost',{}).get('input_tokens')or result.get('unknown_cost',{}).get('output_tokens')):return False
    marker={'manifest_sha256':config['manifest_sha256'],'run_id':RUN,'status':result['status'],
            'terminal_review':deepcopy(result.get('terminal_review'))}
    key=FENCE+':terminal'
    if owners.get(key)is None and owners.get('global-cpu-owner')!=core.OWNER:raise RuntimeError('Paid owner changed before finish')
    if not owners.put(key,marker,skip_if_exists=True)and owners.get(key)!=marker:raise RuntimeError('Continuation terminal differs')
    if owners.get('global-cpu-owner')==core.OWNER:owners.pop('global-cpu-owner')
    return True


def execute_resume(bundle_id,run_id,spec_relative,**kwargs):
    from .restart_service import execute
    return execute('catalog-recovery',bundle_id,run_id,spec_relative,**kwargs)
