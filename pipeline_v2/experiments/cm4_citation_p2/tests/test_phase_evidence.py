"""Phase tasks and literal navigation using actual corpus bytes, without legal gold."""
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import citation_contract, citation_navigation as nav
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import registry
from pipeline_v2.experiments.cm4_citation_probe.prompts import CITATION_V2
from pipeline_v2.experiments.cm4_citation_p2 import live
from .test_native import Controller as BaseController, fixtures

ROOT = Path(__file__).resolve().parents[4]
CASES = ROOT / 'data/task1_train_files_2026/cases'


class NavigationTests(unittest.TestCase):
    def test_phase_tasks_keep_decisions_only_in_review_and_final(self):
        for policy in ('full_coverage', 'model_controlled_v1'):
            profiles = registry(policy, citation_contract.VERSION, 'citation_v2')
            for phase, text in profiles['templates'].items():
                self.assertEqual(CITATION_V2 in text, phase in ('candidate_review', 'identity_only'), phase)
            close = profiles['templates']['candidate_list']
            self.assertIn('accepted_conclusion', close)
            self.assertIn('Missing excerpts', close)
            self.assertIn('Partial search closure is allowed', close)
            old = registry(policy, citation_contract.VERSION, 'citation_v1')
            self.assertTrue(old['templates']['candidate_list'].startswith(citation_contract.INSTRUCTIONS))

    def test_explicit_read_routes_and_retention_controls_have_same_schema(self):
        schema = nav.read_parameters({'type': 'object', 'properties': {
            'focus': {'type': 'string', 'minLength': 4},
            'ready': {'type': 'boolean'}}, 'required': ['focus'], 'additionalProperties': False})
        validator = Draft202012Validator(schema)
        for args in ({'focus': 'reply affidavit'}, {'paragraph_number': 17},
                     {'paragraph_number': 17, 'occurrence': 2, 'ready': False}):
            self.assertTrue(validator.is_valid(args), args)
        for args in ({}, {'paragraph_number': -1}, {'paragraph_number': 17, 'focus': 'reply affidavit'},
                     {'focus': 'reply affidavit', 'occurrence': 1}, {'paragraph_number': 17, 'occurrence': 0}):
            self.assertFalse(validator.is_valid(args), args)

    def test_repeated_literal_labels_require_occurrence_and_keep_utf8_offsets(self):
        # Structural fixture only: no invented legal authority or semantic label.
        raw = 'header\r\n[78]\r\né\r\n[78]\r\nβ\r\n[1000]\r\nz'.encode()
        result = nav.resolve(raw, 78)
        self.assertEqual(result['status'], 'ambiguous_marker')
        first, second = nav.resolve(raw, 78, 1), nav.resolve(raw, 78, 2)
        self.assertNotEqual(first['span_bytes'], second['span_bytes'])
        self.assertIn('β', raw[slice(*second['span_bytes'])].decode())
        self.assertEqual(nav.resolve(raw, 1000)['status'], 'literal_target')
        self.assertEqual(nav.resolve(raw, 78, 3)['status'], 'occurrence_not_found')
        for number, occurrence in ((True, None), (1, True), (-1, None)):
            with self.assertRaises(HarnessError): nav.resolve(raw, number, occurrence)

    @unittest.skipUnless(CASES.exists(), 'Real sources unavailable')
    def test_real_Q39_missing_marker_and_Q56_exact_marker_are_structural_only(self):
        short = (CASES / '008851.txt').read_bytes()
        index = nav.structure(short)
        self.assertEqual(index['literal_labels'], [1, 2, 3, 4, 5, 6])
        self.assertEqual(nav.resolve(short, 7)['status'], 'marker_not_found')
        self.assertNotIn('citation_relation', index)
        raw = (CASES / '024069.txt').read_bytes()
        target = nav.resolve(raw, 17)
        self.assertEqual(target['span_bytes'], [7960, 8147])
        text = raw[slice(*target['span_bytes'])].decode()
        self.assertIn('expert evidence on photorefractive keratectomy', text)
        self.assertTrue(text.startswith('[17]'))

    @unittest.skipUnless(CASES.exists(), 'Real sources unavailable')
    def test_real_A_context_reaches_Q49_attribution_and_Q52_order_context(self):
        raw = (CASES / '021095.txt').read_bytes()
        spans = [[35751, 36035], [36244, 36258]]
        before = deepcopy(spans)
        context = nav.nearby_context(raw, spans)
        self.assertEqual(spans, before)
        self.assertTrue(any('per Dube, J., at para. 9' in raw[slice(*span)].decode() for span in context))
        other = nav.nearby_context(raw, [[38039, 38157]])
        self.assertTrue(any(lo <= 38039 and hi >= 38157 for lo, hi in other))
        self.assertGreater(sum(hi-lo for lo, hi in other), 118)

    def test_helper_is_covered_by_native_code_binding(self):
        from pipeline_v2.experiments.context_manager_v2.engine import code_binding
        key = 'pipeline_v2/experiments/context_manager_v2/citation_navigation.py'
        self.assertEqual(code_binding()[key], sha256((ROOT / key).read_bytes()).hexdigest())


class ReadController(BaseController):
    """Script actions exercise routes, never assert correct legal decisions."""
    instances = []

    def _choose(self, body, schema):
        self.read_started = getattr(self, 'read_started', set())
        m6 = body.get('m6', {})
        ctx = m6.get('cm_context', {})
        case = ctx.get('candidate_id')
        available = {tool['name'] for tool in body.get('available_tools', [])}
        if ctx.get('mode') == 'assessment' and case:
            if m6.get('requested_evidence'):
                options = m6['reading_options']
                ref = next((ref for ref, value in options.items() if value['kind'] == 'extra_continuation'), None)
                if ref:
                    return {'action': 'continue_raw_evidence', 'args': {'context_ref': ref}}
            if case not in self.read_started and 'read_case_passages' in available:
                if case in ('008851.txt', '024069.txt'):
                    self.read_started.add(case)
                    return {'action': 'read_case_passages', 'args': {
                        'paragraph_number': 7 if case == '008851.txt' else 17}}
                if case in ('087624.txt', '038636.txt'):
                    near = next(row for row in m6['query_source_regions'] if row.get('near_original_scope'))
                    self.read_started.add(case)
                    return {'action': 'read_query_citation_context', 'args': {'target_ref': near['target_ref']}}
        return super()._choose(body, schema)


@unittest.skipUnless(fixtures.HAS_INPUT, 'Frozen corpus/retrieval unavailable')
class NativeNavigationTests(unittest.TestCase):
    def test_literal_read_survives_restart_and_preview_does_not_satisfy_receipt(self):
        from pipeline_v2.experiments.context_manager_v2 import evidence_packet
        with TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary) / 'p2'
            with patch.object(live, 'ModalQwenTransport', BaseController):
                live.prepare(ROOT, directory)
                plan, snapshot = live.load_prepared(directory)
                # Local fixture visits an approved frozen job first; no source or permit is invented.
                snapshot = deepcopy(snapshot)
                snapshot['jobs'].sort(key=lambda j: j['selected'][0]['case_id'] != '024069.txt')
                # A separate local session avoids the original prepared Q21 import.
                read_session = directory / 'read-restart'
                with live.runtime(ROOT, read_session, snapshot, plan) as (engine, _):
                    prepared = engine.prepare(admit=False)
                    ref = next(ref for ref, target in prepared['manifest']['handles'].items()
                               if target.get('kind') == 'candidate' and target['case_id'] == '024069.txt')
                    engine.step({'action': 'open_candidate_passages', 'args': {'candidate_ref': ref}})
                    engine.step({'action': 'read_case_passages', 'args': {'paragraph_number': 17}})
                    saved = engine.context()
                    draft = saved['passage_session']['review_evidence']
                    self.assertTrue(any(r['status'] == 'pending' and r['requested_span'] == [7960, 8147]
                                        for r in draft['read_requests']))
                    with self.assertRaises(HarnessError): evidence_packet.require_ready(draft)
                    preview = engine.prepare(admit=False)
                    self.assertEqual(engine.context(), saved)
                    row = next(row for row in preview['payload']['excerpts']
                               if row['case_id'] == '024069.txt' and row['span_bytes'] == [7960, 8147])
                    canonical_ref = preview['manifest']['wire_aliases'].get(row['ref'], row['ref'])
                    self.assertEqual(len(canonical_ref), 64)
                    self.assertNotIn(canonical_ref, engine.state().delivered)
                with live.runtime(ROOT, read_session, snapshot, plan) as (engine, _):
                    self.assertEqual(engine.context(), saved)
                    engine.prepare(admit=False)
                    self.assertNotIn(canonical_ref, engine.state().delivered)
                    # This local scripted receipt receives B[17] before executing the next action.
                    engine.step({'action': 'return_to_candidates', 'args': {'reason': 'Preserve this pending review.'}})
                    self.assertIn(canonical_ref, engine.state().delivered)
                    self.assertFalse(engine.context().get('citation_edges'))
                    saved_position = next(iter(engine.context()['passage_positions'].values()))['024069.txt']
                    self.assertTrue(all(r['status'] == 'received' for r in saved_position['review_evidence']['read_requests']))

    def test_actual_sources_read_receipts_closure_summaries_and_idempotent_resume(self):
        ReadController.instances.clear()
        with TemporaryDirectory(dir=ROOT) as temporary:
            directory = Path(temporary) / 'p2'
            with patch.object(live, 'ModalQwenTransport', ReadController), redirect_stdout(io.StringIO()):
                live.prepare(ROOT, directory)
                result = live.run(directory)
                count = sum(len(controller.calls) for controller in ReadController.instances)
                self.assertEqual(live.run(directory), result)
                self.assertEqual(sum(len(controller.calls) for controller in ReadController.instances), count)
            self.assertTrue(result['scope']['experiment_review_complete'])
            self.assertFalse(result['native_case_complete'])
            self.assertIsNone(result['native_final'])
            calls = [call for c in ReadController.instances for call in c.calls if 'schema' in call]
            actions = [call['action'] for call in calls]
            self.assertIn({'action': 'read_case_passages', 'args': {'paragraph_number': 17}}, actions)
            self.assertIn({'action': 'read_case_passages', 'args': {'paragraph_number': 7}}, actions)
            bodies = [call['body'] for call in calls]
            para17_rows = [r for body in bodies for r in body['excerpts']
                           if r['case_id'] == '024069.txt' and r['span_bytes'] == [7960, 8147]]
            self.assertTrue(para17_rows)
            for row in para17_rows:
                raw = (CASES / row['case_id']).read_bytes()
                self.assertEqual(row['text'].encode(), raw[slice(*row['span_bytes'])])
            feedback = [b['m6'].get('within_case_search', {}) for b in bodies]
            self.assertTrue(any(f.get('status') == 'marker_not_found' and f.get('raw_delivered') is False for f in feedback))
            cards = [card for body in bodies for card in body['m6'].get('cm_page', {}).get('candidates', [])]
            self.assertTrue(any(card.get('accepted_conclusion') is None and not card['review_complete'] for card in cards))
            accepted = [card['accepted_conclusion'] for card in cards if card.get('accepted_conclusion')]
            self.assertEqual({c['citation_relation'] for c in accepted}, {'cites_B', 'cites_other', 'unresolved'})
            self.assertTrue(all(c['reason'] and c['hypothesis_id'] for c in accepted))
            q38 = [card for card in cards if card['case_id'] == '020605.txt' and card.get('accepted_conclusion')]
            self.assertTrue(q38)
            self.assertTrue(all(card['selected'] and card['accepted_conclusion']['citation_relation'] == 'cites_B' for card in q38))
            for call in calls:
                if call['body']['m6'].get('cm_context', {}).get('mode') == 'assessment':
                    tool = next(t for t in call['body']['available_tools'] if t['name'] == 'read_case_passages')
                    branch = next(b for b in call['schema']['anyOf'] if b['properties']['action']['const'] == 'read_case_passages')
                    # The prompt projection intentionally factors retention controls;
                    # compare the two read routes, not factored optional descriptors.
                    self.assertIn('paragraph_number', tool['parameters']['properties'])
                    self.assertEqual([b['required'] for b in tool['parameters']['anyOf']],
                                     [b['required'] for b in branch['properties']['args']['anyOf']])


if __name__ == '__main__': unittest.main()
