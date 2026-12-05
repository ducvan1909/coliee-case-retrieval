"""One successor after the pinned T1 relocation failure, never reset old grants."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.effects import encoded
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,read_json
from . import matched_service as base

VERSION='cm4-matched-preexecution-retry-v1'
STAGE='retrieval-compare-retry'
RUN='cpu-matched-053591-retry-20261203-01'
OLD_CALL='fc-01M8XJKDFC5MWYQFFX14Q09SMQ'
OLD_MANIFEST='3299d4a43edafd37121645077ee403df9622f71a633a09b59e504f6201a6d37d'
OLD_CONFIG_SHA='b53951a08a0388b2f235dddb1805effc9a0b1589732d40338c256a8f68ce00a5'
OLD_OWNER={'run_id':base.RUN,'bundle_id':OLD_MANIFEST[:24],'stage':base.STAGE,
           'nonce':'b56816a4ce9b4083871efa5e235d6ac3'}
FAILURE_RELATIVE='failure-diagnostics/0f8108dacd2548a6aa8f353932e9e5be/failure.json'
GRANT_KEY='matched-preexecution-retry-once:'+OLD_CALL
_TERMINAL={'GENERIC_STATUS_TERMINATED','GENERIC_STATUS_SUCCESS','GENERIC_STATUS_FAILURE','GENERIC_STATUS_TIMEOUT'}


def predecessor():
    return {'call_id':OLD_CALL,'run_id':base.RUN,'manifest_sha256':OLD_MANIFEST,
            'config_sha256':OLD_CONFIG_SHA,'owner':deepcopy(OLD_OWNER),
            'failure_relative':FAILURE_RELATIVE,'provider_calls_before_failure':0}


def launch(manifest_sha):
    value=base.launch(manifest_sha)
    value.update(version=VERSION,target_run_id=RUN,predecessor=predecessor(),allowance_reset=False)
    return value


def validate_config(config,manifest_sha,run_id):
    from pipeline_v2.experiments.cm4_modal_runtime import runtime_profile
    runtime_profile.validate(config.get('runtime_profile'),runtime_profile.apply({}))
    if config!=launch(manifest_sha) or run_id!=RUN:
        raise ValueError('Exact matched pre-execution retry configuration required')
    if type(config['max_new_controller_calls'])is not int or config['max_new_controller_calls']!=0:
        raise ValueError('Retry authorizes zero controller requests')
    for name in ('allow_provider_execution','allow_materialization','matched_retrieval_authorized'):
        if config[name]is not True:raise ValueError('Exact retry authorization required')
    if config['allowance_reset']is not False:raise ValueError('Retry cannot reset allowance')
    return config


def _graph():
    import modal
    def node(value):
        return {'call_id':value.function_call_id,'input_id':value.input_id,'task_id':value.task_id,
                'status':getattr(value.status,'name',str(value.status)),
                'children':[node(child)for child in value.children]}
    return [node(row)for row in modal.FunctionCall.from_id(OLD_CALL).get_call_graph()]


def local_state(state_root):
    old=contained(state_root,'runs/'+base.RUN)
    paths=[]
    for path in old.rglob('*'):
        if path.is_symlink():raise RuntimeError('Symlink in predecessor state')
        if path.is_file():paths.append(path.relative_to(old).as_posix())
    return {'paths':sorted(paths),'failure':read_json(contained(old,FAILURE_RELATIVE))}


def inspect_predecessor(config,owners,state_root=None,current_invocation=None,*,
                        inspect_task=None,load_graph=None,load_state=None,target_absent=None,check_target=True,
                        require_live_owner=True):
    """Read-only proof checked before and after successor admission."""
    validate_config(config,config['manifest_sha256'],RUN)
    retry_terminal=owners.get(GRANT_KEY+':terminal')
    completed=(current_invocation is not None and retry_terminal=={
        'manifest_sha256':config['manifest_sha256'],'run_id':RUN,'status':'complete'})
    # A later service may have completed and released the retained owner. Its
    # caller authenticates its own terminal marker; immutable predecessor proof
    # below is still mandatory. This is never supplied by a launch config.
    completed=completed or (current_invocation is not None and require_live_owner is False)
    if not completed and owners.get('global-cpu-owner')!=OLD_OWNER:
        raise RuntimeError('Exact failed T1 owner must remain held; never clear or replace it')
    old=owners.get(base.GRANT_KEY)
    old_launch=base.launch(OLD_MANIFEST)
    required={'version':base.VERSION,'run_id':base.RUN,'manifest_sha256':OLD_MANIFEST,
              'owner':OLD_OWNER,'source_run_id':base.SOURCE_RUN,'source_bundle_sha256':base.SOURCE_BUNDLE_SHA,
              'controller_requests':0,'helper_allowance':old_launch['runtime_profile']['helper_allowance']}
    if not isinstance(old,dict) or set(old)!=set(required)|{'worker_restart'} or any(old[k]!=v for k,v in required.items()):
        raise RuntimeError('Failed T1 grant changed')
    restart=old['worker_restart']
    if (restart.get('version')!=worker_restart.VERSION or restart.get('function_call_id')!=OLD_CALL
            or restart.get('config_sha256')!=sha256(encoded(old_launch)).hexdigest()):
        raise RuntimeError('Failed T1 invocation binding differs')
    worker_restart.validate_identity({'input_id':restart['input_id'],'function_call_id':OLD_CALL,
                                      'task_id':restart['initial_task_id']})
    if owners.get(base.GRANT_KEY+':terminal')is not None:
        raise RuntimeError('Predecessor already has a terminal-success marker')
    from .fresh_case_service import GRANT_KEY as fresh_grant
    if not completed and owners.get(fresh_grant)is not None:
        raise RuntimeError('Fresh T3 already admitted; do not start this retry campaign')
    edges={};tasks={};task=restart['initial_task_id'];apps=set()
    while True:
        if task in tasks:raise RuntimeError('Predecessor takeover cycle')
        info=(inspect_task or worker_restart.task_info)(task)
        if (info.get('task_id')!=task or not info.get('app_id') or type(info.get('finished_at'))not in(int,float)
                or info['finished_at']<=0 or info.get('status')not in _TERMINAL):
            raise RuntimeError('Predecessor task is not positively terminal')
        tasks[task]=info;apps.add(info['app_id'])
        key=base.GRANT_KEY+':restart-after:'+task;edge=owners.get(key)
        if edge is None:break
        if (edge.get('predecessor_task_id')!=task or edge.get('function_call_id')!=OLD_CALL
                or edge.get('config_sha256')!=restart['config_sha256']
                or worker_restart.stable_input_id(edge.get('input_id'))!=worker_restart.stable_input_id(restart['input_id'])):
            raise RuntimeError('Predecessor takeover binding changed')
        edges[key]=edge;task=edge.get('task_id')
        if not isinstance(task,str):raise RuntimeError('Invalid predecessor successor task')
    if len(apps)!=1:raise RuntimeError('Predecessor tasks belong to different apps')
    if current_invocation is not None:
        current=(inspect_task or worker_restart.task_info)(current_invocation['task_id'])
        if current.get('app_id')not in apps:raise RuntimeError('Retry runs in a different CPU app')
    graph=(load_graph or _graph)()
    if (not isinstance(graph,list) or len(graph)!=1 or graph[0].get('call_id')!=OLD_CALL
            or graph[0].get('status')!='FAILURE' or graph[0].get('children')!=[]
            or graph[0].get('task_id')not in ('',task)
            or worker_restart.stable_input_id(graph[0].get('input_id'))!=worker_restart.stable_input_id(restart['input_id'])):
        raise RuntimeError('Predecessor failed call graph changed')
    snapshot=(load_state() if load_state else local_state(state_root))
    if snapshot.get('paths')!=[FAILURE_RELATIVE]:
        raise RuntimeError('Predecessor has correctness/provider/extra state; not a pre-execution retry')
    failure=snapshot['failure'];message=failure.get('message','')
    expected_path='/tmp/cm4-runtime-runs/'+base.RUN+'/root/pipeline_v2/__init__.py'
    if (failure.get('error_type')!='ValueError' or expected_path not in message
            or 'is not in the subpath of' not in message or 'coliee-case-retrieval' not in message
            or failure.get('correctness_checkpoint_written')is not False
            or failure.get('last_acknowledged_checkpoint','missing')is not None
            or failure.get('resubmission_authorized')is not False):
        raise RuntimeError('Predecessor failure is not the pinned pre-provider relocation failure')
    if current_invocation is None and check_target:
        absent=target_absent() if target_absent else not contained(state_root,'runs/'+RUN).exists()
        if absent is not True:raise RuntimeError('Retry target must be absent before admission')
    return {'status':'VERIFIED_PREPROVIDER_RELOCATION_FAILURE','predecessor':predecessor(),
            'grant_sha256':fingerprint(old),'tasks':tasks,'edges':edges,
            'failure_sha256':fingerprint(failure),'old_provider_calls':0}


def claim(owners,config,bundle_id,*,invocation=None,inspect_task=None,state_root=Path('/state'),
          predecessor_inspector=None):
    if invocation is None:raise RuntimeError('Trusted retry invocation identity required')
    inspector=predecessor_inspector or inspect_predecessor
    exists=owners.get(GRANT_KEY)is not None
    evidence=inspector(config,owners,state_root,current_invocation=invocation if exists else None)
    candidate={'version':VERSION,'run_id':RUN,'manifest_sha256':config['manifest_sha256'],
               'owner':deepcopy(OLD_OWNER),'retained_predecessor':predecessor(),
               'predecessor_evidence_sha256':fingerprint(evidence),'controller_requests':0,
               'helper_allowance':deepcopy(config['runtime_profile']['helper_allowance']),
               'allowance_reset':False}
    grant,restarting=worker_restart.admit(owners,GRANT_KEY,candidate,invocation,config,
                                         inspect_task=inspect_task or worker_restart.task_info)
    inspector(config,owners,state_root,current_invocation=invocation if restarting else None)
    return {'key':GRANT_KEY,'value':grant},restarting


def execute_comparison(*args,**kwargs):
    import sys
    return base.execute_comparison(*args,service=sys.modules[__name__],**kwargs)
