import argparse
from pathlib import Path
from .core import read,write,probe,run

def main(argv=None):
    p=argparse.ArgumentParser();p.add_argument('command',choices=['probe','run']);p.add_argument('--spec',required=True);p.add_argument('--output',required=True);args=p.parse_args(argv)
    out=Path(args.output).resolve();package=Path(__file__).resolve().parent;report=package.parents[1]/'reviews/cm4_q43c_evidence_retention'
    if out.exists() or out==Path(args.spec).resolve() or not any(out.is_relative_to(root) for root in (package,report)):raise ValueError('Output must be new within Q43c folders')
    write(out,(probe if args.command=='probe' else run)(read(args.spec)));return 0
if __name__=='__main__':raise SystemExit(main())
