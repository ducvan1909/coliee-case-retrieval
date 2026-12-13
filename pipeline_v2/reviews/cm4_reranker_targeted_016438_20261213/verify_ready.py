"""Read-only local release/input check; never imports Modal or submits calls."""
import json
from hashlib import sha256
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[3]
    ready = json.loads(Path(__file__).with_name('READY.json').read_bytes())
    for name, expected in ready['pins'].items():
        if sha256((root / name).read_bytes()).hexdigest() != expected:
            raise ValueError('Release artifact drift: ' + name)
    from pipeline_v2.experiments.cm4_reranker_targeted import core, replay
    payload = core.read(root / core.CACHE / 'input.json')
    core.validate(payload, root)
    if payload['binding'] != ready['input_binding']:
        raise ValueError('Prepared input differs from ready release')
    status = replay.status(root)
    print(json.dumps({'status': 'PASS_OFFLINE', 'input_binding': payload['binding'],
                      'runtime': status, 'remote_calls': 0}, indent=2))


if __name__ == '__main__':
    main()
