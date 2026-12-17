"""Verify immutable Q2.3a delivery/code bytes, not semantic quality or campaign pins."""
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]

def main():
    hashes=json.loads((HERE/'ARTIFACT_HASHES.json').read_text(encoding='utf-8'))
    for name,expected in hashes.items():
        p=(ROOT/name).resolve()
        if not p.is_relative_to(ROOT):raise ValueError('Artifact path outside checkout')
        if sha256(p.read_bytes()).hexdigest()!=expected:raise ValueError('Artifact changed: '+name)
    print(f'{len(hashes)} immutable delivery hashes PASS; no quality/operational approval asserted')

if __name__=='__main__':main()
