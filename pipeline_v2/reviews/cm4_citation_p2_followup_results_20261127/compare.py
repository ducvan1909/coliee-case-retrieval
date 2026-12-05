"""Read-only comparison of P2 decision payloads, metadata and query closure."""
from collections import Counter
import json
from pathlib import Path

from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_citation_p3 import core as p3
from .audit import ROOT, OUT, RUN, read, write, files_at


def main():
    before = files_at(RUN)
    result = read(RUN / 'result.json')
    old = read(ROOT / 'cache/cm4-citation-p2-native-small-20261126/result.json')
    packets = read(OUT / 'source_packets.json')
    previous = read(ROOT / 'pipeline_v2/reviews/cm4_citation_p2_results_20261127/source_packets.json')
    events = Ledger(RUN / 'session').read()
    admissions = {e['request_id']: e for e in events if e['kind'] == 'request_admitted'}
    receipts = {e['request_id']: e for e in events if e['kind'] == 'request_result'}
    by_query = {}
    for a in admissions.values():
        by_query.setdefault(a['cm_search_query_id'], []).append(a)
    cases = {}
    for case_id, packet in packets.items():
        edge = packet['edge']
        request = admissions[edge['request_id']]
        payload = json.loads(request['payload'])
        reviews = [a for a in by_query[edge['query_id']] if a['cm_prompt_spec']['profile_id'] == 'candidate_review']
        review = reviews[0]
        review_payload = json.loads(review['payload'])
        summary_request = next(a for a in by_query[edge['query_id']]
                               if receipts[a['request_id']]['action']['action'] == 'conclude_search_query')
        summary_payload = json.loads(summary_request['payload'])
        card = summary_payload['m6']['cm_page']['candidates'][0]
        closing = receipts[summary_request['request_id']]['action']['args']['reason']
        host = next(row for row in result['scope']['queries'] if row['query_id'] == edge['query_id'])['conclusion']
        def excerpts(rows):
            return sorted((r['case_id'], r['source_hash'], *r['span_bytes'], r['text_sha256']) for r in rows)
        same = excerpts(packet['excerpts']) == excerpts(previous[case_id]['excerpts'])
        assert same
        assert card['accepted_conclusion']['citation_relation'] == edge['relation']
        assert card['accepted_conclusion']['reason'] == edge['reason']
        cases[case_id] = {
            'previous_relation': previous[case_id]['edge']['relation'], 'current_relation': edge['relation'],
            'same_decision_raw_excerpt_set': same, 'same_total_model_payload': False,
            'decision_request_id': edge['request_id'], 'review_request_id': review['request_id'],
            'candidate_source_structure_received_in_review': review_payload['m6']['candidate_source_structure'],
            'query_source_regions_received_in_review': review_payload['m6']['query_source_regions'],
            'reading_options_received_in_review': review_payload['m6']['reading_options'],
            'accepted_conclusion_received_in_closure': card['accepted_conclusion'],
            'closure_request_id': summary_request['request_id'], 'closure_reason': closing,
            'host_conclusion': host, 'decision_reason': edge['reason'],
            'binary_expected': None, 'semantic_label_adjudicated': False}
    read_names = {'read_case_passages', 'read_query_citation_context', 'read_passage_attribution',
                  'read_candidate_identity', 'continue_raw_evidence', 'revisit_case_passage', 'return_to_candidates'}
    actions = Counter(e['action']['action'] for e in receipts.values())
    read_schema = []
    for a in admissions.values():
        manifest = read(RUN / 'session' / a['cm_manifest_path'])
        read_schema.extend(a['request_id'] for b in manifest['schema']['anyOf']
                           if b['properties']['action']['const'] == 'read_case_passages'
                           and 'anyOf' in b['properties']['args'])
    trace = [json.loads(line) for line in (RUN / 'trace.jsonl').read_text(encoding='utf-8').splitlines()]
    guards = [row for row in trace if row.get('event') == 'progress_guard']
    p3_dir = ROOT / 'cache/cm4-citation-p3-infrastructure-draft-v2-20261127'
    draft = p3.inspect(p3_dir)
    assert len(draft['records']) == 20 and all(row['status'] == 'planned' for row in draft['records'])
    assert not draft['real_execution_ready'] and not (p3_dir / 'jobs').exists()
    assert before == files_at(RUN)
    write('comparison.json', {
        'cases': cases, 'action_counts': dict(actions), 'extra_read_calls': sum(actions[n] for n in read_names),
        'nested_read_schema_request_ids': read_schema, 'remote_read_action_outputs': actions['read_case_passages'],
        'usage': result['usage'], 'usage_change_from_previous': {
            key: result['usage'][key] - old['usage'][key] for key in ('reported_input_tokens',
            'reported_output_tokens', 'reported_provider_latency_ms', 'observed_transport_elapsed_ms')},
        'progress_guard_rows': guards,
        'all_decision_excerpt_sets_equal': True, 'total_payloads_equal': False,
        'old_no_excerpts_closure_problem_present': any('No excerpts provided' in c['closure_reason'] for c in cases.values()),
        'summary_fidelity_accepted': False, 'semantic_acceptance': 'not_established',
        'p3_records': draft['records'], 'p3_real_execution_ready': False, 'p3_gates': draft['manifest']['gates'],
        'namespace_bytes_unchanged': True, 'new_provider_calls': 0})
    print(json.dumps({'status': 'PASS_ARTIFACT_COMPARISON', 'same_excerpt_sets': len(cases),
                      'new_read_schemas': len(read_schema), 'read_outputs': actions['read_case_passages'],
                      'extra_read_calls': sum(actions[n] for n in read_names),
                      'guard_rows': len(guards), 'p3_planned_jobs': len(draft['records']), 'new_provider_calls': 0}))


if __name__ == '__main__': main()
