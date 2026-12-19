"""Lock or verify scoped delivery file hashes, excluding the inventory itself."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    destination=HERE/'ARTIFACT_SHA256.json'
    files=[ROOT/'pipeline_v2/docs/CM4_CURRENT.md']
    for directory in (HERE,ROOT/'pipeline_v2/experiments/cm4_q312_review'):
        files.extend(p for p in directory.rglob('*') if p.is_file() and p!=destination and '__pycache__' not in p.parts)
    hashes={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in sorted(files)}
    if args.verify:assert hashes==json.loads(destination.read_bytes()),'Delivery changed'
    else:destination.write_text(json.dumps(hashes,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(files=len(hashes),verified=args.verify)))


if __name__=='__main__':main()
