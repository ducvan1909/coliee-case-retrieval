from types import SimpleNamespace
import unittest

from pipeline_v2.experiments.cm4_local_runtime import source_context_recovery as recovery


class ContextRecoveryBoundaryTests(unittest.TestCase):
    def test_permission_only_at_reviewed_settled_receipt(self):
        proof = {'version': recovery.VERSION, 'source_events_sha256': recovery.SOURCE_EVENTS}
        state = SimpleNamespace(requests=list(range(7)), actions=4, in_flight=None,
            active_action=None, pending_action=None, final=None, last_receipt={
                'request_id': recovery.REQUEST, 'seq': 23, 'error': 'repeated_source_context',
                'status': 'malformed', 'schema_validation': 'passed',
                'received_response': True, 'telemetry_error': None,
                'cm_generation_recovery': {'exhausted': True, 'failures': 3}})
        self.assertTrue(recovery.continuation_allowed(state, proof))
        state.requests.append(8)
        self.assertFalse(recovery.continuation_allowed(state, proof))
        state.requests.pop()
        state.last_receipt['telemetry_error'] = 'unknown'
        self.assertFalse(recovery.continuation_allowed(state, proof))

    def test_model_or_input_change_is_rejected(self):
        plan = {'manifest': {'code': {}, 'files': {}}, 'fresh': True,
                'inherited_state': False, 'configuration': {'model': 'pinned'}}
        other = {**plan, 'configuration': {'model': 'different'}}
        with self.assertRaisesRegex(ValueError, 'semantics'):
            recovery.compatible_plan(plan, other)
