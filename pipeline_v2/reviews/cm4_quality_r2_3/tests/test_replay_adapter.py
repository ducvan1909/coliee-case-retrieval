"""Adapter failure-path tests; use a temporary inventory and mock the raw event read."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.reviews.cm4_quality_r2_3 import replay_adapter


class ReplayAdapterTests(unittest.TestCase):
    def test_missing_scored_input_remains_unknown_and_locks_without_overwrite(self):
        with TemporaryDirectory() as temp:
            root = Path(temp) / 'artifact-root'
            output = Path(temp) / 'output'
            inventory_path = root / 'pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json'
            inventory_path.parent.mkdir(parents=True)
            inventory = [{
                'run_id': 'PROD_SELECTED10_EVFIX',
                'query_case': 'query-case-fixture.txt',
                'case_dir': str(Path(temp) / 'missing-case-dir'),
                # Evaluator-only poison fields must not appear in frozen selection output.
                'gold': ['candidate-gold-fixture.txt'],
                'prediction': ['candidate-model-label-fixture.txt'],
                'tp': 1,
                'search_queries': [{
                    'search_query_id': 'search-query-fixture-id',
                    'event_result_seq': 27,
                }],
            }]
            inventory_path.write_text(json.dumps(inventory), encoding='utf-8')

            with patch.object(replay_adapter, '_load_result', side_effect=OSError('fixture input missing')):
                lock = replay_adapter.run(root, output)

            selections_path = output / 'R23_SELECTIONS.json'
            lock_path = output / 'R23_LOCK.json'
            self.assertTrue(selections_path.is_file())
            self.assertTrue(lock_path.is_file())
            payload = json.loads(selections_path.read_text(encoding='utf-8'))
            self.assertEqual(len(payload['records']), 1)
            record = payload['records'][0]
            self.assertEqual(record['status'], 'UNKNOWN')
            self.assertEqual(record['error_class'], 'OSError')
            self.assertEqual(record['search_query_id'], 'search-query-fixture-id')
            self.assertNotIn('b0', record)
            self.assertNotIn('seed', record)
            self.assertNotIn('variants', record)
            self.assertEqual(lock['statuses'], {'EVALUATED': 0, 'UNKNOWN': 1, 'MISMATCH': 0})
            self.assertEqual(lock['search_queries'], 1)
            self.assertIn('selection_checksum', lock)
            self.assertTrue(lock['input_and_code_checksums'])
            encoded = selections_path.read_bytes()
            self.assertEqual(lock['selection_checksum'], __import__('hashlib').sha256(encoded).hexdigest())
            serialized = json.dumps(payload, ensure_ascii=False)
            for poison in ('candidate-gold-fixture.txt', 'candidate-model-label-fixture.txt', '"tp"'):
                self.assertNotIn(poison, serialized)

            original_selection = selections_path.read_bytes()
            original_lock = lock_path.read_bytes()
            with patch.object(replay_adapter, '_load_result', side_effect=AssertionError('must not reread')):
                with self.assertRaises(FileExistsError):
                    replay_adapter.run(root, output)
            self.assertEqual(selections_path.read_bytes(), original_selection)
            self.assertEqual(lock_path.read_bytes(), original_lock)


if __name__ == '__main__':
    unittest.main()
