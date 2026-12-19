"""Isolated Review pilot CLI; native execution requires verified sealed inputs."""
import argparse,json
from . import core,native

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation',choices=['setup-mock','simulate','status','resume','stop','prepare','preflight','verify','seal','execute'])
    parser.add_argument('--root',required=True);parser.add_argument('--manifest');parser.add_argument('--state-manifest');parser.add_argument('--policy');parser.add_argument('--session-id');parser.add_argument('--action');parser.add_argument('--fault')
    parser.add_argument('--assets-root')
    args=parser.parse_args(argv)
    try:
        is_native=(core.read(__import__('pathlib').Path(args.root)/'MANIFEST.json').get('schema')=='cm4-r32-native-pilot-v1') if (__import__('pathlib').Path(args.root)/'MANIFEST.json').exists() else False
        if args.operation=='prepare':result=native.prepare(args.manifest,args.state_manifest,args.root,core.read(args.policy),args.assets_root)
        elif args.operation=='execute':result=native.execute(args.root,args.session_id)
        elif args.operation in ('preflight','verify','seal'):result=getattr(native,args.operation)(args.root)
        elif is_native and args.operation in ('status','resume','stop'):result=getattr(native,args.operation)(args.root)
        elif args.operation=='setup-mock':result=core.setup(args.manifest,args.state_manifest,args.root,core.read(args.policy))
        elif args.operation=='simulate':result=core.simulate(args.root,args.session_id,core.read(args.action),core.MockTransport(),fault=args.fault)
        else:result=getattr(core,args.operation)(args.root)
        print(json.dumps(result));return 0
    except Exception as error:print(json.dumps({'status':'BLOCKED','reason':str(error),'error_type':type(error).__name__,'runtime_ready':False}));return 2
