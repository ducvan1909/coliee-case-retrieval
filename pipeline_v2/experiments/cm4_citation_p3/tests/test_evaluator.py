"""Offline accounting invariants use synthetic IDs; no legal labels are fabricated."""
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_citation_p3.evaluator import evaluate


ARMS = ['legacy_current_snapshot', 'citation_native_v2']
QUERIES = ['q1.txt', 'q2.txt']
BASE = {'query_ids': QUERIES, 'arms': ARMS, 'candidate_universe': ['q1.txt', 'q2.txt', 'b1.txt', 'b2.txt'],
        'gates': {'p2_acceptance': 'PENDING'}, 'paired_comparison_confirmed': False}
GOLD = {'q1.txt': ['b1.txt'], 'q2.txt': ['b2.txt']}


def row(query, arm, status, prediction, *, cost=None, kind='local_test'):
    return {'query_id': query, 'arm': arm, 'status': status, 'prediction': prediction,
            'cost': cost or {'input_tokens': 10, 'output_tokens': 2, 'latency_ms': 5.0},
            'coverage': {'queries_done': 1}, 'execution_kind': kind}


class EvaluationTests(unittest.TestCase):
    def test_diagnostic_pair_does_not_turn_p2_into_pass_or_allow_superiority(self):
        from copy import deepcopy
        manifest=deepcopy(BASE)
        manifest.update(purpose='diagnostic_whole_pipeline',execution_ready=True,paired_comparison_confirmed=True)
        manifest['gates']={key:'passed' for key in ('cohort_approval','baseline_approval','budget_approval',
            'config_approval','known_p2_limitations_approval','native_v2_adapter')}
        manifest['gates']['p2_acceptance']='NOT_PASSED_CLOSED'
        records=[row(q,arm,'complete',[] if arm==ARMS[0] else GOLD[q],kind='model') for q in QUERIES for arm in ARMS]
        result=evaluate(manifest,records,GOLD)
        self.assertTrue(result['paired']['comparable'])
        self.assertFalse(result['paired']['superiority_claim_allowed'])
        self.assertEqual(result['paired']['p2_acceptance'],'NOT_PASSED_CLOSED')

    def test_full_fixed_gold_denominator_and_incomplete_predictions_are_explicit(self):
        records = [row('q1', ARMS[0], 'complete', ['b1']),
                   row('q2', ARMS[0], 'partial', None,
                       cost={'input_tokens': 7, 'output_tokens': None, 'latency_ms': None}),
                   row('q1', ARMS[1], 'complete', ['b2']),
                   row('q2', ARMS[1], 'planned', None,
                       cost={'input_tokens': None, 'output_tokens': None, 'latency_ms': None}, kind='not_executed')]
        result = evaluate(BASE, records, GOLD)
        a = result['arms'][ARMS[0]]
        self.assertEqual(a['observed_metrics_full_denominator'], {
            'tp': 1, 'fp': 0, 'unrecovered_gold': 1, 'gold_denominator': 2, 'predicted_edges': 1,
            'precision': 1.0, 'recall': 0.5, 'f1': 2/3})
        self.assertIsNone(a['final_micro'])
        bounds = a['recall_bounds_from_incomplete_outputs']
        self.assertEqual((bounds['lower'], bounds['upper']), (0.5, 1.0))
        self.assertTrue(bounds['partial_edges_counted_in_lower_only_when_explicitly_locked'])
        self.assertEqual(a['cost']['known_sums']['input_tokens'], 17)
        self.assertEqual(a['cost']['submitted_unknown_jobs']['output_tokens'], 1)
        self.assertEqual(a['cost']['not_submitted_jobs'], 0)
        b = result['arms'][ARMS[1]]
        self.assertIsNone(b['final_micro'])
        self.assertEqual(b['status_counts']['planned'], 1)
        self.assertEqual(b['cost']['not_submitted_jobs'], 1)
        pending = next(r for r in result['per_query'] if r['arm'] == ARMS[1] and r['query_id'] == 'q2.txt')
        self.assertIsNone(pending['prediction'])
        self.assertFalse(pending['output_available'])
        self.assertFalse(pending['complete'])
        self.assertFalse(result['paired']['comparable'])
        self.assertFalse(result['paired']['superiority_claim_allowed'])

    def test_partial_observed_false_positive_is_counted_but_does_not_finalize_arm(self):
        records = [row(q, arm, 'complete', []) for q in QUERIES for arm in ARMS]
        target = next(i for i, r in enumerate(records) if r['query_id'] == 'q2.txt' and r['arm'] == ARMS[0])
        records[target] = row('q2', ARMS[0], 'partial', ['b1'])
        result = evaluate(BASE, records, GOLD)
        a = result['arms'][ARMS[0]]
        self.assertEqual(a['observed_metrics_full_denominator']['fp'], 1)
        self.assertEqual(a['observed_metrics_full_denominator']['tp'], 0)
        self.assertIsNone(a['final_micro'])
        self.assertEqual(result['arms'][ARMS[1]]['final_micro']['predicted_edges'], 0)
        self.assertEqual(result['arms'][ARMS[1]]['final_micro']['gold_denominator'], 2)
        self.assertFalse(result['paired']['superiority_claim_allowed'])

    def test_unlocked_partial_true_positive_is_not_guaranteed_recall_lower_bound(self):
        records = [row(q, arm, 'planned', None, cost={'input_tokens': None, 'output_tokens': None,
                                                       'latency_ms': None}, kind='not_executed')
                   for q in QUERIES for arm in ARMS]
        records[0] = row('q1', ARMS[0], 'partial', ['b1'])
        result = evaluate(BASE, records, GOLD)
        arm = result['arms'][ARMS[0]]
        self.assertEqual(arm['observed_metrics_full_denominator']['tp'], 1)
        self.assertEqual(arm['recall_bounds_from_incomplete_outputs']['lower'], 0.0)
        self.assertEqual(arm['recall_bounds_from_incomplete_outputs']['upper'], 1.0)
        records[0]['coverage']['accepted_edges_locked'] = True
        locked = evaluate(BASE, records, GOLD)['arms'][ARMS[0]]
        self.assertEqual(locked['recall_bounds_from_incomplete_outputs']['lower'], 0.5)

    def test_submitted_unknown_usage_is_null_cost_and_not_confused_with_unsubmitted(self):
        records = [row('q1', ARMS[0], 'unknown', None,
                       cost={'input_tokens': 12, 'output_tokens': None, 'latency_ms': None}),
                   row('q2', ARMS[0], 'planned', None,
                       cost={'input_tokens': None, 'output_tokens': None, 'latency_ms': None}, kind='not_executed')]
        result = evaluate(BASE, records, GOLD, mode='absolute')
        cost = result['arms'][ARMS[0]]['cost']
        self.assertEqual(cost['known_sums'], {'input_tokens': 12, 'output_tokens': 0, 'latency_ms': 0})
        self.assertEqual(cost['submitted_unknown_jobs'], {'input_tokens': 0, 'output_tokens': 1, 'latency_ms': 1})
        self.assertEqual(cost['not_submitted_jobs'], 1)
        self.assertEqual(result['arms'][ARMS[0]]['status_counts']['unknown'], 1)

    def test_no_superiority_claim_from_local_fully_complete_paired_records(self):
        records = [row(q, arm, 'complete', [], kind='local_test') for q in QUERIES for arm in ARMS]
        manifest = {**BASE, 'paired_comparison_confirmed': True,
                    'gates': {'p2_acceptance': 'passed', 'cohort_approval': 'passed'}}
        result = evaluate(manifest, records, GOLD)
        self.assertTrue(result['paired']['rows_complete'])
        self.assertFalse(result['paired']['comparable'])
        self.assertFalse(result['paired']['superiority_claim_allowed'])
        self.assertTrue(all(v['final_micro'] is not None for v in result['arms'].values()))

    def test_partial_gate_map_cannot_authorize_complete_model_pair(self):
        records = [row(q, arm, 'complete', [], kind='model') for q in QUERIES for arm in ARMS]
        manifest = {**BASE, 'execution_ready': True, 'paired_comparison_confirmed': True,
                    'gates': {'p2_acceptance': 'passed'}}
        result = evaluate(manifest, records, GOLD)
        self.assertTrue(result['paired']['rows_complete'])
        self.assertFalse(result['paired']['comparable'])
        self.assertFalse(result['paired']['superiority_claim_allowed'])

    def test_gold_denominator_must_cover_cohort_and_duplicate_ids_are_rejected(self):
        with self.assertRaises(HarnessError): evaluate(BASE, [], {'q1': ['b1']})
        with self.assertRaises(HarnessError): evaluate(BASE, [], {'q1': ['b1'], 'q1.txt': ['b2'], 'q2': ['b2']})

    def test_duplicate_foreign_arm_and_out_of_universe_predictions_are_rejected(self):
        cases = [
            [row('q1', ARMS[0], 'complete', []), row('q1', ARMS[0], 'complete', [])],
            [row('other', ARMS[0], 'complete', [])],
            [row('q1', 'unknown-arm', 'complete', [])],
            [row('q1', ARMS[0], 'complete', ['not-candidate'])],
            [row('q1', ARMS[0], 'complete', ['q1'])],
        ]
        for records in cases:
            with self.subTest(records=records), self.assertRaises(HarnessError):
                evaluate(BASE, records, GOLD)

    def test_complete_empty_prediction_is_distinct_from_missing_prediction(self):
        records = [row(q, arm, 'complete', []) for q in QUERIES for arm in ARMS]
        result = evaluate(BASE, records, GOLD)
        self.assertEqual(result['arms'][ARMS[0]]['final_micro']['predicted_edges'], 0)
        self.assertIsNotNone(result['arms'][ARMS[0]]['final_micro'])
        records[0] = row('q1', ARMS[0], 'complete', None)
        with self.assertRaises(HarnessError): evaluate(BASE, records, GOLD)


if __name__ == '__main__':
    unittest.main()
