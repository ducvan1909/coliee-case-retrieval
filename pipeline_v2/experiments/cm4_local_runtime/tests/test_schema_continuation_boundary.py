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


class ReleaseContinuationBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.descriptor = {
            'version': recovery.VERSION,
            'source_run_sha256': recovery.RELEASE_INCIDENT['source_run_sha256'],
            'rejected_request': recovery.RELEASE_INCIDENT['rejected_request'],
            'source_events_sha256': recovery.RELEASE_INCIDENT['source_events_sha256'],
        }
        self.state = SimpleNamespace(
            requests=list(range(74)), actions=72, active_action=None, pending_action=None,
            in_flight=None, final=None, last_receipt={
                'seq': 293, 'request_id': recovery.RELEASE_INCIDENT['rejected_request'],
                'status': 'malformed', 'received_response': True,
                'schema_validation': 'rejected',
                'error': 'response_rejected:ValidationError', 'telemetry_error': None})

    def test_release_incident_uses_its_own_frozen_boundary(self):
        self.assertEqual(recovery.incident(self.descriptor)['event_count'], 293)
        self.assertEqual(recovery.incident(self.descriptor)['requests'], 74)
        self.assertNotEqual(recovery.incident(self.descriptor)['event_count'], recovery.EVENT_COUNT)
        self.assertTrue(recovery.continuation_allowed(self.state, self.descriptor))

    def test_release_permission_expires_at_request_75(self):
        self.state.requests.append(75)
        self.assertFalse(recovery.continuation_allowed(self.state, self.descriptor))

    def test_release_boundary_rejects_receipt_sequence_or_identity_drift(self):
        for key, value in (('seq', 292), ('request_id', 'different-request'),
                           ('status', 'success'), ('schema_validation', 'accepted'),
                           ('error', 'different-error')):
            with self.subTest(key=key):
                self.state.last_receipt[key] = value
                self.assertFalse(recovery.continuation_allowed(self.state, self.descriptor))
                self.state.last_receipt[key] = {
                    'seq': 293, 'request_id': recovery.RELEASE_INCIDENT['rejected_request'],
                    'status': 'malformed', 'received_response': True,
                    'schema_validation': 'rejected',
                    'error': 'response_rejected:ValidationError', 'telemetry_error': None}[key]

    def test_release_boundary_rejects_other_incident_and_unknown_state(self):
        wrong_incident = dict(self.descriptor, source_events_sha256='0' * 64)
        self.assertFalse(recovery.continuation_allowed(self.state, wrong_incident))
        self.state.last_receipt['telemetry_error'] = 'unknown'
        self.assertFalse(recovery.continuation_allowed(self.state, self.descriptor))
