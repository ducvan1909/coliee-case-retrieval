"""Offline locked diagnosis and separate reviewer evaluation; no provider calls."""
import argparse
from pathlib import Path
from hashlib import sha256
from pipeline_v2.experiments.cm4_q31_review.contracts import read,write
from .adapter import analyze_export,digest,lock_analysis,evaluate_locked

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    a=sub.add_parser('analyze');a.add_argument('--input',required=True);a.add_argument('--q312-output',required=True);a.add_argument('--delivery');a.add_argument('--output',required=True)
    e=sub.add_parser('evaluate');e.add_argument('--locked',required=True);e.add_argument('--annotations',required=True);e.add_argument('--output',required=True)
    args=p.parse_args(argv)
    names=('input','q312_output','delivery') if args.command=='analyze' else ('locked','annotations')
    paths=[Path(getattr(args,k)).resolve() for k in names if getattr(args,k,None)]
    if Path(args.output).resolve() in paths:raise ValueError('Output must not overwrite inputs')
    if Path(args.output).exists():raise ValueError('Output must be new; preserve previous locks')
    if args.command=='analyze':
        source=read(args.input);outputs=read(args.q312_output);binding=dict(input_sha256=digest(source),q312_output_sha256=digest(outputs));delivery=read(args.delivery) if args.delivery else None
        if delivery is not None:binding['delivery_sha256']=digest(delivery)
        analysis=analyze_export(source,outputs,binding,delivery)
        analysis['file_bindings']={str(path):sha256(path.read_bytes()).hexdigest() for path in paths}
        result=lock_analysis(analysis)
    else:result=evaluate_locked(read(args.locked),read(args.annotations))
    write(args.output,result);return 0

if __name__=='__main__':raise SystemExit(main())
