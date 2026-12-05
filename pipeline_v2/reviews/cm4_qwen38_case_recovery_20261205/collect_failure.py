"""Read-only export of the failed configured CPU call; no model or deployment."""
from hashlib import sha256
import json
import os
from pathlib import Path

from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest, write_once

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
OLD = ROOT / 'pipeline_v2/reviews/cm4_qwen38_case_053591_20261205'


def main():
    cfg = load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env')
    child = cfg.environment(os.environ)
    for key in ('MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET'):
        if key not in child:
            os.environ.pop(key, None)
    for key in ('MODAL_PROFILE', 'MODAL_ENVIRONMENT'):
        os.environ[key] = child[key]
    import modal
    from modal.config import _profile
    from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import task_info
    assert _profile == 'ducvan122006'
    assert modal.Workspace.from_context().hydrate().name == 'ducvan122006'
    plan = read_json(OLD / 'BOUND_PLAN.json')
    launch = read_json(OLD / 'launch.json')
    sub = read_json(OLD / 'execution/submission.json')
    call = modal.FunctionCall.from_id(sub['call_id'])
    def row(v):
        return {'call_id': v.function_call_id, 'input_id': v.input_id,
                'task_id': v.task_id, 'status': getattr(v.status, 'name', str(v.status)),
                'children': [row(c) for c in v.children]}
    graph = [row(v) for v in call.get_call_graph()]
    assert len(graph) == 1 and graph[0]['status'] == 'FAILURE' and not graph[0]['children']
    store = modal.Dict.from_name(plan['configuration']['target']['storage']['owners'], environment_name='main').hydrate()
    launch_key = 'configured-experiment:' + sha256(__import__('pipeline_v2.configuration.core', fromlist=['canonical']).canonical(launch)).hexdigest()
    keys = ['global-cpu-owner', 'configured-operator:' + plan['run_id'],
            'configured-run:' + plan['run_id'], launch_key]
    owners = {key: store.get(key) for key in keys}
    task = owners[launch_key]['worker_restart']['initial_task_id']
    task_state = task_info(task)
    assert task_state['finished_at'] > 0 and task_state['status'] in (
        'GENERIC_STATUS_FAILURE', 'GENERIC_STATUS_SUCCESS',
        'GENERIC_STATUS_TERMINATED', 'GENERIC_STATUS_TIMEOUT')
    assert store.get(launch_key + ':restart-after:' + task) is None
    volume = modal.Volume.from_name(plan['configuration']['target']['storage']['state'], environment_name='main').hydrate()
    prefix = 'runs/' + plan['run_id']
    files = {}
    output = OUT / 'predecessor-state'
    for item in volume.iterdir(prefix, recursive=True):
        if getattr(getattr(item, 'type', None), 'name', None) == 'DIRECTORY':
            continue
        name = str(item.path).lstrip('/')
        if not name.startswith(prefix + '/'):
            raise RuntimeError('Unexpected state export path')
        relative = name[len(prefix) + 1:]
        from pipeline_v2.experiments.cm4_modal_runtime.bundle import safe_relative
        safe_relative(relative)
        raw = b''
        for chunk in volume.read_file(name):
            raw += chunk
            if len(raw) > 4 * 1024**2:
                raise RuntimeError('Unexpected large pre-provider artifact')
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert target.read_bytes() == raw
        else:
            with target.open('xb') as stream:
                stream.write(raw)
        files[relative] = {'sha256': sha256(raw).hexdigest(), 'bytes': len(raw)}
    failure = None
    try:
        call.get(timeout=0)
    except Exception as exc:
        failure = {'type': type(exc).__name__, 'message': str(exc)}
    assert failure and failure['type'] == 'FileNotFoundError' and 'preflight.json' in failure['message']
    proof = {'version': 'cm4-configured-preprovider-proof-v1', 'source_run_id': plan['run_id'],
             'call_id': sub['call_id'], 'source_launch': launch, 'graph': graph,
             'task': task_state, 'failure': failure, 'owners': owners, 'files': files,
             'no_restart_edge': True, 'provider_calls': 0, 'CPU_billed_seconds': None,
             'local_artifact_pins': {p.relative_to(ROOT).as_posix(): digest(p) for p in
                 [OLD / 'BOUND_PLAN.json', OLD / 'launch.json', OLD / 'PREPARATION.json',
                  OLD / 'execution/submission.json', OLD / 'execution/admission.json']},
             'remote_writes': 0, 'model_calls': 0}
    write_once(OUT / 'PREDECESSOR.json', proof)
    print(json.dumps({'status': 'EXPORTED_FAILED_PREPROVIDER_CALL_READ_ONLY',
                      'call_id': sub['call_id'], 'state_files': len(files),
                      'task_status': task_state['status'], 'remote_writes': 0, 'model_calls': 0}))


if __name__ == '__main__':
    main()
