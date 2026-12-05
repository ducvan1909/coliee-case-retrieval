"""One successor of the proven configured gate failure; retain its owner/grants."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from pipeline_v2.configuration.core import canonical
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, digest

VERSION = 'cm4-configured-preprovider-recovery-v1'
STAGE = 'configured-recovery'
RUN = 'cpu-qwen38-053591-gatefix-20261205-01'
OLD_RUN = 'cpu-qwen38-053591-current-20261205-01'
FENCE = 'configured-preprovider-recovery-once:' + OLD_RUN
PROOF_SHA = '9959748f119f1a44fa4bd545836a0287465f7cbd5ff252599e426052040ae37c'


def require(value, message):
    if not value:
        raise RuntimeError('Configured pre-provider recovery: ' + message)


def validate_launch(config, manifest_sha, run_id, deployed_snapshot):
    from . import configured_service as base
    require(isinstance(config, dict) and config.get('version') == VERSION, 'version differs')
    proof = config.get('predecessor_proof')
    require(isinstance(proof, dict) and fingerprint(proof) == PROOF_SHA, 'sealed predecessor proof differs')
    normal = deepcopy(config)
    normal.pop('predecessor_proof')
    normal['version'] = base.VERSION
    base.validate_launch(normal, manifest_sha, run_id, deployed_snapshot)
    old = proof['source_launch']
    require(run_id == RUN and config['target_run_id'] == RUN and proof['source_run_id'] == OLD_RUN,
            'one fixed successor required')
    require(config['query_id'] == old['query_id'] == '053591.txt', 'query case differs')
    require(config['configuration'] == old['configuration'], 'source/model/caps/policy changed')
    require(config['max_new_controller_calls'] == old['max_new_controller_calls'] == 1109,
            'existing allowance must remain unchanged')
    require(proof['model_calls'] == proof['provider_calls'] == 0 and proof['no_restart_edge'] is True,
            'unspent provider prefix required')
    return deepcopy(config)


def state_files(state_root):
    folder = contained(state_root, 'runs/' + OLD_RUN)
    require(folder.is_dir(), 'predecessor state missing')
    files = {}
    for path in folder.rglob('*'):
        require(not path.is_symlink(), 'state symlink forbidden')
        if path.is_file():
            files[path.relative_to(folder).as_posix()] = {'sha256': digest(path), 'bytes': path.stat().st_size}
    return files


def _graph(call_id):
    import modal
    def row(v):
        return {'call_id': v.function_call_id, 'input_id': v.input_id, 'task_id': v.task_id,
                'status': getattr(v.status, 'name', str(v.status)), 'children': [row(c) for c in v.children]}
    return [row(v) for v in modal.FunctionCall.from_id(call_id).get_call_graph()]


def _failure(call_id):
    import modal
    try:
        modal.FunctionCall.from_id(call_id).get(timeout=0)
    except Exception as exc:
        return {'type': type(exc).__name__, 'message': str(exc)}
    raise RuntimeError('Predecessor unexpectedly returned a result')


def inspect_predecessor(config, owners, state_root=None, *, load_state=None,
                        inspect_task=None, load_graph=None, load_failure=None):
    validate_launch(config, config['manifest_sha256'], RUN, config['configuration'])
    return inspect_proof(config['predecessor_proof'], owners, state_root, load_state=load_state,
                         inspect_task=inspect_task, load_graph=load_graph, load_failure=load_failure)


def inspect_proof(proof, owners, state_root=None, *, load_state=None,
                  inspect_task=None, load_graph=None, load_failure=None):
    require(fingerprint(proof) == PROOF_SHA, 'sealed predecessor proof differs')
    for key, expected in proof['owners'].items():
        require(owners.get(key) == expected, 'predecessor owner/grant changed: ' + key)
    old_key = 'configured-experiment:' + sha256(canonical(proof['source_launch'])).hexdigest()
    old_task = proof['owners'][old_key]['worker_restart']['initial_task_id']
    require(owners.get(old_key + ':restart-after:' + old_task) is None, 'unaccounted predecessor takeover')
    task = (inspect_task or worker_restart.task_info)(old_task)
    require(task == proof['task'] and task['finished_at'] > 0, 'predecessor task no longer verified terminal')
    graph = (load_graph or _graph)(proof['call_id'])
    expected_graph = deepcopy(proof['graph'])
    if isinstance(graph, list) and len(graph) == 1 and graph[0].get('task_id') == old_task:
        expected_graph[0]['task_id'] = old_task
    require(graph == expected_graph and graph[0]['status'] == 'FAILURE' and not graph[0]['children'],
            'failed predecessor graph changed or provider child exists')
    require((load_failure or _failure)(proof['call_id']) == proof['failure'], 'terminal failure differs')
    require(load_state is not None or state_root is not None, 'full predecessor state evidence required')
    require((load_state() if load_state is not None else state_files(state_root)) == proof['files'],
            'checkpoint/state changed; zero provider prefix no longer proven')
    return {'status': 'VERIFIED_CONFIGURED_GATE_FAILURE_BEFORE_PROVIDER',
            'prior_controller_calls': 0, 'prior_embedding_calls': 0, 'prior_reranker_calls': 0,
            'allowance_reset': False, 'owner_retained': True}


def claim(owners, config, identity, *, state_root=Path('/state'), inspect_task=None,
          predecessor_inspector=None):
    worker_restart.validate_identity(identity)
    inspect = predecessor_inspector or inspect_predecessor
    inspect(config, owners, state_root)
    old_owner = deepcopy(config['predecessor_proof']['owners']['global-cpu-owner'])
    candidate = {'version': VERSION, 'run_id': RUN, 'manifest_sha256': config['manifest_sha256'],
                 'owner': old_owner, 'predecessor_proof_sha256': PROOF_SHA,
                 'max_new_controller_calls': 1109, 'allowance_reset': False,
                 'prior_controller_calls': 0, 'prior_embedding_calls': 0, 'prior_reranker_calls': 0}
    grant, restarting = worker_restart.admit(owners, FENCE, candidate, identity, config,
        inspect_task=inspect_task or worker_restart.task_info)
    inspect(config, owners, state_root)
    require(owners.get('global-cpu-owner') == old_owner, 'retained owner changed during successor admission')
    return {'key': FENCE, 'value': grant}, restarting
