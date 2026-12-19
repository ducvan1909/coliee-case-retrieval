"""Write or verify SHA256 of the offline delivery files (excluding this inventory)."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    destination = HERE/'ARTIFACT_SHA256.json'
    files = [ROOT/'pipeline_v2/docs/CM4_CURRENT.md']
    for directory in (HERE, ROOT/'pipeline_v2/experiments/cm4_q311_history'):
        files.extend(path for path in directory.rglob('*') if path.is_file() and
            path != destination and '__pycache__' not in path.parts)
    inventory = {path.relative_to(ROOT).as_posix():sha256(path.read_bytes()).hexdigest()
        for path in sorted(files)}
    if args.verify:
        assert inventory == json.loads(destination.read_bytes()), 'Delivery files changed'
    else:
        destination.write_text(json.dumps(inventory, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(files=len(inventory), verified=args.verify)))


if __name__ == '__main__':
    main()
