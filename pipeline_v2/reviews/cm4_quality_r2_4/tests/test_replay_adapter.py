"""Adapter boundary tests for contaminated comparator records."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.reviews.cm4_quality_r2_4 import replay_adapter


class ReplayAdapterLabelIsolationTests(unittest.TestCase):
    def test_contaminated_comparator_becomes_minimal_unknown_without_losing_denominator(self):
        poison = 'R24-GOLD-POISON-fixture'
        with TemporaryDirectory() as temp:
            root = Path(temp) / 'artifacts'
            output = Path(temp) / 'output'
            inventory_path = (root / 'pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216'
                              / 'RESULTS/raw_verified_dataset.json')
            inventory_path.parent.mkdir(parents=True)
            inventory_path.write_text(json.dumps([{
                'run_id': 'PROD_SELECTED10_EVFIX',
                'query_case': 'query-case-fixture.txt',
                'search_queries': [{'search_query_id': 'sq-fixture', 'event_result_seq': 17}],
            }]), encoding='utf-8')

            original_record = {
                'cohort': 'Production_complete',
                'run_id': 'PROD_SELECTED10_EVFIX',
                'query_case': 'query-case-fixture.txt',
                'search_query_id': 'sq-fixture',
                'event_seq': 17,
                'status': 'EVALUATED',
                'b0': {'hits': []},
                'gold': {'nested': [poison]},
                'budget_modes': {'future': poison},
            }

            def fake_r23_run(_root, comparator_output):
                comparator_output.mkdir(parents=True)
                (comparator_output / 'R23_SELECTIONS.json').write_text(
                    json.dumps({'records': [original_record]}), encoding='utf-8')
                return {'statuses': {'EVALUATED': 1, 'UNKNOWN': 0, 'MISMATCH': 0}}

            with patch.object(replay_adapter.r23, 'run', side_effect=fake_r23_run):
                lock = replay_adapter.run(root, output)

            payload = json.loads((output / 'R24_SELECTIONS.json').read_text(encoding='utf-8'))
            self.assertEqual(len(payload['records']), 1)
            record = payload['records'][0]
            self.assertEqual(record['status'], 'UNKNOWN')
            self.assertEqual(record['error_class'], 'HarnessError')
            self.assertEqual(record['search_query_id'], 'sq-fixture')
            self.assertEqual(record['budget_modes']['status'], 'UNKNOWN')
            self.assertEqual(record['tradeoff']['status'], 'UNKNOWN')
            self.assertEqual(lock['search_queries'], 1)
            self.assertEqual(lock['budget_unknown_search_queries'], 1)
            self.assertNotIn(poison, json.dumps(payload))
            self.assertNotIn('gold', record)
            self.assertNotIn('b0', record)
            self.assertNotIn('future', record)


if __name__ == '__main__':
    unittest.main()
