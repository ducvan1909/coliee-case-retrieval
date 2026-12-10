"""Campaign summaries preserve terminal uncertainty and legacy missing values."""
import unittest

from pipeline_v2.agent_harness.ledger import RunState

from pipeline_v2.experiments.cm4_local_runtime.campaign import summarize_case


class CampaignQualityTests(unittest.TestCase):
    def test_complete_workflow_retains_semantic_uncertainty(self):
        final = {
            'semantic_review_status': 'insufficient_evidence',
            'citation_decisions': 4,
            'unresolved_citation_decisions': 2,
            'deferred_pair_count': 1,
            'semantic_unresolved_search_query_count': 2,
            'unfinished_search_query_count': 0,
            'pending_candidate_pair_count': 0,
            'unresolved_source_need_ids': ['need-1'],
        }
        summary = summarize_case({'query_id': 'query.txt'}, {
            'state': {'workflow_complete': True, 'final': final},
        })
        self.assertEqual(summary['status'], 'COMPLETE')
        for key, value in final.items():
            if key != 'unresolved_source_need_ids':
                self.assertEqual(summary[key], value)
        self.assertEqual(summary['unresolved_source_need_count'], 1)

    def test_legacy_missing_quality_counters_remain_unknown(self):
        summary = summarize_case({'query_id': 'query.txt'}, {
            'state': {'workflow_complete': True},
        })
        for key in ('semantic_review_status', 'citation_decisions',
                    'unresolved_citation_decisions', 'deferred_pair_count',
                    'semantic_unresolved_search_query_count',
                    'unfinished_search_query_count', 'pending_candidate_pair_count',
                    'unresolved_source_need_count'):
            self.assertIsNone(summary[key])

    def test_actual_flat_snapshot_accepts_partial_and_retains_quality(self):
        final = {
            'stop_reason': 'partial', 'review_status': 'partial_deferred_searches',
            'fallback': False, 'survey_scope': 'full', 'workflow_complete': False,
            'prediction': ['candidate.txt'], 'unresolved_citation_decisions': 2,
            'semantic_review_status': 'insufficient_evidence',
        }
        state = RunState([{'kind': 'run_stopped', 'final': final}]).snapshot()
        self.assertNotIn('final', state)
        summary = summarize_case({'query_id': 'query.txt'}, {'state': state})
        self.assertEqual(summary['status'], 'ACCEPTED_PARTIAL')
        self.assertEqual(summary['unresolved_citation_decisions'], 2)
        self.assertEqual(summary['semantic_review_status'], 'insufficient_evidence')
        self.assertEqual(summary['prediction'], ['candidate.txt'])

    def test_actual_flat_complete_snapshot_retains_unresolved_decisions(self):
        state = RunState([{'kind': 'run_stopped', 'final': {
            'stop_reason': 'complete', 'workflow_complete': True,
            'semantic_review_status': 'insufficient_evidence',
            'unresolved_citation_decisions': 1,
        }}]).snapshot()
        summary = summarize_case({'query_id': 'query.txt'}, {'state': state})
        self.assertEqual(summary['status'], 'COMPLETE')
        self.assertEqual(summary['unresolved_citation_decisions'], 1)

    def test_nested_legacy_partial_retains_terminal_fields(self):
        summary = summarize_case({'query_id': 'query.txt'}, {'state': {'final': {
            'stop_reason': 'partial', 'review_status': 'partial_deferred_searches',
            'fallback': False, 'survey_scope': 'full', 'prediction': ['candidate.txt'],
        }}})
        self.assertEqual(summary['status'], 'ACCEPTED_PARTIAL')
        self.assertEqual(summary['stop_reason'], 'partial')
        self.assertEqual(summary['prediction'], ['candidate.txt'])

    def test_conflicting_flat_and_nested_terminal_state_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Conflicting terminal'):
            summarize_case({'query_id': 'query.txt'}, {'state': {
                'workflow_complete': True,
                'final': {'workflow_complete': False},
            }})

    def test_explicitly_empty_source_needs_are_zero(self):
        summary = summarize_case({'query_id': 'query.txt'}, {
            'state': {'final': {'unresolved_source_need_ids': []}},
        })
        self.assertEqual(summary['unresolved_source_need_count'], 0)


if __name__ == '__main__':
    unittest.main()
