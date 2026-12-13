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

    def test_new_evidence_checkpoint_is_settled_once_without_recovery_bypass(self):
        proof = {
            'version': recovery.VERSION,
            'source_run_sha256': recovery.EVIDENCE_SOURCE_RUN,
            'source_events_sha256': recovery.EVIDENCE_SOURCE_EVENTS,
        }
        state = SimpleNamespace(
            requests=list(range(8)), actions=5, in_flight=None,
            active_action=None, pending_action=None, final=None,
            last_receipt={
                'request_id': recovery.EVIDENCE_REQUEST, 'seq': 25,
                'status': 'success', 'received_response': True,
                'schema_validation': 'passed', 'telemetry_error': None,
            },
        )

        self.assertTrue(recovery.settled_source(state, proof))
        self.assertFalse(recovery.continuation_allowed(state, proof))

        # This permission applies only to the reviewed checkpoint at request 8.
        state.requests.append(8)
        self.assertFalse(recovery.settled_source(state, proof))

    def test_new_evidence_checkpoint_rejects_unknown_or_unsettled_receipt(self):
        proof = {
            'version': recovery.VERSION,
            'source_run_sha256': recovery.EVIDENCE_SOURCE_RUN,
            'source_events_sha256': recovery.EVIDENCE_SOURCE_EVENTS,
        }
        state = SimpleNamespace(
            requests=list(range(8)), actions=5, in_flight=None,
            active_action=None, pending_action=None, final=None,
            last_receipt={
                'request_id': recovery.EVIDENCE_REQUEST, 'seq': 25,
                'status': 'success', 'received_response': True,
                'schema_validation': 'passed', 'telemetry_error': None,
            },
        )
        self.assertTrue(recovery.settled_source(state, proof))

        for field, value in (
            ('request_id', 'different-request'),
            ('seq', 27),
            ('status', 'unknown'),
            ('received_response', False),
            ('schema_validation', 'failed'),
            ('telemetry_error', 'unknown'),
        ):
            with self.subTest(field=field):
                receipt = dict(state.last_receipt)
                receipt[field] = value
                state.last_receipt = receipt
                self.assertFalse(recovery.settled_source(state, proof))
                state.last_receipt = {
                    'request_id': recovery.EVIDENCE_REQUEST, 'seq': 25,
                    'status': 'success', 'received_response': True,
                    'schema_validation': 'passed', 'telemetry_error': None,
                }

        for field in ('in_flight', 'active_action', 'pending_action', 'final'):
            with self.subTest(field=field):
                setattr(state, field, {'pending': True})
                self.assertFalse(recovery.settled_source(state, proof))
                setattr(state, field, None)

        for field, value in (
            ('source_run_sha256', '0' * 64),
            ('source_events_sha256', '0' * 64),
            ('version', 'unknown'),
        ):
            with self.subTest(proof_field=field):
                changed = dict(proof)
                changed[field] = value
                with self.assertRaisesRegex(ValueError, 'Unknown context continuation'):
                    recovery.settled_source(state, changed)
