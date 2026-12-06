"""AG-only frozen native decision-policy comparison; dry-run makes zero RPC."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from pipeline_v2.experiments.cm4_source_need_decision import experiment

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def verify():
    ready=read_json(OUT/'READY.json')
    if ready.get('status')!='LOCAL_READY_FOR_AG_SOURCE_NEED_POLICY':raise RuntimeError('Package not ready')
    for name,pin in ready['artifact_pins'].items():
        if digest(ROOT/name)!=pin:raise RuntimeError('Frozen package changed: '+name)
    return experiment.validate_plan(read_json(OUT/'PLAN.json'),ROOT)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    parser.add_argument('--collect-only',action='store_true')
    parser.add_argument('--evaluate-only',action='store_true')
    args=parser.parse_args(argv)
    if sum((args.dry_run,args.collect_only,args.evaluate_only))>1:parser.error('Choose one mode')
    plan=verify();journal=ROOT/'cache/cm4-source-need-decision'/plan['run_id']
    if args.dry_run:
        print(json.dumps({'status':'LOCAL_VALID_NO_RPC','run_id':plan['run_id'],
            'model':plan['execution']['configuration']['models']['controller']['model'],
            'budget':read_json(OUT/'COST_BUDGET.json'),'stage2':plan['stage2'],'provider_calls':0}))
        return
    if args.evaluate_only:
        result=experiment.report(plan,journal,root=ROOT,evaluate=True)
    else:
        from pipeline_v2.experiments.cm4_source_need_decision.__main__ import auth
        auth(plan,ROOT)
        result=experiment.run(plan,journal,root=ROOT,collect_only=args.collect_only)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    # A not-admitted collect/preflight must not create foreign execution contents.
    destination=journal if(journal/'admission.json').exists()else ROOT/'cache/cm4-source-need-decision-preflight'/plan['run_id']
    target=destination/('AG-report-'+stamp+'.json')
    write_once(target,result)
    print(json.dumps({'status':result['status'],'report':str(target),'semantic_quality':result['semantic_quality'],
        'stage2':plan['stage2']}),flush=True)


if __name__=='__main__':main()
