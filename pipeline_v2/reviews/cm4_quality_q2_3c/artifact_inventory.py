"""Inventory review artifacts; excludes the inventory itself and Python cache."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    files = {}
    for path in sorted(HERE.rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts or path.name == 'ARTIFACT_SHA256.json':
            continue
        raw = path.read_bytes()
        if path.suffix == '.json':
            json.loads(raw)
        files[path.relative_to(HERE).as_posix()] = {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}
    target = HERE / 'ARTIFACT_SHA256.json'
    target.write_text(json.dumps(files, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'files': len(files), 'inventory': target.name}))


if __name__ == '__main__':
    main()
