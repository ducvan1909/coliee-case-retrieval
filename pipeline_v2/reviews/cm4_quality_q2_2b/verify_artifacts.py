"""Check delivery bytes only; this does not validate semantic quality."""
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]

def main():
    expected=json.loads((HERE/'ARTIFACT_HASHES.json').read_text(encoding='utf-8'))
    for name,digest in expected.items():
        path=(ROOT/name).resolve()
        if not path.is_relative_to(ROOT):
            raise ValueError('artifact outside checkout')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('changed artifact: '+name)
    print(f'{len(expected)} delivery hashes PASS; semantic quality not asserted')

if __name__=='__main__':
    main()
