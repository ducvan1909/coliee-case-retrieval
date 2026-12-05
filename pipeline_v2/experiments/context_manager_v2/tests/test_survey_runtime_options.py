"""Prepared survey modes are validated before transport and cannot override a run."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import live


class SurveyRuntimeOptionsTests(unittest.TestCase):
    def test_absent_keys_do_not_change_legacy_constructor(self):
        self.assertEqual(live.survey_runtime_options({'survey_completion_policy': 'full_coverage'}), {})

    def test_approved_modes_round_trip_without_adding_defaults(self):
        options = {'survey_completion_policy': 'model_controlled_v1',
                   'survey_read_order': 'mechanical_need_local_v1',
                   'survey_pack_mode': 'multi_span_v1', 'survey_boundary_policy': 'sentence_v1',
                   'survey_priority_group_size': 3, 'survey_max_primary_windows': 2}
        result = live.survey_runtime_options(options)
        self.assertEqual(result, {k: options[k] for k in live.SURVEY_OPTION_KEYS})
        self.assertEqual(options['survey_completion_policy'], 'model_controlled_v1')

    def test_unknown_modes_and_bad_limits_rejected(self):
        for key, value in [('survey_read_order', 'classifier'), ('survey_pack_mode', 'all'),
                           ('survey_boundary_policy', 'truncate'), ('survey_max_primary_windows', True),
                           ('survey_priority_group_size', 0), ('survey_max_primary_windows', 4),
                           ('survey_priority_group_size', '3')]:
            with self.subTest(key=key, value=value), self.assertRaises(HarnessError):
                live.survey_runtime_options({'survey_completion_policy': 'model_controlled_v1', key: value})

    def test_new_modes_require_controlled_survey(self):
        for key, value in [('survey_read_order', 'mechanical_priority_v1'),
                           ('survey_pack_mode', 'multi_span_v1'),
                           ('survey_boundary_policy', 'sentence_v1')]:
            with self.subTest(key=key), self.assertRaisesRegex(HarnessError, 'model_controlled'):
                live.survey_runtime_options({key: value, 'survey_completion_policy': 'full_coverage'})

    def test_runtime_rejects_before_transport(self):
        with TemporaryDirectory() as directory, patch.object(live, 'ModalQwenTransport',
                side_effect=AssertionError('Must reject before provider setup')):
            with self.assertRaises(HarnessError):
                with live.runtime(Path(directory), Path(directory), {},
                                  {'survey_read_order': 'unknown'}, None):
                    self.fail('Invalid options entered runtime')

    def test_run_flags_cannot_override_prepared_namespace(self):
        for flag, value in [('--survey-read-order', 'mechanical_priority_v1'),
                            ('--survey-pack-mode', 'multi_span_v1'),
                            ('--survey-boundary-policy', 'sentence_v1'),
                            ('--survey-priority-group-size', '3'),
                            ('--survey-max-primary-windows', '2')]:
            with self.subTest(flag=flag), TemporaryDirectory() as directory:
                argv = ['live', 'run', '--run-dir', directory, flag, value]
                with patch('sys.argv', argv), patch.object(live, 'ModalQwenTransport',
                        side_effect=AssertionError('No provider setup')):
                    with self.assertRaises(SystemExit):
                        live.main()


if __name__ == '__main__':
    unittest.main()
