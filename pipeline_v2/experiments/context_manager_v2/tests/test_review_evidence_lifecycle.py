from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import action_contract, evidence_packet


class EvidenceCoverageTests(unittest.TestCase):
    def test_half_open_coverage_merges_adjacent_and_overlapping_byte_spans(self):
        requested = [10, 20]
        cases = [([[10, 20]], []), ([[10, 19]], [[19, 20]]),
                 ([[10, 14], [14, 20]], []), ([[10, 16], [14, 20]], []),
                 ([[10, 14], [15, 20]], [[14, 15]]), ([[11, 20]], [[10, 11]]),
                 ([[10, 21]], [])]
        for received, expected in cases:
            with self.subTest(received=received):
                self.assertEqual(evidence_packet.gaps(requested, received), expected)

    def test_utf8_offsets_are_bytes_and_a_missing_byte_keeps_gap(self):
        raw = 'é語x'.encode('utf-8')
        self.assertEqual(len(raw), 6)
        self.assertEqual(evidence_packet.gaps([0, 6], [[0, 2], [3, 6]]), [[2, 3]])
        self.assertEqual(raw[2:3], b'\xE8')

    def test_pending_intersection_requires_exact_case_and_source_hash(self):
        engine = SimpleNamespace()
        pending = [{'case_id': 'query.txt', 'source_hash': 'hash-1', 'requested_span': [5, 9]}]
        correct = {'case_id': 'query.txt', 'source_hash': 'hash-1', 'span_bytes': [6, 8]}
        same_span_other_case = {'case_id': 'candidate.txt', 'source_hash': 'hash-1', 'span_bytes': [6, 8]}
        same_span_other_hash = {'case_id': 'query.txt', 'source_hash': 'hash-2', 'span_bytes': [6, 8]}
        with patch.object(action_contract.passage_review, 'delivered', return_value=[]):
            self.assertTrue(action_contract.intersects_pending(correct, pending, engine))
            self.assertFalse(action_contract.intersects_pending(same_span_other_case, pending, engine))
            self.assertFalse(action_contract.intersects_pending(same_span_other_hash, pending, engine))

    @unittest.expectedFailure
    def test_current_excerpt_coverage_should_unlock_finalize_without_receipt(self):
        """Reproduces one-turn lag; current payload is intentionally not consulted."""
        raw = b'citation scope'
        digest = sha256(raw).hexdigest()
        query = {'query_id': 'need-fingerprint', 'need_id': 'need-1',
                 'hits': [{'case_id': 'candidate.txt', 'source_hash': sha256(b'candidate').hexdigest()}]}
        engine = SimpleNamespace(
            identity_check_enabled=True,
            harness=SimpleNamespace(identity=SimpleNamespace(query_id='query.txt', query_source_hash=digest)),
            _branch=lambda name, properties: {'name': name, 'properties': deepcopy(properties)},
        )
        local = {'candidate_id': 'candidate.txt'}
        value = evidence_packet.draft(engine, local, query, 'candidate.txt')
        evidence_packet.add_request(value, {
            'case_id': 'query.txt', 'source_hash': digest, 'span_bytes': [0, len(raw)],
            'requested_span': [0, len(raw)]
        }, 'a_refs')
        local['review_evidence'] = value
        context = {'passage_session': local, 'revision': 4}
        finalize = {'name': 'conclude_candidate', 'parameters': {'type': 'object', 'properties': {'decision': {'type': 'string'}}}}
        compiled_payload = {'available_tools': [finalize], 'last_action_feedback': {}, 'm6': {},
                           'excerpts': [{'case_id': 'query.txt', 'source_hash': digest,
                                         'span_bytes': [0, len(raw)], 'text': raw.decode()}]}
        compiled_schema = {'type': 'object', 'anyOf': [{'properties': {'args': {'type': 'object'}}}]}
        with patch.object(action_contract.passage_review, 'delivered', return_value=[]):
            payload, schema, _, _ = action_contract.project(
                engine, context, query, (compiled_payload, compiled_schema, {}, [])
            )
        self.assertEqual(payload['excerpts'][0]['text'], raw.decode())
        offered = [tool['name'] for tool in payload['available_tools']]
        self.assertIn('conclude_candidate', offered)
        self.assertNotIn(action_contract.RELEASE, offered)
        self.assertEqual(value['read_requests'][0]['status'], 'pending')

    def test_release_rejects_wrong_key_and_missing_reason(self):
        value = {'read_requests': [{'request_key': 'expected', 'status': 'pending'}]}
        for args in ({'request_key': 'wrong', 'reason': 'explicit scope reason'},
                     {'request_key': 'expected', 'reason': ''},
                     {'request_key': 'expected', 'reason': 'abc'}):
            with self.subTest(args=args), self.assertRaises(HarnessError):
                evidence_packet.release(value, [args])
        self.assertEqual(value['read_requests'][0]['status'], 'pending')

    def test_multiple_pending_scopes_refresh_independently(self):
        value = {'read_requests': [
            {'request_key': 'full', 'case_id': 'query.txt', 'source_hash': 'h', 'requested_span': [0, 10], 'status': 'pending'},
            {'request_key': 'partial', 'case_id': 'query.txt', 'source_hash': 'h', 'requested_span': [10, 20], 'status': 'pending'},
            {'request_key': 'other-source', 'case_id': 'candidate.txt', 'source_hash': 'x', 'requested_span': [0, 10], 'status': 'pending'},
        ]}
        evidence_packet.refresh(value, lambda case, digest: {('query.txt', 'h'): [[0, 15]], ('candidate.txt', 'x'): []}[(case, digest)])
        self.assertEqual([row['status'] for row in value['read_requests']], ['received', 'pending', 'pending'])

    def test_actual_final_fit_can_drop_excerpt_while_canonical_rows_remain(self):
        """Engine's final fit can invalidate an earlier optimistic menu projection."""
        from pipeline_v2.agent_harness import Budget
        from pipeline_v2.experiments.context_manager_v2.engine import Engine

        engine = Engine.__new__(Engine)
        canonical = [{'ref': 'ref1', 'case_id': 'query.txt', 'source_hash': 'hash-1',
                      'span_bytes': [0, 8], 'text': 'citation'}]
        payload = {'excerpts': deepcopy(canonical), 'last_action_feedback': {},
                   'available_tools': [{'name': 'conclude_candidate'}]}
        schema = {'type': 'object'}
        calls = []

        def prepare(wire, wire_schema, max_payload_tokens):
            calls.append(deepcopy(wire))
            fitted = deepcopy(wire)
            if fitted['last_action_feedback'].get('progress_warning'):
                fitted['excerpts'] = []
            return fitted, 10, {'input_tokens': 10}

        engine._project_model_view = lambda wire, wire_schema: (deepcopy(wire), deepcopy(wire_schema), {})
        engine.input_policy = SimpleNamespace(prepare=prepare, fingerprint='fixture', transport=None,
            catalog_profile=None, instruction_profile=None, _registry_bytes=b'')
        engine.counter_binding = 'fixture'
        engine.harness = SimpleNamespace(budget=Budget(max_requests=10, max_actions=10, max_input_tokens=100, max_output_tokens=10, max_payload_tokens=100))
        engine._compile_memo = None

        preflight, *_ = engine._fit_review_payload(payload, schema)
        self.assertEqual(preflight['excerpts'], canonical)
        payload['last_action_feedback']['progress_warning'] = 'retry after interrupted attempt'
        final_wire, *_ = engine._fit_review_payload(payload, schema)
        self.assertEqual(final_wire['excerpts'], [])
        self.assertEqual(final_wire['available_tools'], [{'name': 'conclude_candidate'}])
        self.assertEqual(canonical, [{'ref': 'ref1', 'case_id': 'query.txt',
                                     'source_hash': 'hash-1', 'span_bytes': [0, 8], 'text': 'citation'}])
        self.assertEqual(len(calls), 2)


if __name__ == '__main__':
    unittest.main()
