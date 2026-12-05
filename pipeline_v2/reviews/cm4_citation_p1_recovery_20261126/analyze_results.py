"""Aggregate immutable parent + continuation, retaining strict and recovered denominators."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))


def main():
    from pipeline_v2.experiments.cm4_citation_p1 import core
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():raise ValueError('Use a fresh report path')
    plan=core.load_prepared(args.run_dir)
    if plan.get('decision_policy')!=core.DEDUP_POLICY or not plan.get('parent_run'):
        raise ValueError('Expected an explicit duplicate-ref continuation')
    new=core.summarize(args.run_dir)
    parent_dir=Path(plan['parent_run'])
    parent_plan=core._load_prepared(parent_dir,allow_code_drift=True)
    parent=core.summarize(parent_dir,allow_code_drift=True)
    recovered={r['job_id']:r for r in core.read(args.run_dir/'parent_recovery.json')['records']}
    previous=core.probe.summarize(plan['reference_run'],allow_code_drift=True)
    comparator={r['case_id']:r['action']['args'] for r in previous['results']}
    annotations=core.read(ROOT/'pipeline_v2/reviews/cm4_decision_diagnostic_20261126/evaluation/annotations.json')
    received={r['job_id']:('parent',r) for r in parent['results']}
    assert not(set(received)&{r['job_id'] for r in new['results']})
    received.update({r['job_id']:('continuation',r) for r in new['results']})
    rows=[]
    for job in parent_plan['jobs']:
        stage,result=received.get(job['job_id'],('unsubmitted_or_pending',None))
        if result is None:
            classification,decision='not_decided',None
        elif job['job_id'] in recovered:
            classification='offline_format_recovered_parent_invalid'
            decision=recovered[job['job_id']]['normalized_action']['args']
        elif result['status']=='success':
            classification=('new_format_normalized' if result.get('normalization',{}).get('removed_count')
                            else 'strict_unique_refs_success')
            decision=result['action']['args']
        else:
            classification,decision=result['status'],None
        rows.append({'case_id':job['case_id'],'job_id':job['job_id'],'stage':stage,
            'original_persisted_status':result['status'] if result else None,
            'review_record_class':classification,'diagnostic_decision':decision,
            'p0_v2_decision':comparator[job['case_id']],
            'binary_expected_label':annotations[job['case_id']]['binary_expected_label']})
    report={'checkpoint':'continuation_not_relabelled_parent',
        'parent_strict_counts':parent['status_counts'],'parent_offline_format_recovered':len(recovered),
        'continuation_counts':new['status_counts'],'continuation_planned':len(plan['jobs']),
        'continuation_complete':new['all_success'],'cohort_size':len(parent_plan['jobs']),
        'calls_already_made':parent['finished_attempts']+new['finished_attempts'],
        'cost':{'known_input_tokens':parent['reported_input_tokens']+new['reported_input_tokens'],
                'known_output_tokens':parent['reported_output_tokens']+new['reported_output_tokens'],
                'known_provider_latency_ms':parent['provider_latency_ms']+new['provider_latency_ms'],
                'unknown_input_token_attempts':parent['unknown_input_token_attempts']+new['unknown_input_token_attempts'],
                'unknown_output_token_attempts':parent['unknown_output_token_attempts']+new['unknown_output_token_attempts']},
        'review_record_classes':dict(Counter(r['review_record_class'] for r in rows)),
        'labels_for_diagnostic_review_only':dict(Counter(r['diagnostic_decision']['citation_relation']
                                           for r in rows if r['diagnostic_decision'])),
        'new_raw_duplicate_refs':new['raw_duplicate_ref_count'],
        'new_normalized_decisions':new['normalized_decision_count'],
        'missing_native_required_B_refs':new['missing_native_required_B_refs'],
        'native_bound_scope_readiness':'not_assessed','canonical_edges_written':0,'rows':rows,
        'limits':'Parent invalid is retained; formatting recovery is not semantic approval. '
                 'Do not report 37 original-protocol successes. Gold annotations are analysis-only.'}
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x',encoding='utf-8') as stream:
        json.dump(report,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print(json.dumps({'out':str(args.out),'calls_already_made':report['calls_already_made'],
                      'review_record_classes':report['review_record_classes']}))


if __name__=='__main__':main()
