import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_q43b_native_read.__main__ import main
from pipeline_v2.experiments.cm4_q43b_native_read.core import probe


class CliBoundaryTests(unittest.TestCase):
    def test_output_outside_scope_is_rejected_before_reading_spec(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'result.json'
            with patch('pipeline_v2.experiments.cm4_q43b_native_read.__main__.read', side_effect=AssertionError('Spec was read')):
                with self.assertRaises(ValueError):
                    main(['probe', '--spec', 'does-not-exist.json', '--output', str(output)])
            self.assertFalse(output.exists())

    def test_existing_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'existing.json'
            output.write_text('protected', encoding='utf-8')
            with self.assertRaises(ValueError):
                main(['probe', '--spec', str(output), '--output', str(output)])
            self.assertEqual(output.read_text(), 'protected')

    def test_unapproved_revision_and_path_traversal_fail_before_pilot_read(self):
        with self.assertRaises(ValueError):
            probe(dict(historical_revision='main'))
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                probe(dict(historical_revision='a4544ef', pilot_root=temporary,
                           attempt_id='../outside', session_id='fixture'))

    def test_missing_assets_are_blockers_without_claiming_native_pass(self):
        with tempfile.TemporaryDirectory() as temporary:
            result = probe(dict(historical_revision='a4544ef', pilot_root=temporary,
                                attempt_id='fixture', session_id='fixture'))
            self.assertTrue(result['blockers'])
            self.assertNotIn('VERIFIED', result['layers'].values())

    def test_synthetic_input_is_explicitly_separate_from_historical_native(self):
        result = probe(dict(historical_revision='a4544ef', attempt_id=None, session_id=None))
        self.assertEqual(result['layers']['native_state'], 'NOT_APPLICABLE_SYNTHETIC_FIXTURE')
