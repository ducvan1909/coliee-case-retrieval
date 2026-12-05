"""P1 local prepare/inspect; only explicit run can submit provider calls."""
import argparse
import json
from pathlib import Path
from .core import prepare,prepare_continuation,run,summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','prepare-continuation','inspect','run'))
    parser.add_argument('--root',type=Path,default=Path.cwd())
    parser.add_argument('--run-dir',type=Path,required=True)
    parser.add_argument('--reference-run',type=Path)
    parser.add_argument('--parent-run',type=Path)
    parser.add_argument('--controller-function-id')
    parser.add_argument('--limit',type=int)
    parser.add_argument('--allow-code-drift',action='store_true')
    args = parser.parse_args()
    if args.command=='prepare':
        if args.reference_run is None or args.limit is not None or args.allow_code_drift or args.parent_run is not None:
            parser.error('Prepare requires reference-run; limit/drift are not prepare options')
        result = prepare(args.root,args.run_dir,reference_run=args.reference_run,
                         controller_function_id=args.controller_function_id)
    elif args.command=='prepare-continuation':
        if (args.parent_run is None or args.reference_run is not None or args.controller_function_id is not None
                or args.limit is not None or args.allow_code_drift):
            parser.error('Continuation requires only parent-run and a fresh run-dir')
        result = prepare_continuation(args.root,args.run_dir,parent_run=args.parent_run)
    else:
        if args.reference_run is not None or args.controller_function_id is not None or args.parent_run is not None:
            parser.error('Reference/controller are frozen by prepare')
        if args.command=='run' and args.allow_code_drift:
            parser.error('Code drift is read-only inspect only')
        if args.command=='inspect' and args.limit is not None:
            parser.error('Limit belongs to run')
        result = run(args.run_dir,limit=args.limit) if args.command=='run' else summarize(args.run_dir,allow_code_drift=args.allow_code_drift)
    print(json.dumps({k:v for k,v in result.items() if k not in ('results','reference_files','raw_sources','code_binding')},ensure_ascii=False,indent=2))


if __name__=='__main__': main()
