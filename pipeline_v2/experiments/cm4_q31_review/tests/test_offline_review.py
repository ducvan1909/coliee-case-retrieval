"""Independent adversarial tests for the Q3.1 offline advisory prototype."""
import copy
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from pipeline_v2.experiments.cm4_q31_review.contracts import VERSION, TRACE_FIELDS
from pipeline_v2.experiments.cm4_q31_review.efficiency import compare_traces
from pipeline_v2.experiments.cm4_q31_review.quality import analyze_quality
from pipeline_v2.experiments.cm4_q31_review.__main__ import main


def episode(signal, status='missing', *, role='candidate_case', target=(100, 140),
            covered=(), permission='grant-candidate', subject='reported citation'):
    """Synthetic input; fixture labels stay outside the object passed to code."""
    query, candidate = 'Q-SYN-01', 'C-SYN-01'
    digest = 'a' * 64
    return {
        'version': VERSION, 'episode_id': f'episode-{signal}-{status}',
        'query_case_id': query, 'candidate_case_id': candidate, 'need_id': 'need-citation-01',
        'evidence': [{'ref': f'ref-{signal}', 'role': role, 'subject': subject,
            'status': status, 'signal': signal, 'case_id': candidate if role == 'candidate_case' else query,
            'source_hash': digest, 'span_bytes': [0, 500], 'target_span': list(target) if target else None,
            'covered_spans': [list(span) for span in covered], 'permission_id': permission}],
        'permissions': [
            {'id': 'grant-candidate', 'role': 'candidate_case', 'case_id': candidate,
             'actions': ['read_source'], 'span_bytes': [0, 500], 'source_hash': digest,
             'episode_id': f'episode-{signal}-{status}', 'need_id': 'need-citation-01', 'provenance': 'SIMULATED'},
            {'id': 'grant-query', 'role': 'query_case', 'case_id': query,
             'actions': ['read_source'], 'span_bytes': [0, 500], 'source_hash': digest,
             'episode_id': f'episode-{signal}-{status}', 'need_id': 'need-citation-01', 'provenance': 'SIMULATED'}],
    }


def fixture():
    """Return data and separate fixture-only annotations (never passed to analyzer)."""
    rows = [
        (episode('decision_reporter_year'), 'decision year differs from reporter year'),
        (episode('quoted_signing_judge'), 'quoted judge is not signer'),
        (episode('citation_conflict', 'conflicting'), 'explicit citation conflict'),
        (episode('suppressed_name', 'suppressed'), 'masked name is not recoverable'),
        (episode('nested_quote'), 'nested quotation attribution'),
        (episode('adopted_quote'), 'court adopts quoted content'),
        (episode('pinpoint_outside_excerpt'), 'pinpoint outside excerpt'),
        (episode('unresolved_paragraph', target=None), 'unresolved paragraph number'),
        (episode('near_duplicate_id'), 'near duplicates keep official IDs distinct'),
        (episode('citation_conflict', 'verified'), 'verified negative control'),
    ]
    return [row[0] for row in rows], [row[1] for row in rows]


class QualityAdvisoryTests(unittest.TestCase):
    def test_fixture_cases_produce_advisories_not_verdicts(self):
        cases, annotations = fixture()
        self.assertEqual(len(cases), len(annotations))
        expected = (
            ('TARGETED_READ_SUGGESTED', 1), ('TARGETED_READ_SUGGESTED', 1),
            ('TARGETED_READ_SUGGESTED', 1), ('TARGETED_READ_SUGGESTED', 1),
            ('TARGETED_READ_SUGGESTED', 1), ('TARGETED_READ_SUGGESTED', 1),
            ('TARGETED_READ_SUGGESTED', 1), ('UNRESOLVED_TARGET', 0),
            ('TARGETED_READ_SUGGESTED', 1), ('NO_READ_REQUIRED', 0),
        )
        for case, (expected_action, expected_reads) in zip(cases, expected):
            with self.subTest(signal=case['evidence'][0]['signal'], status=case['evidence'][0]['status']):
                result = analyze_quality(case)
                self.assertEqual(result['analysis'], 'quality_advisory')
                self.assertEqual(result['verdict'], 'NOT_PRODUCED')
                self.assertFalse(result['runtime_authority'])
                self.assertEqual(result['warnings'][0]['action'], expected_action)
                self.assertEqual(len(result['suggested_reads']), expected_reads)

    def test_all_nine_signals_have_verified_and_unverified_read_controls(self):
        signals = ('decision_reporter_year', 'quoted_signing_judge', 'citation_conflict',
            'suppressed_name', 'nested_quote', 'adopted_quote', 'pinpoint_outside_excerpt',
            'unresolved_paragraph', 'near_duplicate_id')
        for signal in signals:
            with self.subTest(signal=signal, status='verified'):
                verified = analyze_quality(episode(signal, 'verified'))
                self.assertEqual(verified['warnings'][0]['action'], 'NO_READ_REQUIRED')
                self.assertEqual(verified['suggested_reads'], [])
                self.assertEqual(verified['verdict'], 'NOT_PRODUCED')
            with self.subTest(signal=signal, status='missing'):
                target = None if signal == 'unresolved_paragraph' else (100, 140)
                missing = analyze_quality(episode(signal, 'missing', target=target))
                expected_action = 'UNRESOLVED_TARGET' if target is None else 'TARGETED_READ_SUGGESTED'
                self.assertEqual(missing['warnings'][0]['action'], expected_action)
                self.assertEqual(len(missing['suggested_reads']), 0 if target is None else 1)
                self.assertEqual(missing['verdict'], 'NOT_PRODUCED')

    def test_year_or_judge_never_automatically_suppresses_targeted_read(self):
        for signal in ('decision_reporter_year', 'quoted_signing_judge'):
            with self.subTest(signal=signal):
                result = analyze_quality(episode(signal))
                self.assertEqual(result['suggested_reads'][0]['action'], 'read_source')

    def test_adopted_quote_and_duplicate_id_are_context_checks_not_verdicts(self):
        expected = {
            'adopted_quote': 'CHECK_PRESENT_COURT_ADOPTION_WITHOUT_REJECTING_QUOTATION',
            'near_duplicate_id': 'KEEP_OFFICIAL_CASE_IDS_DISTINCT',
        }
        for signal, reason in expected.items():
            with self.subTest(signal=signal):
                result = analyze_quality(episode(signal))
                self.assertEqual(result['suggested_reads'][0]['reason'], reason)
                self.assertEqual(result['verdict'], 'NOT_PRODUCED')

    def test_unresolved_target_and_missing_permission_are_explicit(self):
        unresolved = analyze_quality(episode('unresolved_paragraph', target=None))
        self.assertEqual(unresolved['warnings'][0]['action'], 'UNRESOLVED_TARGET')
        no_grant = analyze_quality(episode('pinpoint_outside_excerpt', permission='hit-ref-is-not-a-grant'))
        self.assertEqual(no_grant['warnings'][0]['action'], 'MISSING_PERMISSION')
        self.assertEqual(no_grant['suggested_reads'], [])

    def test_permission_must_match_role_subject_case_action_and_span(self):
        mutations = (
            lambda v: v['permissions'][0].update(role='query_case'),
            lambda v: v['permissions'][0].update(case_id='OTHER'),
            lambda v: v['permissions'][0].update(span_bytes=[110, 120]),
        )
        for mutate in mutations:
            value = episode('citation_conflict')
            mutate(value)
            with self.subTest(grant=value['permissions'][0]):
                result = analyze_quality(value)
                self.assertEqual(result['warnings'][0]['action'], 'MISSING_PERMISSION')
                self.assertEqual(result['suggested_reads'], [])
        unsupported = episode('citation_conflict')
        unsupported['permissions'][0]['actions'] = ['open_candidate_passages']
        with self.assertRaises(ValueError):
            analyze_quality(unsupported)

    def test_ref_provenance_hash_and_utf8_span_are_bound_to_grant(self):
        value = episode('citation_conflict')
        value['evidence'][0]['source_hash'] = 'b' * 64
        result = analyze_quality(value)
        self.assertEqual(result['warnings'][0]['action'], 'MISSING_PERMISSION')
        value = episode('citation_conflict')
        value['evidence'][0]['case_id'] = 'OTHER'
        with self.assertRaises(ValueError):
            analyze_quality(value)
        value = episode('citation_conflict')
        value['permissions'][0]['episode_id'] = 'other-episode'
        self.assertEqual(analyze_quality(value)['warnings'][0]['action'], 'MISSING_PERMISSION')

    def test_repeated_suggestion_is_deduplicated(self):
        value = episode('citation_conflict')
        value['evidence'].append(dict(value['evidence'][0], ref='second-ref'))
        result = analyze_quality(value)
        self.assertEqual(len(result['suggested_reads']), 1)
        self.assertEqual(result['redundant_read_proposals'], 1)
        self.assertNotIn('new_bytes', result)

    def test_only_uncovered_byte_spans_are_suggested(self):
        value = episode('pinpoint_outside_excerpt', target=(100, 160), covered=((100, 120), (140, 150)))
        result = analyze_quality(value)
        self.assertEqual([r['expected_new_span'] for r in result['suggested_reads']], [[120, 140], [150, 160]])

    def test_gold_old_outcome_and_hit_ref_permission_leaks_are_rejected(self):
        for field in ('gold_id', 'gold_label', 'old_outcome', 'historical_verdict', 'hit_ref'):
            value = episode('nested_quote')
            value[field] = 'leak'
            with self.subTest(field=field), self.assertRaises(ValueError):
                analyze_quality(value)
        value = episode('nested_quote')
        value['evidence'][0]['gold_id'] = 'leak'
        with self.assertRaises(ValueError):
            analyze_quality(value)

    def test_unsupported_signals_actions_and_spans_fail_closed(self):
        for mutate in (
            lambda v: v['evidence'][0].update(signal='judge_year_means_no_citation'),
            lambda v: v['evidence'][0].update(target_span=[10, 10]),
            lambda v: v['permissions'][0].update(actions=['read_source', 'conclude']),
        ):
            value = episode('nested_quote')
            mutate(value)
            with self.assertRaises(ValueError):
                analyze_quality(value)


def trace(value='same', *, steps=1):
    return [{field: {'observed': True, 'value': copy.deepcopy(value)} for field in TRACE_FIELDS}
            for _ in range(steps)]


def trace_case(kept=None, omitted=None, *, classification='SIMULATED', need='need-citation-01',
               candidate='C-SYN-01', request='request-synthetic-01'):
    return {'version': VERSION, 'episode_id': 'episode-trace-01', 'query_case_id': 'Q-SYN-01',
        'candidate_case_id': candidate, 'need_id': need, 'operation_request_id': request,
        'kept_trace': trace() if kept is None else kept,
        'omitted_trace': trace() if omitted is None else omitted, 'classification': classification}


class CounterfactualTraceTests(unittest.TestCase):
    def test_equivalent_simulation_never_claims_runtime_savings_or_reuse(self):
        result = compare_traces(trace_case())
        self.assertEqual(result['outcome'], 'SIMULATED_TRACE_EQUIVALENT')
        self.assertFalse(result['runtime_removal_authorized'])
        self.assertFalse(result['verdict_reuse_authorized'])
        self.assertIsNone(result['savings_usd'])
        self.assertEqual(set(result['reuse_conditions']), set(TRACE_FIELDS))

    def test_first_difference_is_reported_for_each_semantic_dependency(self):
        for field in TRACE_FIELDS:
            kept, omitted = trace(), trace()
            omitted[0][field] = {'observed': True, 'value': 'different'}
            with self.subTest(field=field):
                result = compare_traces(trace_case(kept, omitted))
                self.assertEqual(result['outcome'], 'DIFFERENT')
                self.assertEqual(result['first_difference'], {'checkpoint': 0, 'field': field})

    def test_equal_zero_byte_delta_does_not_hide_receipt_state_change(self):
        kept, omitted = trace(), trace()
        for side in (kept, omitted):
            side[0]['source'] = {'observed': True, 'value': {'bytes_added': 0, 'source_hash': 'same'}}
        kept[0]['receipt'] = {'observed': True, 'value': {'status': 'acknowledged'}}
        omitted[0]['receipt'] = {'observed': True, 'value': {'status': 'pending'}}
        result = compare_traces(trace_case(kept, omitted))
        self.assertEqual(result['first_difference'], {'checkpoint': 0, 'field': 'receipt'})

    def test_missing_traces_or_unobserved_semantic_state_yield_unknown(self):
        for side in ('kept_trace', 'omitted_trace'):
            value = trace_case()
            value[side] = []
            with self.subTest(side=side):
                self.assertEqual(compare_traces(value)['outcome'], 'UNKNOWN')
        for field in ('need', 'read_permissions', 'state', 'release', 'receipt', 'aggregation', 'next_action'):
            kept, omitted = trace(), trace()
            kept[0][field] = {'observed': False}
            with self.subTest(field=field):
                result = compare_traces(trace_case(kept, omitted))
                self.assertEqual(result['outcome'], 'UNKNOWN')
                self.assertTrue(result['missing_proof'])

    def test_empty_observed_values_are_valid_but_unknown_values_are_not(self):
        kept, omitted = trace(), trace()
        kept[0]['attribution'] = {'observed': True, 'value': {}}
        omitted[0]['attribution'] = {'observed': True, 'value': {}}
        self.assertEqual(compare_traces(trace_case(kept, omitted))['outcome'], 'SIMULATED_TRACE_EQUIVALENT')
        omitted[0]['attribution'] = {'observed': True, 'value': 'UNKNOWN'}
        self.assertEqual(compare_traces(trace_case(kept, omitted))['outcome'], 'UNKNOWN')

    def test_json_boolean_integer_and_integer_float_values_are_not_equivalent(self):
        for left, right in ((True, 1), (1, 1.0)):
            kept, omitted = trace(), trace()
            kept[0]['model_input'] = {'observed': True, 'value': {'nested': left}}
            omitted[0]['model_input'] = {'observed': True, 'value': {'nested': right}}
            with self.subTest(left=left, left_type=type(left).__name__,
                              right=right, right_type=type(right).__name__):
                result = compare_traces(trace_case(kept, omitted))
                self.assertEqual(result['outcome'], 'DIFFERENT')
                self.assertEqual(result['first_difference'], {'checkpoint': 0, 'field': 'model_input'})

    def test_nonfinite_values_are_rejected_as_invalid_json_projection(self):
        for value in (float('nan'), float('inf'), float('-inf')):
            kept, omitted = trace(), trace()
            kept[0]['source'] = {'observed': True, 'value': {'nonfinite': value}}
            with self.subTest(value=value), self.assertRaises(ValueError):
                compare_traces(trace_case(kept, omitted))

    def test_different_need_candidate_and_request_bindings_do_not_authorize_reuse(self):
        for kwargs in ({'need': 'need-other'}, {'candidate': 'C-OTHER'}, {'request': 'request-other'}):
            with self.subTest(binding=kwargs):
                result = compare_traces(trace_case(**kwargs))
                self.assertEqual(result['outcome'], 'SIMULATED_TRACE_EQUIVALENT')
                self.assertFalse(result['verdict_reuse_authorized'])

    def test_missing_request_or_historical_label_is_rejected(self):
        with self.assertRaises(ValueError):
            compare_traces(trace_case(request=''))
        value = trace_case()
        value['historical_tp'] = True
        with self.assertRaises(ValueError):
            compare_traces(value)


class OfflineCliTests(unittest.TestCase):
    def run_cli(self, mode, source, output):
        with contextlib.redirect_stdout(io.StringIO()):
            return main([mode, '--input', str(source), '--output', str(output)])

    def test_bom_json_input_produces_separate_bound_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory) / 'input.json', Path(directory) / 'output.json'
            source.write_bytes(b'\xef\xbb\xbf' + json.dumps([episode('citation_conflict')]).encode('utf-8'))
            self.assertEqual(self.run_cli('quality', source, output), 0)
            rows = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['query_case_id'], 'Q-SYN-01')
            self.assertNotIn('gold_label', rows[0])

    def test_invalid_input_does_not_write_output(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory) / 'bad.json', Path(directory) / 'out.json'
            invalid = episode('citation_conflict')
            invalid['gold_label'] = 'leak'
            source.write_text(json.dumps([invalid]), encoding='utf-8')
            with self.assertRaises(ValueError):
                self.run_cli('quality', source, output)
            self.assertFalse(output.exists())

    def test_cli_refuses_same_input_and_output_path_without_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'same.json'
            original = json.dumps([episode('citation_conflict')]).encode('utf-8')
            source.write_bytes(original)
            with self.assertRaises(ValueError):
                self.run_cli('quality', source, source)
            self.assertEqual(source.read_bytes(), original)

    def test_efficiency_cli_stays_separate_and_reports_unknown_case(self):
        with tempfile.TemporaryDirectory() as directory:
            source, output = Path(directory) / 'traces.json', Path(directory) / 'result.json'
            value = trace_case()
            value['omitted_trace'] = []
            source.write_text(json.dumps([value]), encoding='utf-8')
            self.assertEqual(self.run_cli('efficiency', source, output), 0)
            rows = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(rows[0]['outcome'], 'UNKNOWN')
            self.assertEqual(rows[0]['analysis'], 'efficiency_counterfactual')


if __name__ == '__main__':
    unittest.main()
