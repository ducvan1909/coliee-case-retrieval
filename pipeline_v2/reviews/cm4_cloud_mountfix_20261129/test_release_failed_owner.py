from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.snapshots import SnapshotReuseError
from . import release_failed_owner as operation


class ReleaseChecks(unittest.TestCase):
    def setUp(self):
        self.pops = []
        self.owner = deepcopy(operation.EXPECTED)
        self.owners = SimpleNamespace(get=lambda key: self.owner,
            pop=lambda key: self.pops.append(key) or self.owner)
        self.volume = SimpleNamespace(listdir=lambda *a, **kw: [])
        def failed(**kwargs):
            raise SnapshotReuseError(operation.ERROR)
        self.call = SimpleNamespace(get=failed)

    def test_preview_confirms_terminal_failure_without_mutation(self):
        with patch('pipeline_v2.agent_harness.modal_qwen.traceback_contains_remote_call', return_value=True):
            report = operation.inspect_and_release(self.owners, self.volume, self.call)
        self.assertFalse(report['removed'])
        self.assertEqual(self.pops, [])

    def test_release_only_exact_owner_after_terminal_empty_and_quiescent_checks(self):
        with TemporaryDirectory() as directory, patch(
                'pipeline_v2.agent_harness.modal_qwen.traceback_contains_remote_call', return_value=True):
            output = Path(directory)/'audit'
            report = operation.inspect_and_release(self.owners, self.volume, self.call,
                release=True, quiescent=True, output=output)
            self.assertTrue(report['removed'])
            self.assertEqual(self.pops, ['global-cpu-owner'])
            self.assertTrue((output/'admission.json').exists() and (output/'result.json').exists())

    def test_foreign_owner_pending_nonremote_or_nonempty_checkpoint_never_popped(self):
        with patch('pipeline_v2.agent_harness.modal_qwen.traceback_contains_remote_call', return_value=True):
            self.owner = {**operation.EXPECTED, 'nonce': 'someone-else'}
            with self.assertRaises(RuntimeError):
                operation.inspect_and_release(self.owners, self.volume, self.call, release=True)
            self.owner = deepcopy(operation.EXPECTED)
            pending = SimpleNamespace(get=lambda **kw: (_ for _ in ()).throw(TimeoutError()))
            with self.assertRaises(RuntimeError):
                operation.inspect_and_release(self.owners, self.volume, pending, release=True)
            nonempty = SimpleNamespace(listdir=lambda *a, **kw: ['generations/001.json'])
            with self.assertRaises(RuntimeError):
                operation.inspect_and_release(self.owners, nonempty, self.call, release=True)
            with self.assertRaises(RuntimeError):
                operation.inspect_and_release(self.owners, self.volume, self.call, release=True, quiescent=False)
        with patch('pipeline_v2.agent_harness.modal_qwen.traceback_contains_remote_call', return_value=False):
            with self.assertRaises(RuntimeError):
                operation.inspect_and_release(self.owners, self.volume, self.call, release=True)
        self.assertEqual(self.pops, [])


if __name__ == '__main__':
    unittest.main()
