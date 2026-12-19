"""Project observed fields only; never invent the omitted historical trace."""
import json
from pathlib import Path
import subprocess
import sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q31_review.contracts import VERSION, TRACE_FIELDS
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import readcsv


def main():
    cases = []
    for row in readcsv(HERE / 'TURNS_72.csv'):
        step = {field: {'observed': False} for field in TRACE_FIELDS}
        step['need'] = {'observed': True, 'value': {'need_id': row['need_id']}}
        step['state'] = {'observed': True, 'value': {'observed_changed_fields': row['changed_context_keys'].split('|')}}
        step['receipt'] = {'observed': True, 'value': {'kept_status': row['receipt_status'], 'kept_action_status': row['action_status']}}
        step['next_action'] = {'observed': row['following_action'] != 'UNKNOWN', 'value': {'kept_action': row['following_action']}}
        # Model body hash and changed-field lists are not a complete semantic snapshot.
        # Leave all remaining layers explicitly unobserved, especially omitted input.
        cases.append(dict(version=VERSION, episode_id=':'.join((row['run_id'], row['search_query_id'], row['candidate_case'])),
            query_case_id=row['query_case'], candidate_case_id=row['candidate_case'], need_id=row['need_id'],
            operation_request_id=row['request_id'], classification='LOG_OBSERVED', kept_trace=[step], omitted_trace=[]))
    source, output = HERE / 'HISTORICAL_TRACE_INPUT.json', HERE / 'HISTORICAL_TRACE_RESULTS.json'
    source.write_text(json.dumps(cases, indent=2) + '\n', encoding='utf-8')
    subprocess.check_call([sys.executable, '-B', '-m', 'pipeline_v2.experiments.cm4_q31_review', 'efficiency',
                           '--input', str(source), '--output', str(output)], cwd=ROOT)
    results = json.loads(output.read_bytes())
    assert len(results) == 72 and all(row['outcome'] == 'UNKNOWN' and not row['runtime_removal_authorized'] for row in results)


if __name__ == '__main__': main()
