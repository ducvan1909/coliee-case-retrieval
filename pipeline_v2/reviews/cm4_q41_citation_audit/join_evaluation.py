"""Join official-ID pilot outcomes only after verifying the independent findings lock."""
import argparse
import csv
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--report-dir',type=Path,default=HERE);args=parser.parse_args()
    destination=args.report_dir.resolve()
    if not destination.is_relative_to(HERE.resolve()):raise ValueError('Reports must remain in audit scope')
    destination.mkdir(parents=True,exist_ok=True)
    lock_raw=(HERE/'INDEPENDENT_LOCK.json').read_bytes();lock=json.loads(lock_raw)
    assert all(sha256((HERE/name).read_bytes()).hexdigest()==expected for name,expected in lock['findings_sha256'].items()),'Independent findings changed'
    raw=subprocess.check_output(['git','show','0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/EVALUATION.json'],cwd=ROOT)
    evaluation=json.loads(raw)
    assert evaluation['locked_outputs_sha256']==lock['input_locked_outputs_sha256']
    sessions={s['session_id']:s for s in evaluation['sessions']}
    with (HERE/'ASSESSMENTS.csv').open(encoding='utf-8-sig',newline='') as file:findings=list(csv.DictReader(file))
    rows=[]
    for finding in findings:
        session=sessions[finding['session_id']]
        assert session['query_case_id']==finding['query_case_id'] and session['variant']==finding['variant']
        case=finding['candidate_case_id'];gold=case in session['gold']
        state=finding['decision']
        label=('SELECTED_GOLD' if gold else 'SELECTED_NON_GOLD') if state=='select' else ('PENDING_GOLD' if gold else 'PENDING_OTHER') if state=='PENDING' else ('CONCLUDED_NOT_SELECT_GOLD' if gold else 'NOT_SELECT_NON_GOLD')
        rows.append(dict(pair_id=finding['pair_id'],session_id=finding['session_id'],variant=finding['variant'],
            query_case_id=finding['query_case_id'],need_id=finding['need_id'],search_query_id=finding['search_query_id'],
            candidate_case_id=case,decision=state,model_relation=finding['model_citation_relation'],
            official_query_case_gold=gold,pilot_outcome=label,independent_finding=finding['independent_finding'],
            semantic_target_gold='NOT_PROVIDED_BY_QUERY_CASE_LABEL',whole_query_f1_claim=False))
    with (destination/'POST_LOCK_EVALUATION.csv').open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=dict(joined_at_utc=datetime.now(timezone.utc).isoformat(),independent_lock_sha256=sha256(lock_raw).hexdigest(),
        evaluation_source='0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/EVALUATION.json',
        evaluation_sha256=sha256(raw).hexdigest(),official_labels_sha256=evaluation['labels_sha256'],
        pair_rows=len(rows),unchanged_independent_findings=True,
        observed_partial_pilot_aggregates=evaluation['aggregates'],limitations=evaluation['limitations'],
        need_scoped_semantic_identity_gold='UNKNOWN;R33_NOT_READ',Q42_R33_results_read=False,
        verdict_changed=False,provider_calls=0)
    (destination/'POST_LOCK_EVALUATION_SUMMARY.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(pair_rows=len(rows),findings_unchanged=True,aggregates=evaluation['aggregates'])))


if __name__=='__main__':main()
