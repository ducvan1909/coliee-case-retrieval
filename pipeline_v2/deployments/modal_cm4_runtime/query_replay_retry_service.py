"""One guarded successor of the proven pre-provider checkpoint failure."""
from copy import deepcopy
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest
from . import query_replay_service as base

VERSION='cm4-query-replay-checkpoint-retry-v1'
RUN='cpu-query-replay-cpfix-053591-20261204-01'
STAGE='query-replay-retry'
FENCE='query-replay-checkpoint-retry-once:'+base.RUN
GRANT_KEY=FENCE
PROOF_SHA='bfc33ff676785897ed3e8eac1ace8d8a2328299bbe9bdb3902d1c9b6539fe9b0'
OLD_CALL='fc-01M90204CR89Y0J40PGG1PTWQK'
OLD_TASK='ta-01M90206R6AE5XYDBREQJDH5JR'
restore_source=base.restore_source
generation_failure=base.generation_failure


def require(ok,message):
    if not ok:raise RuntimeError('Query replay checkpoint retry: '+message)


def launch(manifest_sha,contract,proof):
    require(fingerprint(proof)==PROOF_SHA,'exact read-only predecessor proof required')
    base.validate_config(proof['source_launch'],proof['source_launch']['manifest_sha256'],base.RUN)
    require(contract==proof['source_launch']['source_contract'],'unchanged frozen source contract')
    return {**base.launch(manifest_sha,contract),'version':VERSION,'target_run_id':RUN,
            'predecessor_proof':deepcopy(proof)}


def validate_config(config,manifest_sha,run_id):
    require(config==launch(manifest_sha,config['source_contract'],config['predecessor_proof'])
            and run_id==RUN,'exact finite retry launch required')
    return config


def _graph():
    import modal
    def row(v):return {'call_id':v.function_call_id,'input_id':v.input_id,'task_id':v.task_id,
        'status':getattr(v.status,'name',str(v.status)),'children':[row(x)for x in v.children]}
    return [row(v)for v in modal.FunctionCall.from_id(OLD_CALL).get_call_graph()]


def _failure():
    import modal
    try:modal.FunctionCall.from_id(OLD_CALL).get(timeout=0)
    except Exception as exc:return {'type':type(exc).__name__,'message':str(exc)}
    raise RuntimeError('Predecessor unexpectedly returned a result')


def state_files(state_root):
    root=contained(state_root,'runs/'+base.RUN)
    require(root.is_dir(),'missing failed predecessor state')
    files={}
    for p in root.rglob('*'):
        require(not p.is_symlink(),'predecessor state symlink')
        if p.is_file():files[p.relative_to(root).as_posix()]={'sha256':digest(p),'bytes':p.stat().st_size}
    return files


def inspect_predecessor(config,owners,state_root=None,current_invocation=None,*,
        inspect_task=None,load_graph=None,load_failure=None,load_state=None,target_absent=None):
    validate_config(config,config['manifest_sha256'],RUN)
    proof=config['predecessor_proof']
    base.inspect_predecessor(proof['source_launch'],owners)
    for key,value in proof['owners'].items():
        if key=='global-cpu-owner' and owners.get('independent-case-terminal:'+RUN)is not None:continue
        require(owners.get(key)==value,'predecessor owner/grant changed: '+key)
    require(owners.get(base.FENCE+':restart-after:'+OLD_TASK)is None,'unaccounted predecessor takeover')
    require((inspect_task or worker_restart.task_info)(OLD_TASK)==proof['task'],'old writer not positively terminal')
    graph=(load_graph or _graph)()
    expected=deepcopy(proof['graph'])
    # Modal may populate the formerly empty task ID after the captured failure.
    if isinstance(graph,list)and len(graph)==1 and graph[0].get('task_id')==OLD_TASK:
        expected[0]['task_id']=OLD_TASK
    require(graph==expected,'old CPU graph changed or provider child exists')
    require((load_failure or _failure)()==proof['failure'],'old terminal failure changed')
    if load_state is not None or state_root is not None:
        require((load_state()if load_state is not None else state_files(state_root))==proof['files'],
                'predecessor state changed; zero provider calls no longer proven')
    else:require(current_invocation=='metadata-only','state verification required')
    if current_invocation is None:
        absent=target_absent()if target_absent else not contained(state_root,'runs/'+RUN).exists()
        require(absent is True,'new retry target already exists')
    return {'status':'VERIFIED_PREPROVIDER_CHECKPOINT_FAILURE','predecessor_calls':0,
            'allowance_reset':False,'retained_owner':deepcopy(proof['owners']['global-cpu-owner'])}


def claim(owners,config,bundle_id,*,invocation=None,inspect_task=None,state_root=Path('/state'),
        predecessor_inspector=None):
    require(invocation is not None,'trusted current invocation required')
    worker_restart.validate_identity(invocation)
    require(bundle_id==config['manifest_sha256'][:24],'retry bundle binding differs')
    inspector=predecessor_inspector or inspect_predecessor
    existing=owners.get(FENCE)
    inspector(config,owners,state_root,current_invocation=invocation if existing is not None else None)
    candidate={'version':VERSION,'run_id':RUN,'manifest_sha256':config['manifest_sha256'],
        'owner':deepcopy(config['predecessor_proof']['owners']['global-cpu-owner']),
        'predecessor_proof_sha256':PROOF_SHA,'allowance_reset':False,
        'query_generation_calls':21,'review_controller_calls':1059,'combined_controller_cap':1109,
        'helper_allowance':deepcopy(config['runtime_profile']['helper_allowance'])}
    grant,restarting=worker_restart.admit(owners,FENCE,candidate,invocation,config,
        inspect_task=inspect_task or worker_restart.task_info)
    inspector(config,owners,state_root,current_invocation=invocation if restarting else None)
    return {'key':FENCE,'value':grant},restarting


def finish(owners,config,grant,result):
    from .restart_service import finish_fresh
    require(owners.get(FENCE)==grant['value'],'retry grant changed')
    require(owners.get(base.FENCE)==config['predecessor_proof']['owners'][base.FENCE],
            'old replay grant changed')
    return finish_fresh(owners,config,grant,result)


def execute_replay(bundle_id,run_id,spec_relative,**kwargs):
    from .restart_service import execute
    return execute(STAGE,bundle_id,run_id,spec_relative,**kwargs)
