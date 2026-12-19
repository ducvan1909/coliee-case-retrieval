"""CPU-only provenance-export adapter CLI."""
import argparse
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_q31_review.contracts import read, write
from .adapter import adapt_export
from .replay import replay_operations


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('analysis',choices=('adapt','replay'))
    parser.add_argument('--input',required=True)
    parser.add_argument('--output',required=True)
    args=parser.parse_args(argv)
    if Path(args.input).resolve()==Path(args.output).resolve(): raise ValueError('Separate input/output required')
    result=(adapt_export if args.analysis=='adapt' else replay_operations)(read(args.input))
    write(args.output,result)
    print(json.dumps(dict(analysis=args.analysis,episodes=len(result),mode='ADVISORY_ONLY',runtime_changes=0)))
    return 0


if __name__=='__main__': raise SystemExit(main())
