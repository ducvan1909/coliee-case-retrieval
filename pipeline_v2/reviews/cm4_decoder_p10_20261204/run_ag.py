"""AG-only entry point for the sealed decoder repair and one-way fresh profile."""
import argparse,json,os,subprocess
from pathlib import Path
from pipeline_v2.experiments.cm4_modal_runtime import campaign
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args();ready=read_json(OUT/'READY.json')
    if ready.get('status')!='PASS_LOCAL_READY_FOR_AG':raise ValueError('Local acceptance not complete')
    for name,pin in ready['source_pins'].items():
        if digest(ROOT/name)!=pin:raise ValueError('Code changed after seal: '+name)
    if digest(OUT/'validation.json')!=ready['validation_sha256']:raise ValueError('Acceptance evidence changed')
    if digest(OUT/'protected-old-files.json')!=ready['protected_old_files_sha256']:
        raise ValueError('Protected receipt inventory changed')
    for name,pin in read_json(OUT/'protected-old-files.json').items():
        if digest(ROOT/name)!=pin:raise ValueError('Protected historical artifact changed: '+name)
    package=ROOT/ready['package']
    if digest(package/'plan.json')!=ready['plan_sha256']:raise ValueError('Plan changed')
    plan=read_json(package/'plan.json');env=os.environ.copy()
    env.update(MODAL_PROFILE=plan['profile'],MODAL_ENVIRONMENT=plan['environment'])
    for name,argv in campaign.plan_steps(package,ROOT):
        print(json.dumps({'step':name,'argv':argv}),flush=True)
        if not args.dry_run:subprocess.run(argv,cwd=ROOT,env=env,check=True)
    if args.dry_run:return
    os.environ.update(MODAL_PROFILE=plan['profile'],MODAL_ENVIRONMENT=plan['environment'])
    from pipeline_v2.experiments.cm4_modal_runtime.evaluation import collect_terminal_review,evaluate_package
    collect_terminal_review(package,ROOT);evaluate_package(package,ROOT)
    result=read_json(package/'execution/result.json')['result']
    if result.get('owner_retained_for_inspection') or result['result'].get('status')!='complete':
        raise RuntimeError('Run did not complete; preserve receipts and collect saved call, never resend')


if __name__=='__main__':main()
