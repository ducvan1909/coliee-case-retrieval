"""Direct run/resume exit codes expose paused and unreconciled execution."""
from contextlib import nullcontext, redirect_stdout
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_local_runtime import __main__ as cli


class CliStatusTests(unittest.TestCase):
    def invoke(self, result):
        with patch.object(cli.plan, 'inspect', return_value={'entry': {'configuration': 'offline'}}), \
                patch.object(cli, 'credentials', return_value=nullcontext()), \
                patch.object(cli, 'execute', return_value=result), redirect_stdout(StringIO()):
            return cli.main(['resume', '--run-dir', str(Path.cwd() / 'cache' / 'offline')])

    def test_pause_and_unknown_outcomes_exit_nonzero(self):
        for status in ('PAUSED', 'WAITING_PROVIDER', 'WAITING_RECONCILIATION', 'BLOCKED'):
            with self.subTest(status=status):
                self.assertEqual(self.invoke({'status': status}), 2)

    def test_unpersisted_runtime_status_exits_nonzero(self):
        self.assertEqual(self.invoke({'runtime_status_persisted': False}), 2)

    def test_terminal_result_preserves_success_exit_code(self):
        self.assertEqual(self.invoke({'state': {'workflow_complete': True}}), 0)

    def test_preflight_preserves_success_exit_code(self):
        with patch.object(cli, 'execute', return_value={'status': 'PASS_LOCAL_OPENROUTER_PREPARE'}), \
                redirect_stdout(StringIO()):
            code = cli.main(['preflight', '--run-dir', str(Path.cwd() / 'cache' / 'offline')])
        self.assertEqual(code, 0)

    def test_execution_exception_propagates(self):
        with patch.object(cli.plan, 'inspect', return_value={'entry': {'configuration': 'offline'}}), \
                patch.object(cli, 'credentials', return_value=nullcontext()), \
                patch.object(cli, 'execute', side_effect=RuntimeError('offline failure')):
            with self.assertRaisesRegex(RuntimeError, 'offline failure'):
                cli.main(['run', '--run-dir', str(Path.cwd() / 'cache' / 'offline')])


if __name__ == '__main__':
    unittest.main()
