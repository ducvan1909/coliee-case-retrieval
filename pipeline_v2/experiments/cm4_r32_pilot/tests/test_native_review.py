"""R3.2b.2 tests through the original Engine receipt and evidence validators."""
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, ModelReply
from pipeline_v2.experiments.cm4_r32_pilot import native
from pipeline_v2.experiments.context_manager_v2 import passage_review, query_review
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle import (
    opened_pending, complete_compiler,
)


class NativeEngineReceiptTests(unittest.TestCase):
    def admitted(self, directory):
        _, engine, tools = opened_pending(directory)
        with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
            prepared = engine.prepare()
        return engine, tools, prepared

    def test_native_reply_and_action_commit_use_exact_admitted_request(self):
        with TemporaryDirectory() as directory:
            engine, _, prepared = self.admitted(directory)
            action = choose(prepared, 'return_to_candidates',
                            reason='Fixture keeps this candidate case open.')
            receipt = {
                'request_id': prepared['request_id'], 'action': action,
                'input_tokens': prepared['input_tokens'], 'output_tokens': 5,
                'latency_ms': 1.0, 'metadata': {'request_id': prepared['request_id'],
                                                'call_id': 'fixture-call',
                                                'submission_attempted': True},
            }
            native._commit(engine, receipt)
            state = engine.state()
            self.assertIsNone(state.in_flight)
            self.assertIsNone(state.pending_action)
            self.assertEqual(state.last_receipt['status'], 'success')
            query = next(iter(query_review.queries(engine._events(), engine.context()).values()))
            self.assertIsNone(query['conclusion'])
            self.assertEqual(state.receipts[prepared['request_id']]['input_tokens'],
                             prepared['input_tokens'])

    def test_wrong_native_receipt_request_is_rejected_without_commit(self):
        with TemporaryDirectory() as directory:
            engine, _, prepared = self.admitted(directory)
            before = deepcopy(engine.state().snapshot())
            with self.assertRaisesRegex(ValueError, 'Receipt in-flight differs'):
                native._commit(engine, {
                    'request_id': '0' * 64, 'action': {}, 'input_tokens': 0,
                    'output_tokens': 0, 'latency_ms': None, 'metadata': {},
                })
            self.assertEqual(engine.state().snapshot(), before)

    def test_final_fit_drop_does_not_make_hidden_excerpt_receipt_visible(self):
        with TemporaryDirectory() as directory:
            _, engine, _ = opened_pending(directory)
            before = deepcopy(engine.state().delivered)

            def drop_final_wire(payload, schema, max_payload_tokens):
                fitted = deepcopy(payload)
                fitted['excerpts'] = []
                return fitted, 10, {'input_tokens': 10}

            from types import SimpleNamespace
            engine.input_policy = SimpleNamespace(
                prepare=drop_final_wire, fingerprint='native-fixture-drop',
                transport=None, catalog_profile=None, instruction_profile=None,
                _registry_bytes=b'',
            )
            with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
                prepared = engine.prepare()
            self.assertTrue(prepared['manifest']['excerpts'])
            self.assertEqual(prepared['manifest']['review_evidence_visibility']['visible_refs'], [])
            action = choose(prepared, 'return_to_candidates',
                            reason='The fitted request did not include the requested passage.')
            native._commit(engine, {
                'request_id': prepared['request_id'], 'action': action,
                'input_tokens': 10, 'output_tokens': 2, 'latency_ms': 1.0,
                'metadata': {'request_id': prepared['request_id'],
                             'submission_attempted': True},
            })
            self.assertEqual(engine.state().delivered, before)
            query = next(iter(query_review.queries(engine._events(), engine.context()).values()))
            saved = engine.context()['passage_positions'][query['query_id']]['B_A']['review_evidence']
            self.assertEqual(saved['read_requests'][0]['status'], 'pending')


if __name__ == '__main__':
    unittest.main()
