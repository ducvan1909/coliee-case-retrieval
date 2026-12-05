"""AG executes one fixed-survey query replay, never the previous fresh command."""
import argparse,json,os,subprocess
from pathlib import Path
from pipeline_v2.experiments.cm4_modal_runtime import campaign
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args();ready=read_json(OUT/'READY.json')
    if ready.get('status')!='PASS_LOCAL_READY_FOR_AG':raise ValueError('Replay local acceptance incomplete')
    if digest(OUT/'validation.json')!=ready['validation_sha256']:raise ValueError('Validation changed')
    if digest(OUT/'protected-old-files.json')!=ready['protected_old_files_sha256']:
        raise ValueError('Protected artifact inventory changed')
    for name,pin in ready['source_pins'].items():
        if digest(ROOT/name)!=pin:raise ValueError('Source changed after replay seal: '+name)
    for name,pin in read_json(OUT/'protected-old-files.json').items():
        if digest(ROOT/name)!=pin:raise ValueError('Protected historical artifact changed: '+name)
    package=ROOT/ready['package']
    if digest(package/'plan.json')!=ready['plan_sha256']:raise ValueError('Replay plan changed')
    plan=read_json(package/'plan.json');env=os.environ.copy()
    env.update(MODAL_PROFILE=plan['profile'],MODAL_ENVIRONMENT=plan['environment'])
    for name,argv in campaign.plan_steps(package,ROOT):
        print(json.dumps({'step':name,'argv':argv}),flush=True)
        if not args.dry_run:subprocess.run(argv,cwd=ROOT,env=env,check=True)
    if args.dry_run:return
    os.environ.update(MODAL_PROFILE=plan['profile'],MODAL_ENVIRONMENT=plan['environment'])
    native=read_json(package/'execution/result.json')['result']
    result=native['result']
    if result.get('terminal_review'):
        from pipeline_v2.experiments.cm4_modal_runtime.evaluation import collect_terminal_review,evaluate_package
        collect_terminal_review(package,ROOT);evaluate_package(package,ROOT)
    print(json.dumps({'status':result.get('status'),'new_cost':result.get('new_known_cost_floor'),
        'generation':result.get('components',{}).get('query_generation'),'error':result.get('error')},ensure_ascii=True),flush=True)
    if native.get('owner_retained_for_inspection')or result.get('status')!='complete':
        raise RuntimeError('Replay not complete; preserve all receipts and collect saved call, never resend')


if __name__=='__main__':main()
