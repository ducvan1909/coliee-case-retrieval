"""Offline package pins; --seal after local validation, otherwise verify only."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seal', action='store_true')
    parser.add_argument('--supersede-unexecuted', action='store_true',
                        help='Archive and replace local READY only before campaign/execution exists')
    args = parser.parse_args()
    from pipeline_v2.experiments.cm4_reranker_compare.core import read, validate_input, write
    payload = read(HERE / 'input.json')
    requests = validate_input(payload)
    files = list((ROOT / 'pipeline_v2/experiments/cm4_reranker_compare').glob('*.py'))
    files += list(HERE.glob('*.py')) + list(HERE.glob('*.md'))
    files += [HERE / 'input.json', HERE / 'VALIDATION.json',
              ROOT / 'pipeline_v2/tests/test_reranker_compare.py',
              ROOT / 'pipeline_v2/docs/CM4_AG_MONITORING.md']
    pins = {str(p.relative_to(ROOT)).replace('\\', '/'): sha256(p.read_bytes()).hexdigest()
            for p in sorted(files)}
    validation = read(HERE / 'VALIDATION.json')
    if validation['status'] != 'PASS_LOCAL' or validation['new_model_calls'] != 0:
        raise ValueError('Local validation not passing')
    if args.seal:
        previous_sha = None
        ready_path = HERE / 'READY.json'
        if ready_path.exists():
            if not args.supersede_unexecuted:
                raise ValueError('READY already exists; explicit unexecuted supersession required')
            if (HERE / 'execution').exists() or (ROOT / 'cache/cm4-reranker-compare-20261206-campaign').exists():
                raise ValueError('Execution/campaign exists; cannot supersede this package')
            previous_raw = ready_path.read_bytes()
            previous_sha = sha256(previous_raw).hexdigest()
            archive = HERE / 'pre-module-fix' / previous_sha[:16] / 'READY.json'
            if not archive.exists() or archive.read_bytes() != previous_raw:
                raise ValueError('Prior READY must be archived verbatim before supersession')
            if read(ready_path)['input_binding'] != payload['binding']:
                raise ValueError('Supersession must preserve exact frozen input')
        value = {'status': 'READY_FOR_AG_PREFLIGHT',
              'remote_gpu_verified': False, 'input_binding': payload['binding'],
              'requests': len(requests), 'pairs': sum(len(r['documents']) for r in requests),
              'allowance': {'inspect_calls': 1, 'baseline_score_calls': 2, '4b_score_calls': 22,
                            'automatic_retries': 0}, 'pins': pins,
              'deploy_module': 'pipeline_v2.experiments.cm4_reranker_compare.modal_app',
              'supersedes_ready_sha256': previous_sha}
        if previous_sha:
            temporary = HERE / 'READY.next.json'
            write(temporary, value)
            temporary.replace(ready_path)
        else:
            write(ready_path, value)
    else:
        ready = read(HERE / 'READY.json')
        if ready['pins'] != pins or ready['input_binding'] != payload['binding']:
            raise ValueError('Package changed after local seal; do not execute')
    print(json.dumps({'status': 'PASS_LOCAL_PINS', 'pins': len(pins),
                      'requests': len(requests), 'pairs': sum(len(r['documents']) for r in requests),
                      'remote_calls': 0}))


if __name__ == '__main__':
    main()
