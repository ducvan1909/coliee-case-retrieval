"""Exercise actual runtime.run_native -> isolated worker on the final query case package."""
from pathlib import Path
import json
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime import configured, runtime
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    plan = read_json(OUT / 'PREPARATION.json')
    manifest_path = ROOT / plan['manifest']['path']
    manifest = read_json(manifest_path)
    work = OUT / ('native-preflight-' + plan['bundle_id'])
    work.mkdir()
    spec = configured.build_spec(ROOT, manifest, digest(manifest_path), work, plan['configuration'], '053591.txt')
    path = work / 'configured-spec.json'
    write_once(path, spec)
    checkpoints = []
    def checkpoint(reason, changes=None):
        checkpoints.append({'reason': reason, 'changes': changes})
    started = perf_counter()
    assert not (work / 'preflight.json').exists() and not (work / 'recorded.json').exists()
    result = runtime.run_native(ROOT, manifest_path, path, work, checkpoint,
        mode='prepare', max_new_controller_calls=1109, allow_materialization=False,
        worker_entrypoint=OUT / 'native_preflight_worker.py')
    assert result['status'] == 'PASS_CLOUD_FRESH_CASE_PREFLIGHT' and result['provider_calls'] == 0
    assert result['runtime_profile']['query_source_context_policy'] == 'writer_source_v1'
    proof = {'status': 'PASS_ACTUAL_RUN_NATIVE_ISOLATED_WORKER_PREFLIGHT',
             'manifest_sha256': digest(manifest_path), 'query_case': '053591.txt',
             'result': result, 'checkpoints': checkpoints, 'elapsed_seconds': perf_counter() - started,
             'legacy_gate_files_absent': True, 'provider_calls': 0, 'mode': 'prepare',
             'production_runtime_sha256': digest(ROOT / 'pipeline_v2/experiments/cm4_modal_runtime/runtime.py'),
             'worker_lookup_forbidden_in_isolated_process': True, 'legal_quality_claim': False}
    write_once(OUT / 'ACTUAL_NATIVE_PREFLIGHT.json', proof)
    print(json.dumps({'status': proof['status'], 'input_tokens': result['prepared_input_tokens'],
                      'provider_calls': 0, 'elapsed_seconds': proof['elapsed_seconds']}))


if __name__ == '__main__':
    main()
