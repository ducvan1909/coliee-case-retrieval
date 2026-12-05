from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest
from . import cli


class DispatchChecks(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=cli.ROOT/'cache')
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)/'run'
        with patch.object(cli, 'validate_local'):
            cli.prepare(self.directory)

    def test_local_preparation_has_provider_false_so_far_and_exact_launch_config(self):
        self.assertEqual(read_json(self.directory/'launch-config.json'), cli.CONFIG)
        self.assertEqual(read_json(self.directory/'plan.json')['provider_calls_so_far'], 0)
        self.assertFalse((self.directory/'admission.json').exists())

    def test_admission_precedes_upload_and_spawn_same_checkpoint_no_resend(self):
        seen = []
        def put_file(path, remote):
            self.assertTrue((self.directory/'admission.json').exists())
            seen.append(('upload', remote))
        def spawn(*args):
            self.assertTrue((self.directory/'config-upload.json').exists())
            self.assertEqual(args, (cli.BUNDLE_ID, cli.RUN_ID, 'native', cli.CONFIG_NAME))
            seen.append(('spawn', args))
            return SimpleNamespace(object_id='fc-fake-native')
        function = SimpleNamespace(object_id=cli.CPU_FUNCTION, spawn=spawn)
        function.hydrate = lambda: function
        volume = SimpleNamespace(batch_upload=lambda **kw: nullcontext(SimpleNamespace(put_file=put_file)))
        with patch.object(cli, 'validate_local'), patch('modal.Dict.from_name',
                return_value=SimpleNamespace(get=lambda key: None)), patch('modal.Function.from_name',
                return_value=function), patch('modal.Volume.from_name', return_value=volume):
            result = cli.submit(self.directory)
            self.assertEqual(result['scope']['controller_max_calls'], 4)
            with self.assertRaises(ValueError):
                cli.submit(self.directory)
        self.assertEqual([x[0] for x in seen], ['upload', 'spawn'])

    def test_held_owner_or_existing_grant_refuses_before_admission(self):
        for mode in ('owner', 'grant'):
            def get(key):
                return {'held': True} if (key == 'global-cpu-owner') == (mode == 'owner') else None
            with self.subTest(mode=mode), patch.object(cli, 'validate_local'), patch(
                    'modal.Dict.from_name', return_value=SimpleNamespace(get=get)):
                with self.assertRaises(RuntimeError):
                    cli.submit(self.directory)
                self.assertFalse((self.directory/'admission.json').exists())

    def test_spawn_gap_remains_admitted_and_cannot_be_resubmitted(self):
        function = SimpleNamespace(object_id=cli.CPU_FUNCTION)
        function.hydrate = lambda: function
        function.spawn = lambda *args: (_ for _ in ()).throw(ConnectionError('unknown spawn'))
        volume = SimpleNamespace(batch_upload=lambda **kw: nullcontext(SimpleNamespace(put_file=lambda *a: None)))
        with patch.object(cli, 'validate_local'), patch('modal.Dict.from_name',
                return_value=SimpleNamespace(get=lambda key: None)), patch('modal.Function.from_name',
                return_value=function), patch('modal.Volume.from_name', return_value=volume):
            with self.assertRaises(ConnectionError):
                cli.submit(self.directory)
            with self.assertRaises(ValueError):
                cli.submit(self.directory)
        self.assertTrue((self.directory/'admission.json').exists())
        self.assertFalse((self.directory/'submission.json').exists())

    def test_failed_collect_preserves_nonzero_smoke_allowance_unknown_usage_and_same_call(self):
        write_once(self.directory/'submission.json', {'call_id': 'fc-fake-native',
            'run_id': cli.RUN_ID, 'scope': cli.SCOPE})
        with patch('modal.FunctionCall.from_id', return_value=object()) as lookup, patch(
                'pipeline_v2.agent_harness.modal_qwen.ModalQwenTransport._wait_for_result',
                side_effect=RuntimeError('fixture interrupted collection')):
            with self.assertRaises(RuntimeError):
                cli.collect(self.directory)
        lookup.assert_called_once_with('fc-fake-native')
        failure = read_json(self.directory/'collect-failure-0001.json')
        self.assertEqual(failure['scope']['controller_max_calls'], 4)
        self.assertIsNone(failure['model_usage'])
        self.assertFalse(failure['resubmission_authorized'])


if __name__ == '__main__':
    unittest.main()
