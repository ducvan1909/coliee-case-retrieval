"""Mock-only isolated pilot CLI. Never operational prepare or execute."""
import argparse,json
from . import core

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=['setup-mock','simulate','status','resume','stop'])
    parser.add_argument('--root',required=True);parser.add_argument('--manifest');parser.add_argument('--state-manifest');parser.add_argument('--policy');parser.add_argument('--session-id');parser.add_argument('--action');parser.add_argument('--fault')
    args=parser.parse_args(argv)
    try:
        if args.operation=='setup-mock':result=core.setup(args.manifest,args.state_manifest,args.root,core.read(args.policy))
        elif args.operation=='simulate':result=core.simulate(args.root,args.session_id,core.read(args.action),core.MockTransport(),fault=args.fault)
        else:result=getattr(core,args.operation)(args.root)
        print(json.dumps(result));return 0
    except Exception as error:print(json.dumps({'status':'BLOCKED','reason':str(error),'error_type':type(error).__name__,'runtime_ready':False}));return 2
