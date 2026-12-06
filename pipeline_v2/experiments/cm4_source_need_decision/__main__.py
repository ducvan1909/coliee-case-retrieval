"""Local preparation/evaluation and explicitly AG-operated Qwen3.8 stage1."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from . import experiment


def auth(plan,root):
    from pipeline_v2.configuration import load_configuration
    cfg=load_configuration(root,env_file=root/'pipeline_v2/.env')
    actual,expected=cfg.snapshot(),deepcopy(plan['execution']['configuration'])
    for v in(actual,expected):v['target'].pop('function_ids')
    experiment.require(actual==expected,'local config differs from frozen stage1 configuration')
    child=cfg.environment(os.environ)
    experiment.require(child.get('MODAL_PROFILE')==plan['execution']['profile'],'wrong SDK profile')
    for key in('MODAL_TOKEN_ID','MODAL_TOKEN_SECRET'):
        if key not in child:os.environ.pop(key,None)
    for key in('MODAL_PROFILE','MODAL_ENVIRONMENT'):os.environ[key]=child[key]


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','validate','run','collect','report','evaluate'))
    parser.add_argument('--root',type=Path,default=experiment.ROOT)
    parser.add_argument('--packets',type=Path);parser.add_argument('--configuration',type=Path)
    parser.add_argument('--run-id');parser.add_argument('--output',type=Path)
    parser.add_argument('--plan',type=Path);parser.add_argument('--journal',type=Path)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args(argv);root=args.root.resolve()
    if args.command=='prepare':
        experiment.require(all((args.packets,args.configuration,args.run_id,args.output)),'prepare arguments incomplete')
        plan=experiment.prepare(root,read_json(args.packets),read_json(args.configuration),args.run_id,args.output)
        print(json.dumps({'status':'STAGE1_LOCAL_PREPARED','run_id':plan['run_id'],'controller_calls':24,'provider_calls':0}))
        return
    experiment.require(args.plan is not None,'--plan required')
    plan=experiment.validate_plan(read_json(args.plan),root)
    if args.command=='validate'or args.dry_run:
        print(json.dumps({'status':'STAGE1_LOCAL_VALID_NO_RPC','run_id':plan['run_id'],'provider_calls':0,'controller_cap':24,
                          'stage2':plan['stage2']}));return
    experiment.require(args.journal is not None,'--journal required')
    if args.command in('run','collect'):
        auth(plan,root)
        result=experiment.run(plan,args.journal,root=root,collect_only=args.command=='collect')
    else:
        result=experiment.report(plan,args.journal,root=root,evaluate=args.command=='evaluate')
    if args.output:
        write_once(args.output,result)
        print(json.dumps({'status':result['status'],'output':str(args.output)}))
    else:print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
