"""Local cost/label comparison only; never turns model labels into semantic gold."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def main():
    from pipeline_v2.experiments.cm4_citation_p1 import core
    from pipeline_v2.experiments.cm4_citation_probe import core as probe
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise ValueError('Keep reports immutable; choose a new output path')
    plan = core.load_prepared(args.run_dir)
    current = core.summarize(args.run_dir)
    old = probe.summarize(plan['reference_run'], allow_code_drift=True)
    old_by_case = {r['case_id']:r for r in old['results']}
    new_by_case = {r['case_id']:r for r in current['results']}
    annotations = probe.read(ROOT/'pipeline_v2/reviews/cm4_decision_diagnostic_20261126/evaluation/annotations.json')
    pairs = []
    for job in plan['jobs']:
        before = old_by_case[job['case_id']]
        after = new_by_case.get(job['case_id'])
        decision = after.get('action',{}).get('args',{}) if after else {}
        pairs.append({'case_id':job['case_id'], 'old_v2':before['action']['args'],
                      'p1_status':after['status'] if after else 'not_submitted_or_pending',
                      'p1_decision':decision, 'job_id':job['job_id'],
                      'binary_expected_label':annotations[job['case_id']]['binary_expected_label'],
                      'review_state':annotations[job['case_id']]['review_state'],
                      'evidence_manifest':str((args.run_dir/'requests'/job['job_id']/'evidence.json').resolve())})
    transitions = Counter((p['old_v2']['citation_relation'],p['p1_decision'].get('citation_relation'))
                          for p in pairs if p['p1_status']=='success')
    controls = [p for p in pairs if p['binary_expected_label'] is not None]
    report = {'protocol':{k:v for k,v in current.items() if k!='results'},
        'comparator_cost_already_incurred':{k:old[k] for k in (
            'finished_attempts','reported_input_tokens','reported_output_tokens','provider_latency_ms')},
        'transitions':[{'old_v2':a,'p1':b,'count':n} for (a,b),n in transitions.items()],
        'binary_negative_controls':[{'case_id':p['case_id'],'status':p['p1_status'],
            'label':p['p1_decision'].get('citation_relation')} for p in controls],
        'pairs':pairs,'canonical_edges_written':0,
        'limits':'Labels/changes are model outputs. Manual source/ref/attribution audit and positive adjudication '
                 'are still required; fewer positives is not an F1 result. No native bound/readiness certification.'}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x',encoding='utf-8') as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2)
        stream.write('\n')
    print(json.dumps({'out':str(args.out),'completed_attempts':current['finished_attempts'],
                      'all_success':current['all_success'],'semantic_verdict':'not_automated'}))


if __name__=='__main__':
    main()
