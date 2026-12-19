"""CPU-only bounded inventory CLI, no provider or corpus traversal."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_q31_review.contracts import read,write,strict
from .adapter import analyze_export


def load_sources(path):
    inventory=read(path)
    strict(inventory,('root','files'),('root','files'))
    root=Path(inventory['root']).resolve()
    sources={}
    for row in inventory['files']:
        strict(row,('case_id','path','sha256'),('case_id','path','sha256'))
        target=(root/row['path']).resolve()
        if not target.is_relative_to(root) or row['case_id'] in sources:raise ValueError('Invalid source inventory scope')
        raw=target.read_bytes()
        if sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Inventory source hash mismatch')
        sources[row['case_id']]=raw
    return sources


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True);parser.add_argument('--sources',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args(argv)
    if Path(args.output).resolve() in (Path(args.input).resolve(),Path(args.sources).resolve()):raise ValueError('Output must be separate')
    inventory=read(args.sources)
    if any(Path(args.output).resolve()==(Path(inventory['root'])/r['path']).resolve() for r in inventory['files']):raise ValueError('Output cannot overwrite source')
    sources=load_sources(args.sources)
    result=analyze_export(read(args.input),sources)
    write(args.output,result)
    print(json.dumps(dict(episodes=len(result),mode='ADVISORY_ONLY',runtime_changes=0)))
    return 0


if __name__=='__main__':raise SystemExit(main())
