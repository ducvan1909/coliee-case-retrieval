from types import SimpleNamespace
import unittest

from pipeline_v2.experiments.cm4_local_runtime import schema_recovery as recovery


class ContinuationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.desc = {'version': recovery.VERSION, 'rejected_request': recovery.REJECTED_REQUEST,
                     'source_events_sha256': recovery.SOURCE_EVENTS_SHA256}
        self.state = SimpleNamespace(
            requests=list(range(43)), actions=42, active_action=None, pending_action=None,
            in_flight=None, final=None, last_receipt={
                'seq': 171, 'request_id': recovery.REJECTED_REQUEST, 'status': 'malformed',
                'received_response': True, 'schema_validation': 'rejected',
                'error': 'response_rejected:ValidationError', 'telemetry_error': None})

    def test_permission_expires_at_next_admission(self):
        self.assertTrue(recovery.continuation_allowed(self.state, self.desc))
        self.state.requests.append(44)
        self.assertFalse(recovery.continuation_allowed(self.state, self.desc))

    def test_unknown_receipt_or_pending_effect_blocks(self):
        self.state.last_receipt['telemetry_error'] = 'unknown'
        self.assertFalse(recovery.continuation_allowed(self.state, self.desc))
        self.state.last_receipt['telemetry_error'] = None
        self.state.pending_action = {'action': 'read_case_passages'}
        self.assertFalse(recovery.continuation_allowed(self.state, self.desc))

    def test_unrelated_runtime_drift_blocks(self):
        with self.assertRaisesRegex(ValueError, 'Unapproved'):
            recovery._compatible_code({'reader.py': 'a'}, {'reader.py': 'b'})
