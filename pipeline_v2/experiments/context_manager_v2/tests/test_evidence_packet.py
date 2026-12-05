"""Independent packet invariants: retention, received coverage and exact fitting."""
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from jsonschema import Draft202012Validator

from pipeline_v2.agent_harness import Budget, SourceExcerpt
from pipeline_v2.agent_harness.contracts import HarnessError, encode, fingerprint
from pipeline_v2.agent_harness.evidence import source_record
from pipeline_v2.experiments.context_manager_v2 import evidence_packet as packet
from pipeline_v2.experiments.context_manager_v2 import query_review
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.evidence import EvidenceStore
from pipeline_v2.experiments.context_manager_v2.model_view import restore_action
from pipeline_v2.experiments.context_manager_v2.payload_planning import CompileMemo
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import PromptBudgetExceeded
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures


def fixture():
    raw = {'A': b'A introducing a quotation and its citation.\r\n',
           'B': 'é\r\nIdentity.\r\nQuoted rule and attribution.\r\n'.encode('utf-8')}
    engine = SimpleNamespace(store=EvidenceStore(raw.__getitem__),
        harness=SimpleNamespace(identity=SimpleNamespace(query_id='A', query_source_hash=sha256(raw['A']).hexdigest())))
    query = {'query_id': 'query-1', 'need_id': 'need-1',
             'hits': [{'case_id': 'B', 'source_hash': sha256(raw['B']).hexdigest(), 'span_bytes': [4, 13]}]}
    def record(case, span, provenance=None):
        text = raw[case][span[0]:span[1]]
        return source_record(SourceExcerpt(case, sha256(raw[case]).hexdigest(), tuple(span),
            text.decode('utf-8'), sha256(text).hexdigest(), provenance=provenance or {'source_label': 'literal'}), overlay=True)
    return engine, query, raw, record


class PacketUnitTests(unittest.TestCase):
    def test_incremental_received_union_randomized_and_repeated_spans(self):
        import random
        rng = random.Random(613)
        runtime = RuntimeSnapshot(None)
        covered = set()
        key = ('B', 'source-hash')
        for _ in range(300):
            left = rng.randrange(0, 150)
            right = rng.randrange(left + 1, 180)
            runtime._add_received_span(key, [left, right])
            covered.update(range(left, right))
            actual = {i for a, b in runtime.received_coverage[key] for i in range(a, b)}
            self.assertEqual(actual, covered)
        for _ in range(10000):
            runtime._add_received_span(key, [20, 30])
        self.assertEqual(runtime.received_coverage[key], [[min(covered), max(covered) + 1]])

    def test_readiness_coverage_is_read_once_per_source(self):
        engine, query, _, _ = fixture()
        value = packet.draft(engine, {}, query, 'B')
        for index in range(8):
            packet.add_request(value, {'case_id': 'B', 'source_hash': 'digest',
                                      'span_bytes': [index, index + 1]}, 'b_rule_refs')
        calls = []
        packet.refresh(value, lambda *key: calls.append(key) or [[0, 10]])
        self.assertEqual(len(calls), 1)
        self.assertTrue(all(r['status'] == 'received' for r in value['read_requests']))

    def test_overlap_containment_multirole_and_gap_preserve_exact_raw(self):
        engine, _, raw, record = fixture()
        a = record('A', [0, 10])
        b1, b2, b3 = record('B', [0, 4]), record('B', [2, 13]), record('B', [14, len(raw['B'])])
        records = {row['ref']: row for row in (a, b1, b2, b3)}
        before = deepcopy(records)
        roles = {'a_refs': [a['ref']], 'b_identity_refs': [b1['ref'], b2['ref']],
                 'b_rule_refs': [b2['ref'], b3['ref']]}
        rows, mapped, lineage = packet.assemble(engine, roles, records)
        spans = [list(row['span_bytes']) for row in rows if row['case_id'] == 'B']
        self.assertEqual(spans, [[0, 13], [14, len(raw['B'])]])
        self.assertEqual(records, before)
        self.assertEqual(mapped['b_identity_refs'], [mapped['b_rule_refs'][0]])
        self.assertEqual(sum(len(row['text'].encode()) for row in rows if row['case_id'] == 'B'), len(raw['B']) - 1)
        self.assertEqual(set(ref for item in lineage for ref in item['original_refs']), set(records))
        for row in rows:
            engine.store.verify(row)

    def test_identical_text_at_different_offsets_or_sources_not_deduplicated(self):
        engine, _, raw, record = fixture()
        raw['A'] = b'same -- same'; raw['B'] = b'same'
        a1, a2, b = record('A', [0, 4]), record('A', [8, 12]), record('B', [0, 4])
        roles = {'a_refs': [a1['ref'], a2['ref']], 'b_identity_refs': [b['ref']], 'b_rule_refs': [b['ref']]}
        rows, _, _ = packet.assemble(engine, roles, {r['ref']: r for r in (a1, a2, b)})
        self.assertEqual(len(rows), 3)

    def test_derived_packet_roundtrip_detects_provenance_tamper(self):
        engine, query, _, record = fixture()
        a, b1, b2 = record('A', [0, 10]), record('B', [0, 4]), record('B', [2, 13])
        records = {row['ref']: row for row in (a, b1, b2)}
        value = packet.draft(engine, {}, query, 'B')
        value['roles'] = {'a_refs': [a['ref']], 'b_identity_refs': [b1['ref']], 'b_rule_refs': [b2['ref']]}
        frozen, expected = packet.packet(engine, query, 'B', value, records)
        self.assertNotIn('rows', frozen)
        rows = packet.rows_for_packet(engine, SimpleNamespace(catalog=records), query, {'candidate_id': 'B'}, frozen)
        self.assertEqual(rows, expected)
        broken = deepcopy(records)
        broken[b1['ref']]['provenance']['source_label'] = 'changed provenance'
        with self.assertRaises(HarnessError):
            packet.rows_for_packet(engine, SimpleNamespace(catalog=broken), query, {'candidate_id': 'B'}, frozen)

    def test_ref_caps_stable_dedup_and_failed_replace_does_not_mutate(self):
        engine, query, raw, record = fixture()
        a = record('A', [0, 10]); b = record('B', [0, 4])
        records = {r['ref']: r for r in (a, b)}
        draft = packet.draft(engine, {}, query, 'B')
        roles = {'a_refs': [a['ref'], a['ref']], 'b_identity_refs': [b['ref']], 'b_rule_refs': [b['ref']]}
        allowed = {role: list(records) for role in packet.ROLES}
        selected = packet.replace(draft, roles, records, records, set(records), allowed)
        self.assertEqual(len(packet.selected_refs(selected)), 2)
        self.assertEqual(selected['roles']['a_refs'], [a['ref']])
        self.assertEqual(draft['roles']['a_refs'], [])
        bad = {**roles, 'b_rule_refs': ['unreceived-ref']}
        original = deepcopy(selected)
        with self.assertRaises(HarnessError):
            packet.replace(selected, bad, records, records, set(records), allowed)
        self.assertEqual(selected, original)

    def test_role_and_total_caps_reject_without_dropping_existing_refs(self):
        engine, query, _, record = fixture()
        aa = [record('A', [i, i + 1]) for i in range(8)]
        bb = [record('B', [i, i + 1]) for i in range(4, 14)]
        records = {r['ref']: r for r in aa + bb}
        value = packet.draft(engine, {}, query, 'B')
        allowed = {role: list(records) for role in packet.ROLES}
        for roles in (
            {'a_refs': [], 'b_identity_refs': [], 'b_rule_refs': [r['ref'] for r in bb[:9]]},
            {'a_refs': [r['ref'] for r in aa], 'b_identity_refs': [r['ref'] for r in bb[:8]],
             'b_rule_refs': [bb[8]['ref']]},
        ):
            with self.assertRaises(HarnessError):
                packet.replace(value, roles, records, records, set(records), allowed)
            self.assertFalse(packet.selected_refs(value))

    def test_wrong_source_binding_rejected(self):
        engine, query, _, _ = fixture()
        value = packet.draft(engine, {}, query, 'B')
        value['binding']['query_id'] = 'another-query'
        with self.assertRaises(HarnessError):
            packet.draft(engine, {'review_evidence': value}, query, 'B')

    def test_pending_partial_receipt_release_and_bounded_repeated_reads(self):
        engine, query, _, _ = fixture()
        value = packet.draft(engine, {}, query, 'B')
        target = {'case_id': 'B', 'source_hash': query['hits'][0]['source_hash'],
                  'span_bytes': [0, 4], 'requested_span': [0, 13]}
        packet.add_request(value, target, 'b_rule_refs')
        packet.refresh(value, lambda *_: [[0, 4]])
        with self.assertRaises(HarnessError):
            packet.require_ready(value)
        packet.refresh(value, lambda *_: [[0, 4], [4, 13]])
        packet.require_ready(value)
        self.assertEqual(value['model_readiness']['status'], 'ready')
        for index in range(20):
            packet.add_request(value, {**target, 'requested_span': [index, index + 2]}, 'b_rule_refs')
            key = value['read_requests'][-1]['request_key']
            packet.release(value, [{'request_key': key, 'reason': 'Changed selected evidence.'}])
            self.assertLessEqual(len(value['read_requests']), packet.MAX_READ_REQUESTS)
        self.assertNotIn('model_readiness', value)
        self.assertLess(len(encode(value)), 2000)

    def test_active_read_cap_rejects_without_eviction(self):
        engine, query, _, _ = fixture()
        value = packet.draft(engine, {}, query, 'B')
        for index in range(packet.MAX_READ_REQUESTS):
            packet.add_request(value, {'case_id': 'B', 'source_hash': 'hash', 'span_bytes': [index, index + 1]}, 'b_rule_refs')
        before = deepcopy(value)
        with self.assertRaises(HarnessError):
            packet.add_request(value, {'case_id': 'B', 'source_hash': 'hash', 'span_bytes': [99, 100]}, 'b_rule_refs')
        self.assertEqual(value, before)


class PacketEngineTests(unittest.TestCase):
    def opened(self, directory):
        helper = fixtures.PassageReviewTests()
        engine, tools = helper.make_engine(directory)
        helper.start(engine)
        engine.identity_check_enabled = True
        opened, _ = helper.survey_then_open(engine, 'B_A')
        return helper, engine, tools, opened

    def roles(self, prepared):
        branch = next(b for b in prepared['manifest']['schema']['anyOf']
                      if b['properties']['action']['const'] == 'request_identity_check')
        fields = branch['properties']['args']['properties']
        return {role: [fields[role]['items']['enum'][0]] for role in packet.ROLES}

    def test_optional_retain_on_navigation_and_resume_draft_has_no_text(self):
        with TemporaryDirectory() as directory:
            helper, engine, tools, opened = self.opened(directory)
            action = choose(opened, 'return_to_candidates', reason='Read another candidate first.')
            self.assertTrue(Draft202012Validator(opened['manifest']['schema']).is_valid(action))
            roles = self.roles(opened)
            action['args']['retain_evidence'] = roles
            expected = restore_action(action, opened['manifest']['wire_aliases'])['args']['retain_evidence']
            engine.step(action)
            query = query_review.active(engine._events(), engine.context())
            saved = engine.context()['passage_positions'][query['query_id']]['B_A']['review_evidence']
            self.assertEqual(saved['roles'], expected)
            self.assertNotIn('text', encode(saved).decode())
            resumed, _ = helper.make_engine(directory, tools=tools)
            resumed.identity_check_enabled = True
            helper.survey_then_open(resumed, 'B_A')
            context = resumed.context()
            self.assertEqual(context['passage_session']['review_evidence']['roles'], expected)
            self.assertNotIn('B_A', context.get('passage_positions', {}).get(query['query_id'], {}))

    def test_freeze_dedups_raw_and_final_has_only_conclusion(self):
        with TemporaryDirectory() as directory:
            _, engine, _, opened = self.opened(directory)
            engine.step({'action': 'request_identity_check', 'args': self.roles(opened)})
            frozen = engine.context()['passage_session']['identity_packet']
            self.assertNotIn('rows', frozen)
            prepared = engine.prepare(admit=False)
            self.assertEqual([t['name'] for t in prepared['payload']['available_tools']], ['conclude_candidate'])
            groups = {}
            for row in prepared['manifest']['excerpts']:
                spans = groups.setdefault((row['case_id'], row['source_hash']), [])
                for left, right in spans:
                    self.assertFalse(max(left, row['span_bytes'][0]) < min(right, row['span_bytes'][1]))
                spans.append(row['span_bytes'])

    def test_prepare_is_pure_and_retain_failed_validation_is_atomic(self):
        with TemporaryDirectory() as directory:
            _, engine, _, opened = self.opened(directory)
            context, seq = deepcopy(engine.context()), engine._runtime.last_seq
            first, second = engine.prepare(admit=False), engine.prepare(admit=False)
            self.assertEqual(first['payload'], second['payload'])
            self.assertEqual(engine.context(), context)
            self.assertEqual(engine._runtime.last_seq, seq)
            roles = self.roles(opened)
            roles['b_identity_refs'] = roles['a_refs']
            engine.step(lambda p: choose(p, 'return_to_candidates', reason='Invalid role should not leave.', retain_evidence=roles))
            self.assertEqual(engine.context()['passage_session']['candidate_id'], 'B_A')
            self.assertFalse(engine.context().get('passage_positions'))

    def test_pending_read_blocks_freeze_and_direct_insufficient_negative(self):
        with TemporaryDirectory() as directory:
            _, engine, _, opened = self.opened(directory)
            engine.step(lambda p: choose(p, 'read_passage_attribution', retain_evidence=self.roles(p)))
            current = engine.prepare(admit=False)
            engine.step({'action': 'request_identity_check', 'args': self.roles(current)})
            self.assertNotIn('identity_packet', engine.context()['passage_session'])
            feedback = engine.prepare(admit=False)['payload']['last_action_feedback']
            self.assertIn('Unread requested evidence', encode(feedback).decode())
            engine.step(lambda p: choose(p, 'conclude_candidate', decision='not_select',
                disposition='insufficient_identity', reason='There is not enough identity evidence.',
                a_refs=[], b_refs=[], identity_refs=[]))
            self.assertFalse(engine.context().get('candidate_conclusions'))

    def test_empty_identity_menu_has_no_empty_enum_and_allows_only_empty_array(self):
        with TemporaryDirectory() as directory:
            _, engine, _, _ = self.opened(directory)
            engine.step(lambda p: choose(p, 'read_passage_attribution', retain_evidence=self.roles(p)))
            prepared = engine.prepare(admit=False)
            branch = next(b for b in prepared['manifest']['schema']['anyOf']
                          if b['properties']['action']['const'] == 'conclude_candidate')
            props = branch['properties']['args']['properties']
            field = props['identity_refs']
            self.assertEqual(field['maxItems'], 0)
            self.assertNotIn('enum', field['items'])
            validator = Draft202012Validator(field)
            self.assertTrue(validator.is_valid([]))
            self.assertFalse(validator.is_valid(['invented']))
            self.assertEqual(props['disposition']['enum'], ['insufficient_identity'])

    def phase_policy(self):
        def prepare(payload, schema, max_payload_tokens):
            tokens = 9000 if payload['m6']['cm_context']['mode'] == 'identity_check' else 200
            if tokens > max_payload_tokens:
                raise PromptBudgetExceeded('Synthetic final instructions exceed the cap')
            return payload, tokens, {'input_tokens': tokens}
        return SimpleNamespace(fingerprint='phase-budget-wiring-only', prepare=prepare,
                               transport=SimpleNamespace(max_context_tokens=10000))

    def test_unfit_initial_freeze_keeps_new_selection_as_draft(self):
        with TemporaryDirectory() as directory:
            _, engine, _, opened = self.opened(directory)
            roles = self.roles(opened)
            expected = restore_action({'action': 'request_identity_check', 'args': roles},
                                      opened['manifest']['wire_aliases'])['args']
            engine.input_policy = self.phase_policy()
            engine.step({'action': 'request_identity_check', 'args': roles})
            local = engine.context()['passage_session']
            self.assertNotIn('identity_packet', local)
            self.assertEqual(local['review_evidence']['roles'], expected)
            self.assertIn('packet_unfit', encode(local).decode())
            self.assertFalse(engine.context().get('candidate_conclusions'))

    def test_frozen_overflow_preview_pure_admission_thaw_is_durable_and_actionable(self):
        with TemporaryDirectory() as directory:
            helper, engine, tools, opened = self.opened(directory)
            engine.step({'action': 'request_identity_check', 'args': self.roles(opened)})
            frozen = deepcopy(engine.context())
            engine.input_policy = self.phase_policy()
            preview = engine.prepare(admit=False)
            self.assertEqual(engine.context(), frozen)
            self.assertEqual(preview['payload']['m6']['cm_context']['mode'], 'assessment')
            admitted = engine.prepare()
            after = deepcopy(engine.context())
            self.assertNotIn('identity_packet', after['passage_session'])
            self.assertEqual(after['passage_session']['review_evidence']['roles'],
                             frozen['passage_session']['review_evidence']['roles'])
            admission = engine._runtime.events[-1]
            self.assertEqual(admission['kind'], 'request_admitted')
            self.assertIn('cm_review_packet_reset', admission)
            resumed, _ = helper.make_engine(directory, tools=tools)
            resumed.identity_check_enabled = True
            self.assertEqual(resumed.context(), after)
            resumed.reply(admitted['request_id'], choose(admitted, 'return_to_candidates', reason='Prepare a smaller packet.'))
            resumed.execute_pending()
            self.assertIsNone(resumed.context().get('candidate_id'))

    def test_direct_different_decision_cannot_use_a_as_identity(self):
        with TemporaryDirectory() as directory:
            _, engine, _, opened = self.opened(directory)
            roles = self.roles(opened)
            invalid = {'action': 'conclude_candidate', 'args': {'decision': 'not_select',
                'disposition': 'different_decision', 'reason': 'Wrong-side evidence must not certify identity.',
                'a_refs': roles['a_refs'], 'b_refs': roles['b_rule_refs'], 'identity_refs': roles['a_refs']}}
            self.assertFalse(Draft202012Validator(opened['manifest']['schema']).is_valid(invalid))
            engine.step(invalid)
            self.assertFalse(engine.context().get('candidate_conclusions'))

    def test_admission_and_unknown_do_not_increase_received_union(self):
        with TemporaryDirectory() as directory:
            _, engine, _, _ = self.opened(directory)
            before = deepcopy(engine._runtime.received_coverage)
            prepared = engine.prepare()
            self.assertEqual(engine._runtime.received_coverage, before)
            engine.reply(prepared['request_id'], status='unknown')
            self.assertEqual(engine._runtime.received_coverage, before)

    def test_five_supplemental_refs_survive_leave_restart_and_freeze(self):
        with TemporaryDirectory() as directory:
            helper, engine, tools, opened = self.opened(directory)
            chosen = self.roles(opened)
            spans = [[6000 + i * 1000, 6100 + i * 1000] for i in range(5)]
            original_refs = []
            for index, span in enumerate(spans):
                helper.search_hits(engine, tools, [span])
                engine.step(lambda p, index=index: choose(p, 'read_case_passages',
                    focus=f'notice fairness {index}', retain_evidence=chosen))
                current = engine.prepare(admit=False)
                row = next(r for r in current['payload']['excerpts']
                           if r['case_id'] == 'B_A' and list(r['span_bytes']) == span)
                original_refs.append(current['manifest']['wire_aliases'].get(row['ref'], row['ref']))
                chosen = deepcopy(current['payload']['m6']['retained_evidence'])
                chosen['b_rule_refs'].append(row['ref'])
            engine.step(lambda p: choose(p, 'return_to_candidates',
                reason='Keep all selected attribution evidence.', retain_evidence=chosen))
            resumed, _ = helper.make_engine(directory, tools=tools)
            resumed.identity_check_enabled = True
            reopened, _ = helper.survey_then_open(resumed, 'B_A')
            roles = reopened['payload']['m6']['retained_evidence']
            resumed.step({'action': 'request_identity_check', 'args': roles})
            frozen = resumed.context()['passage_session']['identity_packet']
            self.assertTrue(set(original_refs) <= set(frozen['selected']['b_rule_refs']))
            final = resumed.prepare(admit=False)
            actual = [list(r['span_bytes']) for r in final['manifest']['excerpts'] if r['case_id'] == 'B_A']
            self.assertTrue(all(span in actual for span in spans))

    def test_new_union_ref_is_not_received_until_final_response(self):
        with TemporaryDirectory() as directory:
            helper, engine, tools, opened = self.opened(directory)
            selected = self.roles(opened)
            helper.search_hits(engine, tools, [[6000, 6600]])
            engine.step(lambda p: choose(p, 'read_case_passages', focus='first selected source', retain_evidence=selected))
            first = engine.prepare(admit=False)
            selected = deepcopy(first['payload']['m6']['retained_evidence'])
            ref = next(r['ref'] for r in first['payload']['excerpts']
                       if r['case_id'] == 'B_A' and list(r['span_bytes']) == [6000, 6600])
            selected['b_rule_refs'] = [ref]
            helper.search_hits(engine, tools, [[6400, 7000]])
            engine.step(lambda p: choose(p, 'read_case_passages', focus='second selected source', retain_evidence=selected))
            second = engine.prepare(admit=False)
            selected = deepcopy(second['payload']['m6']['retained_evidence'])
            ref = next(r['ref'] for r in second['payload']['excerpts']
                       if r['case_id'] == 'B_A' and list(r['span_bytes']) == [6600, 7000])
            selected['b_rule_refs'].append(ref)
            engine.step({'action': 'request_identity_check', 'args': selected})
            frozen = engine.context()['passage_session']['identity_packet']
            view = next(r for r in frozen['display'] if r['span_bytes'] == [6000, 7000])
            self.assertNotIn(view['ref'], engine._runtime.state.delivered)
            admitted = engine.prepare()
            self.assertNotIn(view['ref'], engine._runtime.state.delivered)
            roles = admitted['payload']['m6']['identity_check']['roles']
            action = choose(admitted, 'conclude_candidate', decision='select', disposition='confirmed_identity',
                reason='Scripted host test of a received union ref.', bridge='Fixture identity comparison.',
                a_refs=roles['a_refs'], b_refs=roles['b_rule_refs'], identity_refs=roles['b_identity_refs'])
            engine.reply(admitted['request_id'], action)
            self.assertIn(view['ref'], engine._runtime.state.delivered)
            engine.execute_pending()
            final = next(iter(engine.context()['candidate_conclusions'].values()))['B_A']
            self.assertEqual(final['decision'], 'select')

    def test_real_source_examples_preserve_union_hashes_and_original_provenance(self):
        from pathlib import Path
        import json
        root = Path('pipeline_v2/reviews/cm4_decision_diagnostic_20261126')
        if not root.is_dir():
            self.skipTest('Requires sealed local source diagnostic fixtures')
        for name in ('Q22_032817', 'Q49_087624', 'Q47_018712'):
            with self.subTest(name=name):
                case = json.loads((root / 'cases' / name / 'case.json').read_text('utf-8'))
                supplemental = json.loads((root / 'cases' / name / 'offline_supplemental_evidence.json').read_text('utf-8'))
                original_rows = case['model_delivered_source_excerpts']
                rows = deepcopy(original_rows)
                for row in supplemental:
                    raw = (root / 'sources' / row['case_id']).read_bytes()
                    left, right = row['span_bytes']
                    self.assertEqual(sha256(raw).hexdigest(), row['source_hash'])
                    self.assertEqual(sha256(raw[left:right]).hexdigest(), row['text_sha256'])
                    rows.append(source_record(SourceExcerpt(row['case_id'], row['source_hash'], (left, right),
                        row['text'], row['text_sha256'], provenance={'source_label': 'new offline fixture; not historical delivery'}), overlay=True))
                selected = {r['ref']: r for r in rows}
                qcase, bcase = '021095.txt', case['candidate_id']
                roles = {'a_refs': [r['ref'] for r in rows if r['case_id'] == qcase],
                         'b_identity_refs': [r['ref'] for r in rows if r['case_id'] == bcase and r['span_bytes'][0] == 0],
                         'b_rule_refs': [r['ref'] for r in rows if r['case_id'] == bcase and r['span_bytes'][0] > 0]}
                stub = SimpleNamespace(store=EvidenceStore(lambda c: (root / 'sources' / c).read_bytes()))
                rendered, mapped, lineage = packet.assemble(stub, roles, selected)
                for side in (qcase, bcase):
                    expected = {i for ref in packet.selected_refs({'roles': roles}) if selected[ref]['case_id'] == side
                                for i in range(*selected[ref]['span_bytes'])}
                    displayed = [i for r in rendered if r['case_id'] == side for i in range(*r['span_bytes'])]
                    self.assertEqual(set(displayed), expected)
                    self.assertEqual(len(displayed), len(expected))
                self.assertEqual(original_rows, case['model_delivered_source_excerpts'])


class ExactFitWiringTests(unittest.TestCase):
    def test_real_pinned_final_request_token_boundary_and_frozen_binding(self):
        from pathlib import Path
        from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy, registry
        assets = Path('cache/tokenizers/qwen36_27b_fp8')
        if not (assets / 'tokenizer.json').is_file():
            self.skipTest('Requires pinned local tokenizer assets')
        with TemporaryDirectory() as directory:
            helper = PacketEngineTests()
            _, engine, _, opened = helper.opened(directory)
            engine.step({'action': 'request_identity_check', 'args': helper.roles(opened)})
            transport = ModalQwenTransport(assets, remote_factory=lambda: self.fail('No remote permitted'))
            engine.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v1',
                instruction_profile='phase_instructions_v1', frozen_registry=registry('model_controlled_v1'),
                survey_completion_policy='model_controlled_v1')
            engine.counter_binding = fingerprint([transport.tokenizer_fingerprint, transport.prompt_fingerprint])
            state, context = engine._state(), engine.context()
            query = query_review.active(engine._events(), context)
            frozen = context['passage_session']['identity_packet']
            rendered, schema, _, exact, spec = engine._fit_review_packet(state, context, query, frozen)
            self.assertEqual(spec['profile_id'], 'identity_only')
            self.assertEqual(transport.verify_frozen_request(encode(rendered), schema, spec)[1], exact)
            for cap in (exact + 1, exact):
                engine.harness.budget = replace(engine.harness.budget, max_payload_tokens=cap)
                self.assertEqual(engine._fit_review_packet(state, context, query, frozen)[3], exact)
            engine.harness.budget = replace(engine.harness.budget, max_payload_tokens=exact - 1)
            with self.assertRaises(PromptBudgetExceeded):
                engine._fit_review_packet(state, context, query, frozen)

    def engine(self, tokens=100):
        calls = []
        def prepare(payload, schema, max_payload_tokens):
            calls.append((deepcopy(payload), deepcopy(schema)))
            if tokens > max_payload_tokens:
                raise HarnessError('rendered prompt too large')
            return payload, tokens, {'input_tokens': tokens}
        engine = Engine.__new__(Engine)
        engine.harness = SimpleNamespace(budget=Budget(99999, 99999, 99999, 100, 10, None, 0))
        engine.counter_binding = 'test-counter'
        engine.input_policy = SimpleNamespace(fingerprint='test-profile', prepare=prepare,
                                              transport=SimpleNamespace(max_context_tokens=110))
        engine._compile_memo = CompileMemo()
        payload = {'max_output_tokens': 10, 'excerpts': [], 'm6': {}, 'available_tools': []}
        return engine, payload, calls

    def test_exact_boundary_and_operation_cache(self):
        engine, payload, calls = self.engine()
        schema = {'type': 'object'}
        self.assertEqual(engine._fit_review_payload(payload, schema)[3], 100)
        engine._fit_review_payload(payload, schema)
        self.assertEqual(len(calls), 1)
        engine._fit_review_payload({**payload, 'last_action_feedback': {'repair': 'new'}}, schema)
        self.assertEqual(len(calls), 2)
        engine.harness.budget = replace(engine.harness.budget, max_output_tokens=11)
        with self.assertRaises(HarnessError):
            engine._fit_review_payload(payload, schema)

    def test_render_overflow_rejected_not_canonical_body_fit(self):
        engine, payload, calls = self.engine(tokens=101)
        with self.assertRaises(HarnessError):
            engine._fit_review_payload(payload, {'type': 'object'})
        self.assertEqual(len(calls), 1)


if __name__ == '__main__':
    unittest.main()
