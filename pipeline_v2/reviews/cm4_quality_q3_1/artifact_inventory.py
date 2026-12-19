"""Inventory Q3.1 delivery artifacts only; no source or cache mutation."""
from hashlib import sha256
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent


def main():
    values = {}
    for path in sorted(HERE.rglob('*')):
        if not path.is_file() or '__pycache__' in path.parts or path.name == 'ARTIFACT_SHA256.json': continue
        raw = path.read_bytes()
        if path.suffix == '.json': json.loads(raw)
        values[path.relative_to(HERE).as_posix()] = dict(bytes=len(raw), sha256=sha256(raw).hexdigest())
    (HERE / 'ARTIFACT_SHA256.json').write_text(json.dumps(values, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(artifacts=len(values))))


if __name__ == '__main__': main()
