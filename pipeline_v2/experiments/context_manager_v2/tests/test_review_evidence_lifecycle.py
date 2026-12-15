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

    def test_current_excerpt_coverage_should_unlock_finalize_without_receipt(self):
        fixture = lifecycle_fixture()
        before = deepcopy(fixture[1])
        result = fit_fixture(fixture)
        self.assertIn('conclude_candidate', [t['name'] for t in result[0]['available_tools']])
        self.assertNotIn(action_contract.RELEASE, [t['name'] for t in result[0]['available_tools']])
        self.assertEqual(fixture[1], before)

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




from tempfile import TemporaryDirectory
from pathlib import Path
import ast
import json

from pipeline_v2.agent_harness import Budget, SourceExcerpt
from pipeline_v2.agent_harness.contracts import encode, fingerprint, WorkflowPaused
from pipeline_v2.agent_harness.evidence import source_record
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import PromptBudgetExceeded


def lifecycle_fixture(spans=((0, 8),), requested=(0, 8), role='a_refs', prior=()):
    raw = b'citation' * 2000
    digest = sha256(raw).hexdigest()
    engine = Engine.__new__(Engine)
    engine.action_contract_enabled = engine.identity_check_enabled = True
    engine.counter_binding = 'offline-lifecycle'
    engine._compile_memo = None
    engine._events = lambda: []
    engine.harness = SimpleNamespace(
        identity=SimpleNamespace(query_id='query.txt', query_source_hash=digest),
        budget=Budget(max_requests=100, max_actions=100, max_input_tokens=1000000, max_payload_tokens=100000, max_output_tokens=10))
    engine._project_model_view = lambda wire, schema: (deepcopy(wire), deepcopy(schema), {})
    calls = []
    def prepare(wire, schema, max_payload_tokens):
        calls.append(deepcopy(wire))
        return deepcopy(wire), 10, {'input_tokens': 10}
    engine.input_policy = SimpleNamespace(prepare=prepare, fingerprint='offline-lifecycle',
        transport=None, catalog_profile=None, instruction_profile=None, _registry_bytes=b'')
    query = {'query_id': 'search-query', 'need_id': 'source-need',
             'hits': [{'case_id': 'candidate.txt', 'source_hash': digest}]}
    value = evidence_packet.draft(engine, {}, query, 'candidate.txt')
    evidence_packet.add_request(value, {'case_id': 'query.txt', 'source_hash': digest,
        'span_bytes': list(requested)}, role)
    context = {'revision': 4, 'passage_session': {
        'candidate_id': 'candidate.txt', 'review_evidence': value}}
    rows = [source_record(SourceExcerpt('query.txt', digest, tuple(span),
        raw[span[0]:span[1]].decode(), sha256(raw[span[0]:span[1]]).hexdigest())) for span in spans]
    tools = [{'name': name, 'parameters': {'type': 'object', 'properties': {}}}
             for name in ('conclude_candidate', 'return_to_candidates')]
    payload = {'available_tools': tools, 'm6': {}, 'excerpts': deepcopy(rows), 'last_action_feedback': {}}
    schema = {'type': 'object', 'anyOf': [engine._branch(tool['name'], {}) for tool in tools]}
    engine._fixture_prior = list(prior)
    return engine, context, query, (payload, schema, {}, rows), calls


def fit_fixture(fixture):
    engine, context, query, compiled, calls = fixture
    with patch.object(action_contract.passage_review, 'delivered', return_value=engine._fixture_prior):
        return engine._fit_review_evidence_payload(None, context, query, compiled)


def bound_fixture(fixture):
    engine, context, query, compiled, calls = fixture
    wire, schema, aliases, _, _, proof = fit_fixture(fixture)
    request_id = 'offline-request'
    body = encode(wire).decode()
    proof.update(request_id=request_id, payload_sha256=sha256(body.encode()).hexdigest(),
                 schema_sha256=fingerprint(schema))
    manifest = {'request_id': request_id, 'context': deepcopy(context), 'schema': schema,
        'payload_sha256': proof['payload_sha256'], 'schema_sha256': fingerprint(schema),
        'excerpts': deepcopy(compiled[3]), 'excerpts_sha256': fingerprint(compiled[3]),
        'wire_aliases': aliases, 'review_evidence_visibility': proof}
    admission = {'request_id': request_id, 'payload': body, 'excerpts': deepcopy(compiled[3]),
        'current_payload_source_refs': proof['visible_refs'],
        'cm_manifest_sha256': fingerprint(manifest)}
    receipt = {'request_id': request_id, 'status': 'success', 'received_response': True,
               'schema_validation': 'passed', 'telemetry_error': None}
    state = SimpleNamespace(pending_action=receipt, active_action=None, receipts={request_id: receipt},
                            requests={request_id: admission})
    return engine, state, context, query, manifest


class FinalFittedLifecycleTests(unittest.TestCase):
    def test_full_adjacent_overlap_gap_one_byte_and_partial(self):
        for spans, complete in [(((0, 8),), True), (((0, 7),), False),
                (((0, 4), (4, 8)), True), (((0, 5), (3, 8)), True),
                (((0, 3), (4, 8)), False), (((2, 6),), False)]:
            fixture = lifecycle_fixture(spans)
            before = deepcopy(fixture[1])
            result = fit_fixture(fixture)
            offered = [tool['name'] for tool in result[0]['available_tools']]
            with self.subTest(spans=spans):
                self.assertEqual('conclude_candidate' in offered, complete)
                self.assertEqual(len(result[5]['covered_keys']), int(complete))
                self.assertEqual(fixture[1], before)
                self.assertLessEqual(len(fixture[4]), 2)

    def test_prior_receipt_and_current_union(self):
        fixture = lifecycle_fixture(((4, 8),), prior=((0, 4),))
        wire, *_, proof = fit_fixture(fixture)
        self.assertIn('conclude_candidate', [t['name'] for t in wire['available_tools']])
        self.assertEqual(proof['historical_coverage'][proof['covered_keys'][0]], [[0, 4]])
        self.assertEqual(fixture[1]['passage_session']['review_evidence']['read_requests'][0]['status'], 'pending')

    def test_role_source_hash_case_and_alias_identity_fail_closed(self):
        for mutation in ('case', 'hash', 'role', 'text', 'span', 'missing', 'preview_only'):
            fixture = lifecycle_fixture()
            engine, context, query, compiled, _ = fixture
            def prepare(wire, schema, max_payload_tokens):
                wire = deepcopy(wire)
                if mutation == 'case': wire['excerpts'][0]['case_id'] = 'candidate.txt'
                if mutation == 'hash': wire['excerpts'][0]['source_hash'] = 'wrong-hash'
                if mutation == 'role': wire['excerpts'][0]['evidence_role'] = 'b_rule_refs'
                if mutation == 'text': wire['excerpts'][0]['text'] = 'fabricat'
                if mutation == 'span': wire['excerpts'][0]['span_bytes'] = [0, 7]
                if mutation == 'missing': wire['excerpts'] = []
                if mutation == 'preview_only':
                    wire['m6']['preview'] = wire.pop('excerpts')
                return wire, 10, {}
            if mutation == 'role':
                # Purpose labels are host metadata and must survive the canonical-to-wire proof.
                compiled[3][0]['evidence_role'] = 'b_rule_refs'
                compiled[0]['excerpts'][0]['evidence_role'] = 'b_rule_refs'
            engine.input_policy.prepare = prepare
            result = fit_fixture(fixture)
            with self.subTest(mutation=mutation):
                self.assertNotIn('conclude_candidate', [t['name'] for t in result[0]['available_tools']])
                self.assertEqual(result[5]['covered_keys'], [])
        fixture = lifecycle_fixture()
        wire = deepcopy(fixture[3][0]); rows = fixture[3][3]
        wire['excerpts'][0]['ref'] = 'wire-ref'
        self.assertEqual(action_contract.visible_refs(wire, rows, {'wire-ref': rows[0]['ref']}), [rows[0]['ref']])
        self.assertEqual(action_contract.visible_refs(wire, rows, {}), [])

    def test_multiple_pending_keys_preserve_uncovered_release(self):
        fixture = lifecycle_fixture()
        engine, context, query, compiled, _ = fixture
        value = context['passage_session']['review_evidence']
        evidence_packet.add_request(value, {'case_id': 'query.txt',
            'source_hash': engine.harness.identity.query_source_hash, 'span_bytes': [8, 16]}, 'a_refs')
        result = fit_fixture(fixture)
        offered = [tool['name'] for tool in result[0]['available_tools']]
        self.assertNotIn('conclude_candidate', offered)
        release = next(t for t in result[0]['available_tools'] if t['name'] == action_contract.RELEASE)
        self.assertEqual(release['parameters']['properties']['request_key']['enum'], [value['read_requests'][1]['request_key']])
        self.assertEqual(result[5]['covered_keys'], [value['read_requests'][0]['request_key']])

    def test_second_fit_loses_evidence_or_overflows_falls_back_bounded(self):
        for adverse in ('loss', 'truncate', 'overflow', 'oscillate'):
            fixture = lifecycle_fixture()
            engine, _, _, _, calls = fixture
            def prepare(wire, schema, max_payload_tokens):
                calls.append(deepcopy(wire)); wire = deepcopy(wire)
                if 'conclude_candidate' in [t['name'] for t in wire['available_tools']]:
                    if adverse == 'overflow': raise PromptBudgetExceeded('expanded menu above cap')
                    if adverse in ('loss', 'oscillate'): wire['excerpts'] = []
                    if adverse == 'truncate': wire['excerpts'][0]['text'] = wire['excerpts'][0]['text'][:-1]
                return wire, 10, {}
            engine.input_policy.prepare = prepare
            result = fit_fixture(fixture)
            with self.subTest(adverse=adverse):
                self.assertNotIn('conclude_candidate', [t['name'] for t in result[0]['available_tools']])
                self.assertIn(action_contract.RELEASE, [t['name'] for t in result[0]['available_tools']])
                self.assertEqual(len(calls), 2)
                self.assertEqual(result[0]['excerpts'], fixture[3][3])

    def test_no_admissible_action_pauses_without_fit(self):
        fixture = lifecycle_fixture()
        fixture[1]['passage_session']['review_evidence']['read_requests'] = []
        fixture[3][0]['available_tools'] = []
        fixture[3][1]['anyOf'] = []
        with self.assertRaises(WorkflowPaused):
            fit_fixture(fixture)
        self.assertEqual(fixture[4], [])

    def test_binding_validation_rejects_invalid_receipt_and_tampering(self):
        mutations = ('request', 'revision', 'pair', 'key', 'offset', 'source_hash', 'payload',
                     'schema', 'manifest', 'delivery', 'receipt_error', 'receipt_unknown',
                     'receipt_stale', 'receipt_invalid_schema', 'receipt_telemetry', 'duplicate')
        for mutation in mutations:
            engine, state, context, query, manifest = bound_fixture(lifecycle_fixture())
            action_contract.validate_visibility(engine, state, context, query, manifest)
            request_id = manifest['request_id']
            if mutation == 'request': manifest['request_id'] = 'other-request'
            if mutation == 'revision': context['revision'] += 1
            if mutation == 'pair': context['passage_session']['candidate_id'] = 'other-candidate'
            if mutation == 'key': manifest['review_evidence_visibility']['covered_keys'] = ['wrong']
            if mutation == 'offset': manifest['review_evidence_visibility']['requests'][0]['requested_span'] = [0, 7]
            if mutation == 'source_hash': manifest['review_evidence_visibility']['requests'][0]['source_hash'] = 'wrong'
            if mutation == 'payload': state.requests[request_id]['payload'] += ' '
            if mutation == 'schema': manifest['schema']['extra'] = True
            if mutation == 'manifest': state.requests[request_id]['cm_manifest_sha256'] = 'wrong'
            if mutation == 'delivery': state.requests[request_id]['current_payload_source_refs'] = []
            if mutation == 'receipt_error': state.pending_action['status'] = 'error'
            if mutation == 'receipt_unknown': state.pending_action['received_response'] = False
            if mutation == 'receipt_stale': state.pending_action['request_id'] = 'prior-request'
            if mutation == 'receipt_invalid_schema': state.pending_action['schema_validation'] = 'rejected'
            if mutation == 'receipt_telemetry': state.pending_action['telemetry_error'] = 'bad telemetry'
            if mutation == 'duplicate': state.pending_action = None
            with self.subTest(mutation=mutation), self.assertRaises(HarnessError):
                action_contract.validate_visibility(engine, state, context, query, manifest)

    def test_recomputed_proof_rejects_forged_covered_key_even_with_updated_manifest_hash(self):
        engine, state, context, query, manifest = bound_fixture(lifecycle_fixture(((0, 7),)))
        manifest['review_evidence_visibility']['covered_keys'] = [
            context['passage_session']['review_evidence']['read_requests'][0]['request_key']]
        state.requests[manifest['request_id']]['cm_manifest_sha256'] = fingerprint(manifest)
        with self.assertRaises(HarnessError):
            action_contract.validate_visibility(engine, state, context, query, manifest)




from pipeline_v2.experiments.context_manager_v2.tests import test_evidence_packet as packet_fixtures
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as review_fixtures
from pipeline_v2.experiments.context_manager_v2 import passage_review, query_review
from pipeline_v2.experiments.context_manager_v2.cli import choose


def opened_pending(directory):
    helper, engine, tools, _ = packet_fixtures.PacketEngineTests().opened(directory)
    engine.action_contract_enabled = True
    engine.step(lambda prepared: choose(prepared, 'read_passage_attribution'))
    return helper, engine, tools


def complete_compiler():
    original = passage_review.compile_view
    def compile_view(engine, state, context, query, byte_limit, **kwargs):
        payload, schema, handles, rows = original(engine, state, context, query, byte_limit, **kwargs)
        rows = list(rows)
        for request in context.get('passage_session', {}).get('review_evidence', {}).get('read_requests', []):
            if request['status'] == 'pending':
                record = passage_review._record(engine, request['case_id'], request['source_hash'],
                    request['requested_span'], 'Offline fixture full requested evidence')
                if record['ref'] not in {r['ref'] for r in rows}:
                    rows.append(record)
        payload['excerpts'] = deepcopy(rows)
        return payload, schema, handles, rows
    return compile_view


class EngineLifecycleIntegrationTests(unittest.TestCase):
    def test_normal_prepare_pure_single_admission_receipt_commit_and_resume(self):
        with TemporaryDirectory() as directory:
            _, engine, tools = opened_pending(directory)
            before_context = deepcopy(engine.context())
            before_seq = engine._runtime.last_seq
            before_usage = deepcopy(engine.state().usage())
            with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
                first = engine.prepare(admit=False)
                second = engine.prepare(admit=False)
                self.assertEqual(first['payload'], second['payload'])
                self.assertEqual(before_context, engine.context())
                self.assertEqual(before_seq, engine._runtime.last_seq)
                self.assertEqual(before_usage, engine.state().usage())
                self.assertIn('conclude_candidate', [t['name'] for t in first['payload']['available_tools']])
                admitted = engine.prepare()
            self.assertEqual(engine.state().usage()['requests'], before_usage['requests'] + 1)
            request_id = admitted['request_id']
            self.assertEqual(admitted['manifest']['review_evidence_visibility']['request_id'], request_id)
            self.assertEqual(engine.context()['passage_session']['review_evidence']['read_requests'][0]['status'], 'pending')
            # Crash after admission but before receipt: a separately opened view has no new delivery.
            reopened, _ = review_fixtures.PassageReviewTests().make_engine(directory, tools=tools)
            self.assertEqual(reopened.state().delivered, engine.state().delivered)
            self.assertTrue(reopened.state().in_flight)
            action = choose(admitted, 'return_to_candidates', reason='Keep this candidate case pending after reading.')
            engine.reply(request_id, action)
            receipt_prefix = engine._runtime.prefix_sha256
            # Crash after valid receipt, before commit: exact receipt/request can be resumed once.
            resumed, _ = review_fixtures.PassageReviewTests().make_engine(directory, tools=tools)
            resumed.action_contract_enabled = resumed.identity_check_enabled = True
            self.assertEqual(resumed._runtime.prefix_sha256, receipt_prefix)
            self.assertEqual(resumed.state().pending_action['request_id'], request_id)
            resumed.execute_pending()
            query = query_review.active(resumed._events(), admitted['manifest']['context'])
            saved = resumed.context()['passage_positions'][query['query_id']]['B_A']['review_evidence']
            self.assertEqual(saved['read_requests'][0]['status'], 'received')
            self.assertNotIn('resolution_reason', saved['read_requests'][0])
            usage = deepcopy(resumed.state().usage())
            seq = resumed._runtime.last_seq
            with self.assertRaises(HarnessError):
                resumed.execute_pending()
            self.assertEqual(resumed._runtime.last_seq, seq)
            self.assertEqual(resumed.state().usage(), usage)

    def test_final_wire_drop_never_delivers_hidden_canonical_record(self):
        with TemporaryDirectory() as directory:
            _, engine, _ = opened_pending(directory)
            prior = deepcopy(engine._runtime.received_coverage)
            def prepare(wire, schema, max_payload_tokens):
                wire = deepcopy(wire)
                wire['excerpts'] = []
                return wire, 10, {}
            engine.input_policy = SimpleNamespace(prepare=prepare, fingerprint='offline-drop',
                transport=None, catalog_profile=None, instruction_profile=None, _registry_bytes=b'')
            with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
                prepared = engine.prepare()
            self.assertTrue(prepared['manifest']['excerpts'])
            self.assertEqual(prepared['manifest']['review_evidence_visibility']['visible_refs'], [])
            self.assertNotIn('conclude_candidate', [t['name'] for t in prepared['payload']['available_tools']])
            action = choose(prepared, 'return_to_candidates', reason='Keep candidate case pending because evidence was omitted.')
            engine.reply(prepared['request_id'], action)
            self.assertEqual(engine._runtime.received_coverage, prior)
            engine.execute_pending()
            query = query_review.active(engine._events(), prepared['manifest']['context'])
            saved = engine.context()['passage_positions'][query['query_id']]['B_A']['review_evidence']
            self.assertEqual(saved['read_requests'][0]['status'], 'pending')

    def test_frozen_packet_fallback_uses_final_fit_gate(self):
        with TemporaryDirectory() as directory:
            _, engine, _, opened = packet_fixtures.PacketEngineTests().opened(directory)
            engine.action_contract_enabled = True
            roles = packet_fixtures.PacketEngineTests().roles(opened)
            engine.step({'action': 'request_identity_check', 'args': roles})
            self.assertIn('identity_packet', engine.context()['passage_session'])
            calls = []
            def prepare(wire, schema, max_payload_tokens):
                mode = wire['m6']['cm_context']['mode']; calls.append(mode)
                if mode == 'identity_check':
                    raise PromptBudgetExceeded('Frozen full rendered prompt exceeds fixture cap')
                return deepcopy(wire), 20, {}
            engine.input_policy = SimpleNamespace(prepare=prepare, fingerprint='offline-frozen',
                transport=None, catalog_profile=None, instruction_profile=None, _registry_bytes=b'')
            before = deepcopy(engine.context()); seq = engine._runtime.last_seq
            prepared = engine.prepare(admit=False)
            self.assertEqual(prepared['status'], 'ready')
            self.assertIn('identity_check', calls)
            self.assertIn('review_evidence_visibility', prepared['manifest'])
            self.assertNotIn('identity_packet', prepared['manifest']['context']['passage_session'])
            self.assertEqual(engine.context(), before)
            self.assertEqual(engine._runtime.last_seq, seq)
            admitted = engine.prepare()
            self.assertIn('review_evidence_visibility', admitted['manifest'])
            self.assertNotIn('identity_packet', engine.context()['passage_session'])
            engine.reply(admitted['request_id'], choose(admitted, 'return_to_candidates', reason='Keep candidate case pending after frozen fallback.'))
            engine.execute_pending()
            reopened, _ = review_fixtures.PassageReviewTests().make_engine(directory)
            self.assertEqual(reopened.context(), engine.context())
            self.assertEqual(reopened.state().usage(), engine.state().usage())




class AdditionalLifecycleTests(unittest.TestCase):
    def test_safe_release_survives_when_optimistic_menu_has_no_action(self):
        fixture = lifecycle_fixture()
        fixture[3][0]['available_tools'] = []
        fixture[3][1]['anyOf'] = []
        result = fit_fixture(fixture)
        self.assertEqual([t['name'] for t in result[0]['available_tools']], [action_contract.RELEASE])
        self.assertEqual(len(fixture[4]), 1)

    def test_utf8_full_wire_proof_and_missing_multibyte_segment(self):
        fixture = lifecycle_fixture()
        raw = 'é語x'.encode('utf-8'); digest = sha256(raw).hexdigest()
        engine, context, query, compiled, _ = fixture
        engine.harness.identity.query_source_hash = digest
        value = evidence_packet.draft(engine, {}, query, 'candidate.txt')
        evidence_packet.add_request(value, {'case_id': 'query.txt', 'source_hash': digest, 'span_bytes': [0, 6]}, 'a_refs')
        context['passage_session']['review_evidence'] = value
        row = source_record(SourceExcerpt('query.txt', digest, (0, 6), raw.decode(), sha256(raw).hexdigest()))
        compiled[3][:] = [row]; compiled[0]['excerpts'] = [deepcopy(row)]
        self.assertEqual(len(fit_fixture(fixture)[5]['covered_keys']), 1)
        row['text'] = 'éx'; row['span_bytes'] = [0, 3]
        compiled[0]['excerpts'] = [deepcopy(row)]
        self.assertEqual(fit_fixture(fixture)[5]['covered_keys'], [])

    def test_real_error_unknown_stale_and_duplicate_receipts_do_not_deliver_or_resend(self):
        for status in ('error', 'unknown'):
            with self.subTest(status=status), TemporaryDirectory() as directory:
                _, engine, _ = opened_pending(directory)
                coverage = deepcopy(engine._runtime.received_coverage)
                with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
                    prepared = engine.prepare()
                request_id = prepared['request_id']
                with self.assertRaises(HarnessError):
                    engine.reply('wrong-request', status=status)
                engine.reply(request_id, status=status)
                self.assertEqual(engine._runtime.received_coverage, coverage)
                self.assertEqual(engine.context()['passage_session']['review_evidence']['read_requests'][0]['status'], 'pending')
                usage = deepcopy(engine.state().usage()); seq = engine._runtime.last_seq
                with self.assertRaises(HarnessError):
                    engine.reply(request_id, status=status)
                with self.assertRaises(HarnessError):
                    engine.prepare()
                self.assertEqual(engine.state().usage(), usage)
                self.assertEqual(engine._runtime.last_seq, seq)

    def test_legacy_manifest_no_optimistic_authority_and_bad_current_role(self):
        engine, state, context, query, manifest = bound_fixture(lifecycle_fixture())
        del manifest['review_evidence_visibility']
        action_contract.validate_visibility(engine, state, context, query, manifest)
        self.assertEqual(context['passage_session']['review_evidence']['read_requests'][0]['status'], 'pending')
        fixture = lifecycle_fixture(role='b_rule_refs')
        self.assertEqual(fit_fixture(fixture)[5]['covered_keys'], [])

    def test_all_64_historical_scopes_against_actual_final_wire(self):
        report = Path(__file__).resolve().parents[3] / 'reviews/cm4_review_efficiency_m2a/REPORT.md'
        history_root = Path('C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval')
        if not (history_root / 'cache/cm4-runs/compact-survey-e1-053591-v4-20261215').exists():
            self.skipTest('Requires read-only historical E1 wire payloads')
        lines = [line for line in report.read_text(encoding='utf-8').splitlines()
                 if line.startswith('| ') and line.split('|')[1].strip().isdigit()]
        self.assertEqual(len(lines), 64)
        counts = {'B': 0, 'C_union': 0, 'C_missing': 0}
        for line in lines:
            cells = [s.strip() for s in line.split('|')[1:-1]]
            _, category, pair, run, ids, _, request_spec, source_spec, spans, _ = cells
            query_case, candidate = pair.split(' / ')
            request_id = ids.split(' / ')[0]
            native = history_root / 'cache/cm4-runs' / run / 'cases' / ('0001-' + query_case[:-4]) / 'work/native'
            manifest = json.loads((native / 'session/manifests' / (request_id + '.json')).read_bytes())
            attempt = json.loads((native / 'openrouter_requests' / request_id / 'attempt.json').read_bytes())
            wire = json.loads(attempt['body']['messages'][0]['content'].split('\n\nM4 payload (JSON):\n', 1)[1])
            context = manifest['context']; value = context['passage_session']['review_evidence']
            key = request_spec.split(' / ')[0]
            prior = ast.literal_eval(spans.split(' / ')[0])
            engine, _, _, compiled, calls = lifecycle_fixture()
            engine.harness.identity.query_id = query_case
            engine.harness.identity.query_source_hash = value['binding']['query_source_hash']
            engine._fixture_prior = prior
            query = {'query_id': value['binding']['query_id'], 'need_id': value['binding']['need_id'],
                     'hits': [{'case_id': candidate, 'source_hash': value['binding']['candidate_source_hash']}]}
            engine._project_model_view = lambda payload, schema, aliases=manifest['wire_aliases']: (deepcopy(payload), deepcopy(schema), aliases)
            compiled[0]['excerpts'] = wire['excerpts']
            compiled = (compiled[0], compiled[1], {}, manifest['excerpts'])
            fixture = (engine, context, query, compiled, calls)
            result = fit_fixture(fixture)
            complete = key in result[5]['covered_keys']
            with self.subTest(request_id=request_id, category=category):
                self.assertEqual('conclude_candidate' in [t['name'] for t in result[0]['available_tools']], complete)
                if category == 'B':
                    self.assertTrue(complete); counts['B'] += 1
                else:
                    counts['C_union' if complete else 'C_missing'] += 1
        self.assertEqual(counts, {'B': 44, 'C_union': 3, 'C_missing': 17})




def offline_prepare_benchmark(repeats=3):
    """Measure actual prepare on isolated fixtures; never calls a provider."""
    import subprocess
    import time
    import tracemalloc
    import statistics
    from contextlib import ExitStack
    from tokenizers import Tokenizer
    from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
    from pipeline_v2.experiments.cm4_modal_runtime import controller_budget as boundary

    base_text = subprocess.run(['git', 'show',
        '53761fc5801dcd7b1dcf92b3a73ed31838c5e533:pipeline_v2/experiments/context_manager_v2/engine.py'],
        check=True, capture_output=True, text=True, encoding='utf-8').stdout
    base_tree = ast.parse(base_text)
    engine_class = next(n for n in base_tree.body if isinstance(n, ast.ClassDef) and n.name == 'Engine')
    prepare_node = next(n for n in engine_class.body if isinstance(n, ast.FunctionDef) and n.name == 'prepare')
    namespace = vars(engine_module).copy()
    exec(compile(ast.Module(body=[prepare_node], type_ignores=[]), '<M1-frozen-prepare>', 'exec'), namespace)
    old_prepare = namespace['prepare']
    tokenizer_path = Path('E:/Git/coliee-case-retrieval/cache/tokenizers/qwen38_27b_fp8/tokenizer.json')
    tokenizer_sha256 = sha256(tokenizer_path.read_bytes()).hexdigest()
    if tokenizer_sha256 != '0997f410c57a1f4e53b09e4be8f4a172d90edd9564368fb0847030937229b9f3':
        raise AssertionError('Pinned offline benchmark tokenizer changed')
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    samples = []
    for scenario, history_count, complete in (('small_partial', 0, False),
            ('large_full', 0, True), ('long_history_full', 535, True)):
        for mode in ('M1', 'M2a'):
            for repeat in range(repeats):
                with TemporaryDirectory() as directory:
                    helper = review_fixtures.PassageReviewTests()
                    engine, tools = helper.make_engine(directory)
                    original_reply = engine.reply
                    def metered_reply(request_id, *args, **kwargs):
                        if kwargs.get('telemetry') is None:
                            request = engine.state().in_flight
                            kwargs['telemetry'] = SimpleNamespace(
                                input_tokens=request['admitted_input_tokens'],
                                output_tokens=1, latency_ms=1)
                        return original_reply(request_id, *args, **kwargs)
                    engine.reply = metered_reply
                    helper.start(engine)
                    engine.identity_check_enabled = engine.action_contract_enabled = True
                    helper.survey_then_open(engine, 'B_A')
                    engine.step(lambda prepared: choose(prepared, 'read_passage_attribution'))
                    if mode == 'M1':
                        engine.prepare = old_prepare.__get__(engine, Engine)
                    copies = []
                    class HistoricalPayload(dict):
                        def __deepcopy__(self, memo):
                            copies.append(1)
                            return deepcopy(dict(self), memo)
                    # Synthetic in-memory admissions/receipts supplement a valid tiny
                    # durable fixture. These entries are never campaign history.
                    for index in range(history_count):
                        request_id = 'synthetic-history-' + str(index)
                        payload = HistoricalPayload(excerpts=[{'text': 'source ' * 170}] * 128)
                        engine._runtime.state.requests[request_id] = {
                            'request_id': request_id, 'admitted_input_tokens': 1, 'output_token_cap': 1,
                            'payload': payload}
                        engine._runtime.state.receipts[request_id] = {'request_id': request_id,
                            'input_tokens': 0, 'output_tokens': 0, 'status': 'success',
                            'transport_elapsed_ms': 0, 'provider_latency_ms': 0, 'received_response': False}
                    counters = {'fits': 0, 'serializes': 0, 'tokenizes': 0, 'budget_checks': 0}
                    def policy_prepare(wire, schema, max_payload_tokens):
                        counters['tokenizes'] += 1
                        rendered = encode({'payload': wire, 'schema': schema}).decode()
                        tokens = len(tokenizer.encode(rendered).ids)
                        if tokens > max_payload_tokens:
                            raise PromptBudgetExceeded('Fixture tokenizer overflow')
                        return deepcopy(wire), tokens, {'input_tokens': tokens}
                    engine.input_policy = SimpleNamespace(prepare=policy_prepare, fingerprint='benchmark-fixture',
                        transport=None, catalog_profile=None, instruction_profile=None, _registry_bytes=b'')
                    original_fit = engine._fit_review_payload
                    def counted_fit(payload, schema):
                        counters['fits'] += 1
                        return original_fit(payload, schema)
                    engine._fit_review_payload = counted_fit
                    original_reason = boundary._usage_reason
                    def counted_reason(*args, **kwargs):
                        counters['budget_checks'] += 1
                        return original_reason(*args, **kwargs)
                    original_dumps = json.dumps
                    def counted_dumps(*args, **kwargs):
                        counters['serializes'] += 1
                        return original_dumps(*args, **kwargs)
                    boundary.install_controller_budget(engine, provider_usage=True)
                    with ExitStack() as stack:
                        if complete:
                            stack.enter_context(patch.object(passage_review, 'compile_view', side_effect=complete_compiler()))
                        stack.enter_context(patch.object(boundary, '_usage_reason', side_effect=counted_reason))
                        stack.enter_context(patch.object(json, 'dumps', side_effect=counted_dumps))
                        for admit in (False, True):
                            for key in counters: counters[key] = 0
                            copies.clear()
                            previous = engine.state().usage()['requests']
                            tracemalloc.start()
                            cpu = time.process_time(); wall = time.perf_counter()
                            prepared = engine.prepare(admit=admit)
                            elapsed_wall = time.perf_counter() - wall
                            elapsed_cpu = time.process_time() - cpu
                            _, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
                            if prepared['status'] != 'ready':
                                raise AssertionError(prepared)
                            delta = engine.state().usage()['requests'] - previous
                            if delta != int(admit):
                                raise AssertionError('Duplicate or missing admission')
                            samples.append(dict(scenario=scenario, mode=mode, repeat=repeat,
                                admit=admit, history_count=history_count, **counters,
                                historical_payload_copies=len(copies), cpu_s=elapsed_cpu,
                                wall_s=elapsed_wall, peak_bytes=peak, usage_request_delta=delta,
                                input_tokens=prepared['input_tokens']))
    summary = []
    for scenario in ('small_partial', 'large_full', 'long_history_full'):
        for mode in ('M1', 'M2a'):
            for admit in (False, True):
                selected = [s for s in samples if (s['scenario'], s['mode'], s['admit']) == (scenario, mode, admit)]
                row = dict(scenario=scenario, mode=mode, admit=admit)
                for field in ('fits', 'serializes', 'tokenizes', 'budget_checks',
                        'historical_payload_copies', 'cpu_s', 'wall_s', 'peak_bytes', 'input_tokens'):
                    row[field] = statistics.median(s[field] for s in selected)
                summary.append(row)
    return {'method': 'Actual Engine.prepare M1 frozen method versus M2a, tiny durable fixture plus synthetic in-memory history, actual pinned Qwen tokenizer on JSON payload+schema; no production chat template or provider', 'repeats': repeats, 'summary': summary, 'samples': samples}




class CommitConclusionTests(unittest.TestCase):
    def test_newly_unlocked_conclusion_commits_after_valid_receipt(self):
        with TemporaryDirectory() as directory:
            helper, engine, tools = opened_pending(directory)
            with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
                prepared = engine.prepare()
            self.assertTrue(prepared['manifest']['review_evidence_visibility']['covered_keys'])
            args = helper.conclusion(prepared, decision='not_select')
            action = choose(prepared, 'conclude_candidate', **args)
            engine.reply(prepared['request_id'], action)
            engine.execute_pending()
            query = query_review.active(engine._events(), prepared['manifest']['context'])
            conclusion = engine.context()['candidate_conclusions'][query['query_id']]['B_A']
            self.assertEqual(conclusion['decision'], 'not_select')
            reopened, _ = helper.make_engine(directory, tools=tools)
            self.assertEqual(reopened.context(), engine.context())
            self.assertEqual(reopened.state().usage(), engine.state().usage())

    def test_commit_blocks_fault_injected_menu_when_scope_still_missing(self):
        with TemporaryDirectory() as directory:
            helper, engine, _ = opened_pending(directory)
            original = action_contract.project
            def unsafe_projection(engine, context, query, compiled, **kwargs):
                value = context['passage_session']['review_evidence']
                return original(engine, context, query, compiled,
                    visible_keys=[r['request_key'] for r in value['read_requests']])
            with patch.object(action_contract, 'project', side_effect=unsafe_projection):
                prepared = engine.prepare()
            self.assertFalse(prepared['manifest']['review_evidence_visibility']['covered_keys'])
            action = choose(prepared, 'conclude_candidate', **helper.conclusion(prepared, decision='not_select'))
            engine.reply(prepared['request_id'], action)
            engine.execute_pending()
            self.assertFalse(engine.context().get('candidate_conclusions'))
            self.assertIn('Unread requested evidence', engine.context()['passage_session']['last_read_feedback'])

    def test_retry_proof_is_new_request_bound_and_old_failed_receipt_retained(self):
        engine, state, context, query, old = bound_fixture(lifecycle_fixture())
        old_id = old['request_id']
        failed = deepcopy(state.pending_action); failed['status'] = 'error'
        state.receipts[old_id] = failed
        new = deepcopy(old); new['request_id'] = 'offline-retry-request'
        new['review_evidence_visibility']['request_id'] = new['request_id']
        admission = deepcopy(state.requests[old_id])
        admission['request_id'] = new['request_id']
        admission['cm_manifest_sha256'] = fingerprint(new)
        state.requests[new['request_id']] = admission
        state.pending_action = {**failed, 'request_id': new['request_id'], 'status': 'success'}
        state.receipts[new['request_id']] = state.pending_action
        action_contract.validate_visibility(engine, state, context, query, new)
        with self.assertRaises(HarnessError):
            action_contract.validate_visibility(engine, state, context, query, old)
        self.assertEqual(state.receipts[old_id], failed)
        self.assertEqual(len(state.requests), 2)

    def test_positive_frozen_conclusion_keeps_original_identity_and_ref_checks(self):
        with TemporaryDirectory() as directory:
            _, engine, _, opened = packet_fixtures.PacketEngineTests().opened(directory)
            engine.action_contract_enabled = True
            engine.step({'action': 'request_identity_check',
                         'args': packet_fixtures.PacketEngineTests().roles(opened)})
            prepared = engine.prepare()
            self.assertIn('identity_packet', prepared['manifest']['context']['passage_session'])
            roles = prepared['payload']['m6']['identity_check']['roles']
            action = choose(prepared, 'conclude_candidate', decision='select',
                disposition='confirmed_identity', reason='Offline fixture retains the original identity checks.',
                bridge='Fixture identity comparison.', a_refs=roles['a_refs'],
                b_refs=roles['b_rule_refs'], identity_refs=roles['b_identity_refs'])
            engine.reply(prepared['request_id'], action)
            engine.execute_pending()
            query = query_review.active(engine._events(), prepared['manifest']['context'])
            final = engine.context()['candidate_conclusions'][query['query_id']]['B_A']
            self.assertEqual(final['decision'], 'select')


if __name__ == '__main__':
    unittest.main()
