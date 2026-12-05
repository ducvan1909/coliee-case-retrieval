from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from . import cli, release_failed_owner as release


class NamespaceTests(unittest.TestCase):
    def test_new_run_config_only_for_synchronous_command_originals_restored(self):
        old = cli.dispatcher.TARGET_RUN, cli.dispatcher.CONFIG_NAME, cli.dispatcher.inspect_source
        with patch.object(cli.dispatcher, 'check', side_effect=lambda directory: (
                cli.dispatcher.TARGET_RUN, cli.dispatcher.CONFIG_NAME)):
            self.assertEqual(cli.command('check', Path('fake')), (cli.TARGET_RUN, cli.CONFIG_NAME))
        self.assertEqual((cli.dispatcher.TARGET_RUN, cli.dispatcher.CONFIG_NAME, cli.dispatcher.inspect_source), old)

    def test_source_metadata_cannot_rebind_a_different_generation20_hash(self):
        with patch.object(cli.dispatcher, 'inspect_source', return_value={'sha256': 'a'*64}):
            with cli.namespace():
                with self.assertRaises(ValueError):
                    cli.dispatcher.inspect_source(None, {})

    def test_submit_requires_genuine_source_proof_before_dispatch(self):
        with TemporaryDirectory() as name, patch.object(cli.dispatcher, 'submit') as submit:
            with self.assertRaisesRegex(RuntimeError, 'Genuine source proof'):
                cli.command('submit', Path(name))
            submit.assert_not_called()


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.owner = deepcopy(release.EXPECTED)
        self.grant = release.read_json(release.FAILED/'plan-template.json')['source_native_grant']
        self.successor = None
        self.pops = []
        def get(key):
            if key == 'global-cpu-owner':
                return self.owner
            return self.grant if key == 'native-grant:'+release.PARENT else self.successor
        self.owners = SimpleNamespace(get=get, pop=lambda key: self.pops.append(key) or self.owner)
        self.state = SimpleNamespace(listdir=lambda *a, **kw: [])
        def failed(**kw):
            raise FileNotFoundError(2, 'No such file or directory', release.MISSING)
        self.call = SimpleNamespace(get=failed)

    def test_preview_and_explicit_release_preserve_old_grant(self):
        with patch('pipeline_v2.agent_harness.modal_qwen.traceback_contains_remote_call', return_value=True):
            preview = release.inspect_and_release(self.owners, self.state, self.call)
            self.assertFalse(preview['removed'])
            self.assertEqual(self.pops, [])
            with TemporaryDirectory() as name:
                output = Path(name)/'audit'
                result = release.inspect_and_release(self.owners, self.state, self.call,
                    release=True, quiescent=True, output=output)
                self.assertTrue(result['removed'])
                self.assertTrue((output/'result.json').exists())
        self.assertEqual(self.pops, ['global-cpu-owner'])
        self.assertEqual(result['original_native_grant'], self.grant)

    def test_foreign_owner_successor_or_target_state_prevents_pop(self):
        with patch('pipeline_v2.agent_harness.modal_qwen.traceback_contains_remote_call', return_value=True):
            self.owner = {**release.EXPECTED, 'nonce': 'foreign'}
            with self.assertRaises(RuntimeError):
                release.inspect_and_release(self.owners, self.state, self.call)
            self.owner = deepcopy(release.EXPECTED)
            self.successor = {'admitted': True}
            with self.assertRaises(RuntimeError):
                release.inspect_and_release(self.owners, self.state, self.call)
            self.successor = None
            nonempty = SimpleNamespace(listdir=lambda *a, **kw: [SimpleNamespace(
                path='runs/'+release.EXPECTED['run_id']+'/generations/001.json')])
            with self.assertRaises(RuntimeError):
                release.inspect_and_release(self.owners, nonempty, self.call)
        self.assertEqual(self.pops, [])


if __name__ == '__main__':
    unittest.main()
