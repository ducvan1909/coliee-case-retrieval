"""Administrative interruption of one pinned full-case run; never run a model."""
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path

from jsonschema import Draft202012Validator
from pipeline_v2.configuration.core import canonical
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once

VERSION = 'cm4-fullcase-retirement-v1'
RUN = 'cpu-qwen38-053591-gatefix-20261205-01'
OLD = 'cpu-qwen38-053591-current-20261205-01'
LAST_CALL = 'fc-01M92EXYKD16B00NGCMYBW5EF9'
ARCHIVE_KEY = 'configured-retirement:' + RUN
ROOT = Path(__file__).resolve().parents[3]


def require(value, message):
    if not value:
        raise RuntimeError('Full-case retirement: ' + message)


def local(root, name):
    root = Path(root).resolve()
    path = (root / name).resolve()
    require(path.is_relative_to(root) and not any(p.is_symlink() for p in (path, *path.parents)), 'unsafe local evidence path')
    return path


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def grant_specs(evidence, root=ROOT):
    old = read_json(local(root, evidence['original_launch_path']))
    recovery = read_json(local(root, evidence['recovery_launch_path']))
    require(old['target_run_id'] == OLD and recovery['target_run_id'] == RUN, 'launch run IDs differ')
    require(old['configuration'] == recovery['configuration'], 'recovery changed original configuration')
    return [('configured-experiment:' + sha256(canonical(old)).hexdigest(), OLD, old),
            ('configured-preprovider-recovery-once:' + OLD, RUN, recovery)]


def validate_evidence(evidence, root=ROOT):
    require(evidence.get('version') == 'cm4-fullcase-retirement-evidence-v1' and evidence['run_id'] == RUN,
            'one pinned retirement evidence contract required')
    for name, pin in evidence['local_artifact_pins'].items():
        require(digest(local(root, name)) == pin, 'local evidence changed: ' + name)
    require(evidence['configuration']['models']['controller']['model'] == 'Qwen/Qwen3.8-27B-FP8', 'Qwen3.8 required')
    require(evidence['checkpoint']['ordinal'] == 2055 and evidence['checkpoint']['prefix'] == 'runs/' + RUN,
            'checkpoint scope changed')
    require(evidence['last_call']['call_id'] == LAST_CALL, 'last paid call changed')
    require(evidence['history']['completed_effects'] == 587 and evidence['history']['completed_helpers'] == 66,
            'expected completed descriptor coverage changed')
    require(evidence['expected_owners']['global-cpu-owner'] == evidence['expected_owner'], 'owner proof differs')
    specs = grant_specs(evidence, root)
    calls = evidence['cpu_calls']
    require(len(calls) == 2 and {c['grant_key'] for c in calls} == {g[0] for g in specs}, 'both original/recovery CPU calls required')
    require({c['call_id'] for c in calls} == {'fc-01M91ZQWM0WNBWF92G6AME24ZC', 'fc-01M924KJ5GRQ15MT1PCS7PA9AX'},
            'CPU call IDs differ')
    validate_last(evidence, read_json(local(root, evidence['last_call']['raw_path'])), root)
    raw = read_json(local(root, evidence['last_call']['raw_path']))
    require(evidence['last_call']['known_usage'] == {'input_tokens': raw['input_tokens'],
        'output_tokens': raw['output_tokens'], 'provider_seconds': raw['latency_seconds']}, 'last usage differs from raw')
    chain = read_json(local(root, evidence['chain_path']))
    require([r['ordinal'] for r in chain] == list(range(1, 2056)) and chain[-1]['sha256'] == evidence['checkpoint']['sha256'],
            'local frozen chain differs')
    files = read_json(local(root, evidence['files_path']))
    descriptors = []
    for name, pin in files.items():
        if name.endswith('/raw.json') and (name.startswith('work/effects/') or name.startswith('work/helper-rpc/calls/')):
            descriptors.append({'path': name, 'component': 'controller' if name.startswith('work/effects/') else 'helper',
                                'remote_path': evidence['checkpoint']['prefix'] + '/blobs/' + pin['sha256'],
                                'sha256': pin['sha256'], 'bytes': pin['bytes']})
    require(sorted(descriptors, key=lambda r:r['path']) == sorted(evidence['cost_raw_descriptors'], key=lambda r:r['path'])
            and len(descriptors) == 653 and sum(r['component'] == 'controller' for r in descriptors) == 587,
            'paid descriptor coverage differs from pinned checkpoint files')
    return deepcopy(evidence)


def validate_last(evidence, raw, root=ROOT):
    attempt = read_json(local(root, evidence['last_call']['attempt_path']))
    submission = read_json(local(root, evidence['last_call']['submission_path']))
    require(submission.get('call_id') == LAST_CALL and attempt['component'] == 'controller' and attempt['ordinal'] == 588,
            'last effect attempt/submission binding differs')
    args = attempt['payload']['args']
    from pipeline_v2.experiments.cm4_modal_runtime.effects import encoded
    require(attempt['payload_sha256'] == sha256(encoded(attempt['payload'])).hexdigest(), 'last payload hash differs')
    require(len(args) == 3 and isinstance(args[0], str) and isinstance(args[1], dict), 'last generation args malformed')
    require(raw == read_json(local(root, evidence['last_call']['raw_path'])), 'last returned raw differs from pinned audit')
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport, ProfiledQwenTransport
    model = evidence['configuration']['models']['controller']
    transport = ProfiledQwenTransport(local(root, model['tokenizer_dir']), model_profile=model,
        resources=evidence['configuration']['resources'], remote_factory=lambda: None, wait_seconds=None)
    tokens = transport._count_prompt(args[0])
    ModalQwenTransport._model_reply(raw, tokens, args[2], {}, model_profile=model)
    policy = evidence['last_call']['structured_outputs_policy']
    require(raw.get('structured_outputs_policy') == policy, 'last decoder/source policy differs')
    require(raw.get('finish_reason') == 'stop' and raw.get('runtime_evidence', {}).get('enable_thinking') is False,
            'last paid generation not complete')
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'duplicate output key')
            result[key] = value
        return result
    parsed = json.loads(raw['text'], object_pairs_hook=pairs,
                        parse_constant=lambda _: (_ for _ in ()).throw(RuntimeError('Nonfinite JSON')))
    Draft202012Validator(args[1]).validate(parsed)
    require(finite(raw.get('latency_seconds')), 'last latency unknown')
    return deepcopy(raw)


def graph_row(value):
    return {'call_id': value.function_call_id, 'input_id': value.input_id, 'task_id': value.task_id,
            'status': getattr(value.status, 'name', str(value.status)), 'children': [graph_row(c) for c in value.children]}


class RemoteObserver:
    """Only task inspection, call collection and state-volume reads; no spawn."""
    def __init__(self, evidence, modal, volume):
        self.evidence, self.modal, self.volume = evidence, modal, volume

    def task(self, task_id):
        from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import task_info
        return task_info(task_id)

    def graph(self, call_id):
        return [graph_row(v) for v in self.modal.FunctionCall.from_id(call_id).get_call_graph()]

    def result(self, call_id):
        return self.modal.FunctionCall.from_id(call_id).get(timeout=0)

    def bytes(self, path):
        return b''.join(self.volume.read_file(path))

    def checkpoint(self):
        cp = self.evidence['checkpoint']
        prefix = cp['prefix'] + '/generations/'
        names = {str(v.path).lstrip('/') for v in self.volume.iterdir(prefix, recursive=False)
                 if getattr(getattr(v, 'type', None), 'name', None) != 'DIRECTORY'}
        expected = {prefix + f'{n:020d}' + suffix for n in range(1, cp['ordinal'] + 1) for suffix in ('.json', '.sha256')}
        require(names == expected, 'remote checkpoint publication advanced, missing or foreign')
        interrupted = cp['prefix'] + '/interrupted-publications'
        # Listing the run root avoids relying on a missing-directory exception
        # type from the SDK. Any interrupted publication is unexpected here.
        roots = list(self.volume.iterdir(cp['prefix'], recursive=False))
        require(not any(str(v.path).lstrip('/').rstrip('/') == interrupted for v in roots),
                'unexpected interrupted publication namespace')
        path = prefix + f"{cp['ordinal']:020d}"
        raw = self.bytes(path + '.json')
        pin = sha256(raw).hexdigest()
        require(pin == cp['sha256'] and self.bytes(path + '.sha256').decode().strip() == pin, 'remote checkpoint head differs')
        value = json.loads(raw)
        require(value['ordinal'] == cp['ordinal'] and value['binding'] == cp['binding'], 'remote head binding differs')
        return {'ordinal': cp['ordinal'], 'sha256': pin, 'binding': value['binding'], 'generation_files': len(names)}


def snapshot(evidence, owners, observer, root=ROOT, *, released=False):
    """Reinspect exact grants and every known restart task before any release."""
    owner = owners.get('global-cpu-owner')
    require(owner == evidence['expected_owner'] or released and owner is None, 'global owner differs; never release another run')
    preserve = {}
    for key, expected in evidence['expected_owners'].items():
        if key == 'global-cpu-owner':
            continue
        require(owners.get(key) == expected, 'predecessor grant/fence differs: ' + key)
        preserve[key] = deepcopy(expected)
    terminal_tasks, graphs, edges = {}, {}, {}
    calls = {c['grant_key']: c['call_id'] for c in evidence['cpu_calls']}
    for key, run_id, launch in grant_specs(evidence, root):
        grant = owners.get(key)
        require(isinstance(grant, dict) and grant.get('owner') == evidence['expected_owner'] and grant.get('allowance_reset') is False,
                'native grant differs: ' + key)
        restart = grant.get('worker_restart', {})
        require(restart.get('function_call_id') == calls[key] and restart.get('config_sha256') == sha256(canonical(launch)).hexdigest(),
                'native restart call/config binding differs')
        preserve[key] = deepcopy(grant)
        task = restart.get('initial_task_id')
        visited = set()
        while True:
            require(isinstance(task, str) and task.startswith('ta-') and task not in visited, 'restart chain invalid')
            visited.add(task)
            state = observer.task(task)
            require(state.get('task_id') == task and finite(state.get('finished_at')) and state['finished_at'] > 0
                    and state.get('status') in ('GENERIC_STATUS_TERMINATED', 'GENERIC_STATUS_SUCCESS',
                                              'GENERIC_STATUS_FAILURE', 'GENERIC_STATUS_TIMEOUT'), 'writer task not terminal')
            terminal_tasks[task] = state
            edge_key = key + ':restart-after:' + task
            edge = owners.get(edge_key)
            edges[edge_key] = deepcopy(edge)
            if edge is None:
                break
            require(edge.get('predecessor_task_id') == task and edge.get('function_call_id') == calls[key]
                    and edge.get('config_sha256') == restart['config_sha256'], 'restart edge differs')
            task = edge.get('task_id')
        graph = observer.graph(calls[key])
        require(isinstance(graph, list) and len(graph) == 1 and graph[0]['call_id'] == calls[key]
                and graph[0]['status'] in ('SUCCESS', 'FAILURE', 'TERMINATED', 'TIMEOUT')
                and not graph[0]['children'], 'CPU call not terminal or unknown children')
        graphs[calls[key]] = graph
    last_graph = observer.graph(LAST_CALL)
    require(isinstance(last_graph, list) and len(last_graph) == 1 and last_graph[0]['call_id'] == LAST_CALL
            and last_graph[0]['status'] == 'SUCCESS' and not last_graph[0]['children'], 'last paid call not SUCCESS')
    last = validate_last(evidence, observer.result(LAST_CALL), root)
    return {'preserved_owners': preserve, 'restart_edges': edges, 'terminal_tasks': terminal_tasks, 'cpu_graphs': graphs,
            'checkpoint': observer.checkpoint(), 'last_call_graph': last_graph, 'last_raw': last}


def collect_cost(evidence, observer):
    """Verify every available raw descriptor; known floor never hides missing usage."""
    rows = []
    for index, row in enumerate(evidence['cost_raw_descriptors'], 1):
        raw = observer.bytes(row['remote_path'])
        require(len(raw) == row['bytes'] and sha256(raw).hexdigest() == row['sha256'], 'paid raw descriptor differs')
        value = json.loads(raw)
        tokens = value.get('input_tokens') if isinstance(value, dict) else None
        output = value.get('output_tokens') if isinstance(value, dict) else None
        seconds = value.get('latency_seconds', value.get('remote_elapsed_seconds')) if isinstance(value, dict) else None
        rows.append({'path': row['remote_path'], 'sha256': row['sha256'], 'component': row['component'],
                     'input_tokens': tokens if type(tokens) is int and tokens >= 0 else None,
                     'output_tokens': output if type(output) is int and output >= 0 else None,
                     'provider_seconds': seconds if finite(seconds) else None})
        if index % 50 == 0:
            print(json.dumps({'phase': 'retirement_cost_readonly_collection', 'verified_raws': index,
                              'total_raws': len(evidence['cost_raw_descriptors'])}), flush=True)
    last = evidence['last_call']['known_usage']
    rows.append({'path': 'last-paid-call-collected-outside-checkpoint', 'component': 'controller', **last})
    return {'rows': rows, 'raw_descriptors_validated': len(rows) - 1,
            'known_input_tokens': sum(r.get('input_tokens') or 0 for r in rows),
            'known_output_tokens': sum(r.get('output_tokens') or 0 for r in rows),
            'known_provider_seconds': sum(r.get('provider_seconds') or 0 for r in rows),
            'unknown_input_rows': sum(r.get('input_tokens') is None for r in rows),
            'unknown_output_rows': sum(r.get('output_tokens') is None for r in rows),
            'unknown_latency_rows': sum(r.get('provider_seconds') is None for r in rows),
            'CPU_billed_seconds': None, 'GPU_billed_seconds': None, 'money_cost': None,
            'cost_is_known_floor': True, 'new_inference_calls': 0}


def put_once(owners, key, value):
    existing = owners.get(key)
    if existing is not None:
        require(existing == value, 'immutable retirement record conflict: ' + key)
    else:
        require(owners.put(key, value, skip_if_exists=True) is True or owners.get(key) == value,
                'retirement write uncertain/conflicting: ' + key)


def retire(evidence, owners, observer, *, root=ROOT, output=None):
    validate_evidence(evidence, root)
    archive = owners.get(ARCHIVE_KEY)
    current = owners.get('global-cpu-owner')
    require(current == evidence['expected_owner'] or current is None and archive is not None,
            'expected owner absent/changed without retirement archive')
    fresh = snapshot(evidence, owners, observer, root, released=current is None)
    if archive is None:
        costs = collect_cost(evidence, observer)
        result = {'status': 'failure', 'administrative_status': 'INTERRUPTED', 'safe_to_resume': False,
                  'run_id': RUN, 'query_id': '053591.txt', 'prediction': None,
                  'reason': 'User-directed administrative retirement; no pipeline completion or semantic-quality claim.',
                  'checkpoint': fresh['checkpoint'], 'last_paid_call_id': LAST_CALL,
                  'last_paid_raw': fresh['last_raw'], 'usage': costs}
        archive = {'version': VERSION, 'evidence_sha256': sha256(canonical(evidence)).hexdigest(),
                   'run_id': RUN, 'result': result, 'snapshot': fresh, 'owner_released_by_this_record': evidence['expected_owner'],
                   'resume_authorized': False, 'checkpoints_and_grants_preserved': True,
                   'successor_native_terminal_gate': False,
                   'successor_block_reason': 'retained predecessor owner proof fails after owner release; do not restore old owner',
                   'atomic_compare_and_swap': False}
        # Archive must be durable before native terminal markers or owner pop.
        put_once(owners, ARCHIVE_KEY, archive)
    else:
        require(archive['evidence_sha256'] == sha256(canonical(evidence)).hexdigest()
                and archive['snapshot'] == fresh, 'existing retirement archive/proof differs')
    if output is not None:
        path = Path(output)
        if path.exists():
            require(read_json(path) == archive, 'local archive copy differs')
        else:
            write_once(path, archive)
    for key, run_id, launch in grant_specs(evidence, root):
        result = deepcopy(archive['result'])
        result['run_id'] = run_id
        marker = {'result_sha256': sha256(canonical(result)).hexdigest(), 'run_id': run_id}
        put_once(owners, key + ':terminal', marker)
        put_once(owners, ARCHIVE_KEY + ':result:' + run_id, result)
    # Re-read every proof immediately before pop. This is not a CAS lease;
    # the operator must keep this administrative sequence exclusive.
    require(snapshot(evidence, owners, observer, root, released=current is None) == archive['snapshot'],
            'proof changed immediately before release')
    if current is not None:
        require(owners.get('global-cpu-owner') == evidence['expected_owner'], 'owner changed before exact release')
        removed = owners.pop('global-cpu-owner')
        require(removed == evidence['expected_owner'], 'popped owner differs; operator intervention required')
    require(owners.get('global-cpu-owner') is None, 'owner not released or another owner acquired slot')
    return {'status': 'FULLCASE_INTERRUPTED_OWNER_RELEASED', 'run_id': RUN, 'archive_key': ARCHIVE_KEY,
            'new_inference_calls': 0, 'resume_authorized': False, 'original_native_terminal_gate': True,
            'successor_native_terminal_gate': False, 'retained_owner_proof_now_fails': True,
            'archive_sha256': sha256(canonical(archive)).hexdigest(), 'usage': archive['result']['usage']}
