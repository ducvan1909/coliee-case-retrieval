"""Verify timeout continuation release locally without remote collection/submission."""
import json
from hashlib import sha256
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[3]
    ready = json.loads(Path(__file__).with_name('READY.json').read_bytes())
    for name, expected in ready['pins'].items():
        if sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Release or prepared continuation drift: ' + name)
    from pipeline_v2.experiments.cm4_reranker_targeted import continuation
    payload, manifest = continuation.validate(root)
    if payload['binding'] != ready['input_binding'] or manifest['binding'] != ready['continuation_binding']:
        raise ValueError('Prepared continuation differs from release')
    print(json.dumps({'status': 'PASS_OFFLINE', 'max_new_calls': manifest['max_new_calls'],
                      'expected_new_input_tokens': manifest['expected_new_input_tokens'],
                      'remote_calls': 0}, indent=2))


if __name__ == '__main__':
    main()
