"""Local BM25 behavior for approved source-bound needs; no provider access."""
import unittest

from pipeline_v2.experiments.context_manager_v2.survey_need_priority import NeedIndex


class SurveyNeedPriorityTests(unittest.TestCase):
    def setUp(self):
        self.raw = b'notice fairness rule applies.\n\nchild welfare immigration hardship.'
        self.units = [
            {'unit_handle': 'p1', 'span_bytes': [0, 29]},
            {'unit_handle': 'p2', 'span_bytes': [31, len(self.raw)]},
        ]
        self.index = NeedIndex(self.raw, self.units)
        self.context = {'source_gate': {
            'n1': {'status': 'approved', 'decision': 'search_needed', 'source_hash': 'sha',
                   'decision_revision': 1, 'proposition': {'text': 'notice fairness rule'}},
            'n2': {'status': 'unresolved', 'decision': 'unresolved', 'source_hash': 'sha',
                   'proposition': {'text': 'immigration hardship'}},
            'n3': {'status': 'approved', 'decision': 'search_needed', 'source_hash': 'other',
                   'proposition': {'text': 'immigration hardship'}},
        }}

    def test_only_approved_correct_source_needs_contribute_and_revision_changes_binding(self):
        scores, binding = self.index.relevance(self.context, 'sha')
        self.assertGreater(scores['p1'], scores['p2'])
        self.assertTrue(binding)
        self.assertEqual(len(self.index.queries(self.context, 'sha')), 1)
        self.context['source_gate']['n1']['decision_revision'] = 2
        _scores, revised = self.index.relevance(self.context, 'sha')
        self.assertNotEqual(binding, revised)

    def test_duplicate_queries_do_not_stack_and_no_query_is_zero(self):
        row = self.context['source_gate']['n1']
        self.context['source_gate']['n2'] = {**row, 'decision_revision': 1}
        one, _ = self.index.relevance({'source_gate': {'n1': row}}, 'sha')
        duplicate, _ = self.index.relevance(self.context, 'sha')
        self.assertEqual(one, duplicate)
        zero, _ = self.index.relevance({}, 'sha')
        self.assertEqual(zero, {'p1': 0.0, 'p2': 0.0})


if __name__ == '__main__':
    unittest.main()
