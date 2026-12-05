"""New survey policy is explicit, prepare-bound, and rejected before provider setup."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import live
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import registry


class ModelSurveyCLITests(unittest.TestCase):
    def test_model_policy_requires_survey_profile_before_namespace_or_transport(self):
        with TemporaryDirectory() as directory:
            run = Path(directory) / 'new'
            argv = ['live', 'prepare', '--run-dir', str(run),
                    '--survey-completion-policy', 'model_controlled_v1']
            with patch('sys.argv', argv), patch.object(live, 'ModalQwenTransport', side_effect=AssertionError('No provider setup')):
                with self.assertRaises(SystemExit):
                    live.main()
            self.assertFalse(run.exists())

    def test_run_cannot_override_prepared_survey_policy(self):
        with TemporaryDirectory() as directory:
            argv = ['live', 'run', '--run-dir', directory,
                    '--survey-completion-policy', 'full_coverage']
            with patch('sys.argv', argv), patch.object(live, 'ModalQwenTransport', side_effect=AssertionError('No provider setup')):
                with self.assertRaises(SystemExit):
                    live.main()

    def test_controlled_registry_is_verified_even_with_full_instructions(self):
        with TemporaryDirectory() as directory:
            options = {'wait_seconds': None, 'reranker_function_id': 'fu-test', 'survey_first': True,
                       'survey_completion_policy': 'model_controlled_v1', 'instruction_profile': 'full',
                       'prompt_registry': registry()}
            with patch.object(live, 'ModalQwenTransport', side_effect=AssertionError('No provider setup')):
                with self.assertRaisesRegex(HarnessError, 'registry drift'):
                    with live.runtime(Path(directory), Path(directory), {}, options, None):
                        self.fail('A wrong frozen registry must not enter runtime')
