"""Hash the scoped offline delivery, excluding its own inventory file."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--verify',action='store_true');args=p.parse_args()
    destination=HERE/'ARTIFACT_SHA256.json';files=[ROOT/'pipeline_v2/docs/CM4_CURRENT.md']
    for directory in (HERE,ROOT/'pipeline_v2/experiments/cm4_q313_review'):
        files.extend(r for r in directory.rglob('*') if r.is_file() and r!=destination and '__pycache__' not in r.parts)
    inventory={r.relative_to(ROOT).as_posix():sha256(r.read_bytes()).hexdigest() for r in sorted(files)}
    if args.verify:assert inventory==json.loads(destination.read_bytes()),'Delivery changed'
    else:destination.write_text(json.dumps(inventory,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(files=len(inventory),verified=args.verify)))


if __name__=='__main__':main()
