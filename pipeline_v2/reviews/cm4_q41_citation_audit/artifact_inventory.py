"""Lock or verify committed audit artifacts, excluding local raw material."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--verify',action='store_true');args=p.parse_args()
    target=HERE/'CHECKSUMS.json'
    inventory={file.name:sha256(file.read_bytes()).hexdigest() for file in sorted(HERE.iterdir())
        if file.is_file() and file!=target}
    if args.verify:assert inventory==json.loads(target.read_bytes()),'Audit artifact changed'
    else:target.write_text(json.dumps(inventory,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(files=len(inventory),verified=args.verify)))


if __name__=='__main__':main()
