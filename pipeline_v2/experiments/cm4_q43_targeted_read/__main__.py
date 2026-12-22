"""Read source inventory and run only the isolated host prototype."""
import argparse
from pathlib import Path
from pipeline_v2.experiments.cm4_q31_review.contracts import read,write
from pipeline_v2.experiments.cm4_q312_review.__main__ import load_sources
from .core import execute

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    for flag in ('input','sources','output'):parser.add_argument('--'+flag,required=True)
    args=parser.parse_args(argv);out=Path(args.output).resolve()
    inventory=read(args.sources)
    protected=[Path(args.input).resolve(),Path(args.sources).resolve()]+[(Path(inventory['root'])/r['path']).resolve() for r in inventory['files']]
    if out in protected or out.exists():raise ValueError('Output must be new and separate from all inputs')
    write(args.output,execute(read(args.input),load_sources(args.sources)));return 0

if __name__=='__main__':raise SystemExit(main())
