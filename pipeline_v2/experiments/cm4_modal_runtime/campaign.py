"""One AG command for T1 matched retrieval, then T3 fresh native review."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from .bundle import digest,read_json,write_once

VERSION='cm4-completion-campaign-v1'


def prepare(root,*,retry=False,pin_retry=False,query_upgrade=False):
    from .handoff_prepare import prepare as package_prepare,consolidated_request,matched_request,matched_retry_request,matched_pin_retry_request,query_comparison_request
    root=Path(root).resolve()
    packages=[]
    if retry and pin_retry:raise ValueError('Select one fixed successor campaign')
    if query_upgrade and(retry or pin_retry):raise ValueError('New query experiment is not a retry of old grants')
    for request in ((query_comparison_request(root)if query_upgrade else matched_pin_retry_request(root) if pin_retry else matched_retry_request(root) if retry else matched_request(root)),consolidated_request(root)):
        result=package_prepare(root,request)
        package=Path(result['package']);plan=read_json(package/'plan.json')
        packages.append({'stage':plan['stage'],'package':str(package.relative_to(root)),
                         'plan_sha256':digest(package/'plan.json'),'bundle_id':plan['bundle_id']})
    from pipeline_v2.agent_harness.contracts import fingerprint
    value={'version':'cm4-attribution-query-supplement-campaign-v2'if query_upgrade else 'cm4-pin-retry-campaign-v1' if pin_retry else VERSION if not retry else 'cm4-relocation-retry-campaign-v1','packages':packages,
           'order':['attribution-query-supplement'if query_upgrade else 'retrieval-compare-pin-retry' if pin_retry else 'retrieval-compare-retry' if retry else 'retrieval-compare','fresh-case'],
           'controller_calls_in_t1':4 if query_upgrade else 0,'inference_actor':'AG/user','prepare_provider_calls':0}
    path=root/'cache/cm4-completion'/(fingerprint(value)[:24]+'.json')
    if path.exists():
        if read_json(path)!=value:raise ValueError('Existing campaign differs')
    else:
        write_once(path,value)
        with path.with_suffix('.sha256').open('x',encoding='ascii') as stream:stream.write(digest(path)+'\n')
    return {'campaign':str(path),'packages':packages,'provider_calls':0}


def load(path,root):
    root=Path(root).resolve();path=Path(path).resolve()
    if path.with_suffix('.sha256').read_text(encoding='ascii').strip()!=digest(path):
        raise ValueError('Campaign seal differs')
    value=read_json(path)
    allowed={VERSION:['retrieval-compare','fresh-case'],
             'cm4-attribution-query-supplement-campaign-v2':['attribution-query-supplement','fresh-case'],
             'cm4-attribution-query-campaign-v1':['attribution-query-compare','fresh-case'],
             'cm4-relocation-retry-campaign-v1':['retrieval-compare-retry','fresh-case'],
             'cm4-pin-retry-campaign-v1':['retrieval-compare-pin-retry','fresh-case']}
    if value.get('version')not in allowed or value['order']!=allowed[value['version']] or len(value['packages'])!=2:
        raise ValueError('Exact T1 then T3 campaign required')
    for stage,row in zip(value['order'],value['packages']):
        package=(root/row['package']).resolve()
        if not package.is_relative_to(root/'cache/cm4-prepared') or row['stage']!=stage:
            raise ValueError('Campaign package path/stage differs')
        if digest(package/'plan.json')!=row['plan_sha256']:raise ValueError('Campaign plan changed')
        plan=read_json(package/'plan.json')
        if plan['bundle_id']!=row['bundle_id'] or plan['stage']!=stage:raise ValueError('Campaign binding differs')
    return value


def plan_steps(package,root):
    package=Path(package);execution=package/'execution'
    def command(name):return [sys.executable,'-B','-m','pipeline_v2.experiments.cm4_modal_runtime.handoff',
                              name,'--package',str(package),'--root',str(root)]
    if (execution/'submission.json').exists() or (execution/'result.json').exists():
        return [('collect',command('collect'))]
    if (execution/'admission.json').exists():
        raise ValueError('Admission without saved call ID; preserve unknown and never resubmit')
    return [(name,command(name)) for name in ('inspect','preflight')]+[
        ('deploy_cpu',[sys.executable,'-m','modal','deploy','-m','pipeline_v2.deployments.modal_cm4_runtime.app'])]+[
        (name,command(name)) for name in ('upload','submit','collect')]


def run(path,root,*,dry_run=False):
    root=Path(root).resolve();campaign=load(path,root)
    cpu_deployed=False
    for row in campaign['packages']:
        package=root/row['package'];plan=read_json(package/'plan.json')
        env=os.environ.copy();env.update(MODAL_PROFILE=plan['profile'],MODAL_ENVIRONMENT=plan['environment'])
        for name,argv in plan_steps(package,root):
            if name=='deploy_cpu'and cpu_deployed and campaign['version']in('cm4-attribution-query-campaign-v1','cm4-attribution-query-supplement-campaign-v2'):continue
            print(json.dumps({'stage':row['stage'],'step':name,'argv':argv}),flush=True)
            if not dry_run:subprocess.run(argv,cwd=root,env=env,check=True)
            if name=='deploy_cpu':cpu_deployed=True
        if dry_run:
            print(json.dumps({'stage':row['stage'],'next':'fetch sealed review if fresh; offline gold evaluation'}))
            continue
        # Import the SDK/evaluator only after the explicit AG run command.
        os.environ.update(MODAL_PROFILE=plan['profile'],MODAL_ENVIRONMENT=plan['environment'])
        from .evaluation import collect_terminal_review,evaluate_package
        from .handoff_operator import collect
        collect(package,root=root)  # Validate saved call/result bindings again, no resend.
        if row['stage']=='fresh-case':collect_terminal_review(package,root)
        report=evaluate_package(package,root)
        result=read_json(package/'execution/result.json')['result']
        if result.get('owner_retained_for_inspection') or result['result'].get('status')!='complete':
            raise RuntimeError('Stage did not complete cleanly; preserve receipts, do not start another run')
        print(json.dumps({'stage':row['stage'],'evaluation':str(package/'execution/evaluation.json'),
                          'new_model_calls_for_evaluation':report['new_model_calls']}),flush=True)
    return {'status':'DRY_RUN' if dry_run else 'COMPLETED_AND_EVALUATED','campaign':str(path)}


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    prep=commands.add_parser('prepare');prep.add_argument('--root',type=Path,default=Path.cwd())
    execute=commands.add_parser('run');execute.add_argument('--plan',type=Path,required=True)
    execute.add_argument('--root',type=Path,default=Path.cwd());execute.add_argument('--dry-run',action='store_true')
    args=parser.parse_args(argv)
    result=prepare(args.root) if args.command=='prepare' else run(args.plan,args.root,dry_run=args.dry_run)
    print(json.dumps(result,indent=2));return 0


if __name__=='__main__':raise SystemExit(main())
