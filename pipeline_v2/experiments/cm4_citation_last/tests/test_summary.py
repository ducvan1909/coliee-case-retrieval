"""Host summaries preserve accepted uncertainty without a second model judgment."""
from copy import deepcopy
import unittest

from pipeline_v2.experiments.cm4_citation_last.adapter import canonical_query_summary
from pipeline_v2.experiments.context_manager_v2.citation_contract import VERSION


class SummaryTests(unittest.TestCase):
    def test_summary_keeps_unresolved_pending_and_original_reason_separate(self):
        records = {case: {'status': 'final', 'contract_version': VERSION,
                         'citation_relation': relation, 'reason': 'Accepted model reason.'}
                   for case, relation in [('B1', 'cites_B'), ('B2', 'cites_other'), ('B3', 'unresolved')]}
        context = {'candidate_conclusions': {'q': records},
                   'query_conclusions': {'q': {'reason': 'Model incorrectly claims every source differs.'}}}
        query = {'query_id': 'q', 'candidate_ids': ['B1', 'B2', 'B3', 'B4']}
        original = deepcopy(context)
        result = canonical_query_summary(context, query)
        self.assertEqual(result['relation_counts'], {'cites_B': 1, 'cites_other': 1, 'unresolved': 1})
        self.assertEqual(result['selected'], ['B1'])
        self.assertEqual(result['unresolved'], ['B3'])
        self.assertEqual(result['pending'], ['B4'])
        self.assertTrue(result['partial'])
        self.assertEqual(result['model_query_reason'], context['query_conclusions']['q']['reason'])
        self.assertEqual(context, original)

    def test_nonfinal_and_foreign_contract_are_not_accepted(self):
        context = {'candidate_conclusions': {'q': {
            'B1': {'status': 'pending', 'contract_version': VERSION, 'citation_relation': 'cites_other'},
            'B2': {'status': 'final', 'contract_version': 'other', 'citation_relation': 'cites_B'}}}}
        result = canonical_query_summary(context, {'query_id': 'q', 'candidate_ids': ['B1', 'B2']})
        self.assertEqual(result['pending'], ['B1', 'B2'])
        self.assertEqual(result['accepted_conclusions'], {})


if __name__ == '__main__': unittest.main()
