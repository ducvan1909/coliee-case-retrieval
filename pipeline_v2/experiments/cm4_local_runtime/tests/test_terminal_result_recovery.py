"""Recover a missing terminal export without repeating controller or helper work."""
from contextlib import nullcontext
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport
from pipeline_v2.experiments.cm4_local_runtime import runner
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


class TerminalResultRecoveryTests(unittest.TestCase):
    def setup_runtime(self, directory):
        state = RunState([{'kind': 'run_stopped', 'final': {
            'stop_reason': 'complete', 'workflow_complete': True,
            'prediction': ['candidate.txt'],
        }}])
        engine = SimpleNamespace(state=lambda: state,
                                 inspect=Mock(side_effect=lambda: {'state': state.snapshot()}))
        # Read actual durable cost files through the production implementation,
        # including one historical failed attempt with unknown billing.
        transport = object.__new__(OpenRouterQwenTransport)
        transport.directory = directory / 'work/native/openrouter_requests'
        transport.api = {'max_cost_usd': None}
        for name, cost in (('settled', 0.25), ('failed-retry', None)):
            folder = transport.directory / name
            folder.mkdir(parents=True)
            (folder / 'attempt.json').write_text(json.dumps({
                'request_id': name, 'reserved_cost_usd': '0.50',
            }), encoding='utf8')
            (folder / 'response.json').write_text(json.dumps({
                'body': json.dumps({'usage': {'cost': cost}}),
                'http_elapsed_ms': 10, 'status_code': 200 if cost else 503,
            }), encoding='utf8')
        helper_usage = {'components': {'embedding': {'requests': 2}}}
        cache = SimpleNamespace(usage=Mock(return_value=helper_usage))
        checkpoint = Mock()
        return state, engine, transport, cache, checkpoint

    def execute(self, directory, runtime, mode='resume'):
        with patch.object(runner.plans, 'inspect', return_value={'helpers_bound': True}), \
                patch.object(runner, 'qdrant_preflight'), \
                patch.object(runner.windows_io, 'probe_long_paths'), \
                patch.object(runner, 'runtime', return_value=nullcontext(runtime)), \
                patch.object(runner, 'reconcile_inflight', side_effect=AssertionError('No resend')), \
                patch('pipeline_v2.experiments.context_manager_v2.live.run_loop',
                      side_effect=AssertionError('No controller or helper work')):
            return runner.execute(directory, directory, mode=mode)

    def test_resume_exports_settled_terminal_and_reconstructs_durable_cost(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            state, *runtime = self.setup_runtime(directory)
            result = self.execute(directory, tuple(runtime))
            self.assertEqual(storage.read(directory / 'RESULT.json'), result)
            self.assertTrue(result['state']['workflow_complete'])
            self.assertEqual(result['state']['prediction'], ['candidate.txt'])
            costs = result['controller_api_cost']
            self.assertEqual(costs['requests'], 2)
            self.assertEqual(costs['known_cost_usd'], '0.25')
            self.assertEqual(costs['unknown_cost_requests'], 1)
            self.assertEqual(costs['reserved_unknown_cost_usd'], '0.50')
            self.assertEqual(result['helpers']['components']['embedding']['requests'], 2)
            self.assertEqual(json.loads((directory / 'STATUS.json').read_bytes())['status'], 'TERMINAL')
            runtime[-1].assert_any_call('local_recover_terminal_result')

    def test_fresh_terminal_run_is_rejected(self):
        with TemporaryDirectory() as temporary:
            directory = Path(temporary)
            _, *runtime = self.setup_runtime(directory)
            with self.assertRaisesRegex(RuntimeError, 'terminal'):
                self.execute(directory, tuple(runtime), mode='run')
            self.assertFalse((directory / 'RESULT.json').exists())

    def test_existing_result_or_seal_is_never_repaired(self):
        for name in ('RESULT.json', 'RESULT.json.sha256'):
            with self.subTest(name=name), TemporaryDirectory() as temporary:
                directory = Path(temporary)
                _, *runtime = self.setup_runtime(directory)
                (directory / name).write_bytes(b'preserve ambiguous export')
                with self.assertRaisesRegex(RuntimeError, 'terminal'):
                    self.execute(directory, tuple(runtime))
                self.assertEqual((directory / name).read_bytes(), b'preserve ambiguous export')

    def test_terminal_with_pending_effect_fails_closed(self):
        for field in ('in_flight', 'pending_action', 'active_action'):
            with self.subTest(field=field), TemporaryDirectory() as temporary:
                directory = Path(temporary)
                state, *runtime = self.setup_runtime(directory)
                setattr(state, field, {'request_id': 'unsettled'})
                with self.assertRaisesRegex(RuntimeError, 'unsettled'):
                    self.execute(directory, tuple(runtime))
                self.assertFalse((directory / 'RESULT.json').exists())


if __name__ == '__main__':
    unittest.main()
