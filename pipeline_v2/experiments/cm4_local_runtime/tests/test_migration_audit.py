"""Negative terminal and cost audit checks independent of runtime submission."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_local_runtime.case_artifacts import validate_terminal_state
from pipeline_v2.experiments.cm4_local_runtime import migration


class MigrationAuditTests(unittest.TestCase):
    def test_saved_complete_cannot_override_native_failure(self):
        final = {'stop_reason': 'failure', 'fallback': True}
        state = SimpleNamespace(final=final, in_flight=None, pending_action=None,
                                active_action=None, usage=lambda: {})
        result = {'state': {'final': {**final, 'workflow_complete': True}, 'usage': {}}}
        with self.assertRaisesRegex(ValueError, 'native outcome'):
            validate_terminal_state({'query_id': '000431.txt'}, result, state)

    def test_compacting_cost_keeps_unknown_usage_and_receipt_locator(self):
        from pathlib import Path
        durable = {'active_case_cost': {'requests': 3, 'known_cost_usd': '0.02',
                   'unknown_cost_requests': 1, 'reserved_unknown_cost_usd': '0.01',
                   'rows': [{'request_id': 'receipt-identity'}]},
                   'active_case_helpers': {'components': {'embedding': {'unknown_calls': 1}}}}
        with patch.object(migration.train_run, '_durable_usage', return_value=durable):
            result = migration._compact_usage(Path('managed/query-case'))
        self.assertNotIn('rows', result['active_case_cost'])
        self.assertEqual(result['active_case_cost']['requests'], 3)
        self.assertEqual(result['active_case_cost']['unknown_cost_requests'], 1)
        self.assertEqual(result['active_case_cost']['reserved_unknown_cost_usd'], '0.01')
        self.assertEqual(result['active_case_helpers']['components']['embedding']['unknown_calls'], 1)
        self.assertIn('receipt_directory', result['active_case_cost'])
