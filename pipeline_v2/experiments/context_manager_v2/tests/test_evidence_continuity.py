"""Offline regression tests for opt-in paired source evidence continuity."""
from copy import deepcopy
from functools import partial
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import evidence_continuity, passage_review
from pipeline_v2.experiments.context_manager_v2.query_review import active
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.tests.test_m6_adaptive import source


class EvidenceContinuityTests(unittest.TestCase):
    def make_engine(self, directory, text, candidate_text=None):
        tools = fixtures.PassageTools()
        tools.a = source('A', text)
        if candidate_text is not None:
            tools.b = source('B_A', candidate_text)
        tools.query_paragraphs = ({'handle': 'p000001', 'span_bytes': tools.a.span_bytes},)
        with patch.object(fixtures, 'Engine', partial(fixtures.Engine,
                          evidence_continuity_policy=evidence_continuity.POLICY)):
            engine, tools = fixtures.PassageReviewTests().make_engine(directory, tools=tools)
        return engine, tools

    def test_survey_context_keeps_previous_sentence_only_inside_its_paragraph(self):
        text = ('The outer case introduced Justice Level. '
                'Justice Level quoted Lord Loreburn for the governing test. '
                'An unrelated sentence follows.\n\n'
                + ('Far away material. ' * 80))
        with TemporaryDirectory() as directory:
            engine, tools = self.make_engine(directory, text)
            raw = tools.a.text.encode('utf-8')
            primary_start = raw.index(b'Justice Level quoted')
            primary_end = raw.index(b'governing test.') + len(b'governing test.')
            spans = evidence_continuity.survey_prefix_spans(engine, [[primary_start, primary_end]])
            context = [raw[left:right].decode('utf-8') for left, right in spans]
            self.assertTrue(any('The outer case introduced Justice Level.' in value for value in context))
            self.assertFalse(any('Lord Loreburn' in value for value in context))
            self.assertFalse(any('unrelated sentence follows' in value for value in context))
            self.assertFalse(any('Far away material' in value for value in context))

    def test_survey_projection_marks_previous_sentence_read_only_not_as_an_assessable_paragraph(self):
        from pipeline_v2.experiments.context_manager_v2.tests import test_source_gate
        text = ('The outer case introduced Justice Level. '
                'Justice Level quoted Lord Loreburn for the governing test.\n\n'
                'A separate paragraph addresses unrelated facts.')
        with TemporaryDirectory() as directory:
            engine, tools = test_source_gate.make_engine(directory, text)
            engine.evidence_continuity_policy = evidence_continuity.POLICY
            engine.prepare(admit=False)
            raw = tools.a.text.encode('utf-8')
            primary_start = raw.index(b'Justice Level quoted')
            primary_end = raw.index(b'governing test.') + len(b'governing test.')
            # Exercise the production leaf projection for a pending sentence, as
            # after a previous sentence in this paragraph has already been screened.
            context = engine.context()
            context['mode'] = 'query_span'
            context['query_span_record'] = tools.a.to_record()
            context['survey_packet_windows'] = [{'offered_span': [primary_start, primary_end],
                                                  'span_bytes': [primary_start, primary_end],
                                                  'requested_span': [primary_start, primary_end],
                                                  'pending_spans': []}]
            payload, _, _, rows, _, _, dispatch, _ = engine._query_leaf_payload(engine.state(), context)
            readonly = dispatch['survey_read_only_context_refs']
            self.assertTrue(readonly)
            self.assertTrue(all(ref not in dispatch['a_paragraphs'] for ref in readonly),
                            'readonly context cannot be offered as another primary survey paragraph')
            texts = [row['text'] for row in payload['excerpts']]
            self.assertTrue(any('The outer case introduced Justice Level.' in value for value in texts))
            self.assertTrue(any('Lord Loreburn' in value for value in texts))
            self.assertFalse(any('unrelated facts' in value for value in texts))
            self.assertEqual(len(rows), len(payload['excerpts']))

    def test_separate_primary_regions_do_not_coalesce_into_a_large_authority_window(self):
        text = ('First authority introduces Level. Level quotes Lord Loreburn.\n\n'
                + ('Middle paragraph. ' * 30) + '\n\n'
                + 'Decary quotes Baker for a different proposition.')
        with TemporaryDirectory() as directory:
            engine, tools = self.make_engine(directory, text)
            raw = tools.a.text.encode('utf-8')
            first_break = raw.index(b'\n\n')
            second_break = raw.index(b'\n\n', first_break + 2)
            second_start = raw.index(b'Decary')
            engine.harness.query_paragraphs = (
                {'handle': 'p000001', 'span_bytes': [0, first_break]},
                {'handle': 'p000002', 'span_bytes': [first_break + 2, second_break]},
                {'handle': 'p000003', 'span_bytes': [second_break + 2, len(raw)]})
            first = raw.index(b'Level quotes')
            second = second_start + len(b'Decary quotes ')
            spans = evidence_continuity.survey_prefix_spans(engine, [[first, first + 24], [second, len(raw)]])
            rendered = [(raw[left:right]).decode('utf-8') for left, right in spans]
            self.assertTrue(any('First authority introduces Level.' in value for value in rendered))
            self.assertTrue(any('Decary quotes' in value for value in rendered))
            self.assertFalse(any('Middle paragraph.' in value for value in rendered))
            self.assertFalse(any('Baker for a different proposition' in value for value in rendered),
                             'context-only bytes must not duplicate the second primary proposition')

    def test_comparison_capture_requires_received_excerpt_and_keeps_each_source_bound(self):
        text = 'Query case introduces Authority. The authority states a distinct legal rule.'
        with TemporaryDirectory() as directory:
            engine, _ = self.make_engine(directory, text)
            fixtures.PassageReviewTests().start(engine)
            fixtures.PassageReviewTests().survey_then_open(engine, 'B_A')
            context = engine.context()
            local = context['passage_session']
            query = active(engine.events(), context)
            candidate = 'B_A'
            query_hash = engine.harness.identity.query_source_hash
            candidate_hash = next(row['source_hash'] for row in query['hits'] if row['case_id'] == candidate)
            query_text = engine.store.raw_reader('A')
            candidate_text = engine.store.raw_reader(candidate)
            query_target = {'query_id': query['query_id'], 'case_id': 'A', 'source_hash': query_hash,
                            'span_bytes': [0, min(28, len(query_text))], 'kind': 'query context'}
            candidate_target = {'query_id': query['query_id'], 'case_id': candidate,
                                'source_hash': candidate_hash, 'span_bytes': [0, min(24, len(candidate_text))],
                                'kind': 'candidate context'}
            local.update(extra_target=query_target, extra_cursor=0)
            manifest = {'excerpts': [passage_review._record(
                engine, 'A', query_hash, query_target['span_bytes'], 'query source context')]}
            # A preview or proposed target is not evidence until receipt-confirmed.
            with patch.object(passage_review, 'delivered', return_value=[]):
                with self.assertRaisesRegex(HarnessError, 'receipt-confirmed'):
                    passage_review._capture_comparison_context(engine, query, local, candidate, manifest)
            self.assertNotIn('comparison_context', local)
            with patch.object(passage_review, 'delivered', return_value=[query_target['span_bytes']]):
                passage_review._capture_comparison_context(engine, query, local, candidate, manifest)
            state = local['comparison_context']
            self.assertEqual(set(state['windows']), {'query_case'})
            self.assertEqual(state['windows']['query_case']['case_id'], 'A')
            self.assertEqual(state['windows']['query_case']['source_hash'], query_hash)

            # A candidate-side received read adds a second window without replacing
            # the query case source. The two windows stay literal and separate.
            local.update(extra_target=candidate_target, extra_cursor=0)
            manifest['excerpts'] = [passage_review._record(
                engine, candidate, candidate_hash, candidate_target['span_bytes'], 'candidate source context')]
            def received(_engine, case, digest):
                if (case, digest) == ('A', query_hash):
                    return [query_target['span_bytes']]
                if (case, digest) == (candidate, candidate_hash):
                    return [candidate_target['span_bytes']]
                return []
            with patch.object(passage_review, 'delivered', side_effect=received):
                passage_review._capture_comparison_context(engine, query, local, candidate, manifest)
                rows = passage_review._comparison_rows(engine, query, local, candidate, include_active=True)
            self.assertEqual({row['case_id'] for row in rows}, {'A', candidate})
            self.assertEqual(len(rows), 2)
            self.assertTrue(all(row['provenance']['semantic_status'] == 'unverified' for row in rows))
            other_query = {**query, 'need_id': 'different-need'}
            with self.assertRaisesRegex(HarnessError, 'different query case or candidate case'):
                passage_review._comparison_rows(engine, other_query, local, candidate, include_active=True)
            with patch.object(passage_review, 'delivered', return_value=[]):
                with self.assertRaisesRegex(HarnessError, 'received source binding'):
                    passage_review._comparison_rows(engine, query, local, candidate, include_active=True)

    def test_compile_keeps_both_sides_and_candidate_intro_in_the_active_wire(self):
        from pipeline_v2.experiments.context_manager_v2 import evidence_packet
        with TemporaryDirectory() as directory:
            engine, _ = self.make_engine(directory,
                'Query case cites an authority and states the legal proposition under review.')
            fixtures.PassageReviewTests().start(engine)
            fixtures.PassageReviewTests().survey_then_open(engine, 'B_A')
            context = engine.context()
            local = context['passage_session']
            query = active(engine.events(), context)
            candidate = 'B_A'
            query_hash = engine.harness.identity.query_source_hash
            candidate_hash = next(row['source_hash'] for row in query['hits'] if row['case_id'] == candidate)
            query_span = [0, 24]
            candidate_span = [2500, 2524]
            qtarget = {'query_id': query['query_id'], 'case_id': 'A', 'source_hash': query_hash,
                       'span_bytes': query_span, 'kind': 'query case context'}
            btarget = {'query_id': query['query_id'], 'case_id': candidate, 'source_hash': candidate_hash,
                       'span_bytes': candidate_span, 'kind': 'candidate case context'}
            binding = passage_review._continuity_binding(engine, query, candidate)
            local['comparison_context'] = {'version': 'cm4-comparison-context-v1', 'binding': binding,
                'windows': {
                    'query_case': {'case_id': 'A', 'source_hash': query_hash, 'span_bytes': query_span,
                                   'target': qtarget},
                    'candidate_case': {'case_id': candidate, 'source_hash': candidate_hash,
                                       'span_bytes': candidate_span, 'target': btarget}}}
            local.update(extra_target=btarget, extra_cursor=candidate_span[0])

            def received(_engine, case, digest):
                if (case, digest) == ('A', query_hash):
                    return [query_span]
                if (case, digest) == (candidate, candidate_hash):
                    return [candidate_span]
                return []
            with patch.object(passage_review, 'delivered', side_effect=received):
                payload, schema, _, rows = passage_review.compile_view(
                    engine, engine.state(), context, query, 100)
            for source_case, span in (('A', query_span), (candidate, candidate_span)):
                self.assertTrue(any(row['case_id'] == source_case
                                    and row['span_bytes'][0] <= span[0]
                                    and row['span_bytes'][1] >= span[1] for row in rows))
            self.assertTrue(any(row['case_id'] == candidate and row['span_bytes'][0] == 0
                                and row['text'].startswith('B_A identity header.') for row in rows),
                            'candidate case identity opening should remain alongside paired context')
            self.assertNotIn('comparison_context', payload)
            self.assertNotIn('evidence_continuity', payload)
            fields = [branch['properties']['args']['properties']
                      for branch in schema['anyOf']]
            self.assertTrue(all('comparison_context' not in props and 'evidence_continuity' not in props
                                for props in fields))
            self.assertEqual(evidence_packet.MAX_ROLE_REFS, 8)

    def test_engine_step_alternates_query_and_candidate_reads_without_losing_either(self):
        text = ('The Court applied the notice fairness rule in this dispute. ' +
                ('Background sentence. ' * 70))
        candidate_text = ('B_A identity header. ' + ('Header material. ' * 100) +
                          'Citation: 2010 FC 413\n' + ('Candidate reasoning. ' * 300))
        with TemporaryDirectory() as directory:
            engine, tools = self.make_engine(directory, text, candidate_text=candidate_text)
            cut = len('The Court applied the notice fairness rule in this dispute.'.encode())
            engine.harness.query_paragraphs = (
                {'handle': 'p000001', 'span_bytes': [0, cut]},
                {'handle': 'p000002', 'span_bytes': [cut, len(text.encode())]})
            fixtures.PassageReviewTests().start(engine)
            opened, _ = fixtures.PassageReviewTests().survey_then_open(engine, 'B_A')

            def target_for(prepared, action_name, case_id):
                handles = prepared['manifest']['handles']
                action = next(row for row in prepared['manifest']['schema']['anyOf']
                              if row['properties']['action']['const'] == action_name)
                refs = action['properties']['args']['properties']['target_ref']['enum']
                return next(ref for ref in refs
                            if handles[ref].get('case_id') == case_id
                            and handles[ref].get('kind') not in ('citation_query_regions_page',))

            query_ref = target_for(opened, 'read_query_citation_context', 'A')
            query_span = opened['manifest']['handles'][query_ref]['span_bytes']
            self.assertEqual(opened['manifest']['handles'][query_ref]['read_mode'], 'revisit',
                             'historically received but currently absent context remains available')
            engine.step(lambda p: {'action': 'read_query_citation_context',
                                   'args': {'target_ref': query_ref}})
            query_read = engine.prepare(admit=False)
            before = deepcopy(engine.context())
            preview_again = engine.prepare(admit=False)
            self.assertEqual(engine.context(), before, 'unadmitted preview cannot alter receipt history')
            self.assertEqual(preview_again['payload'], query_read['payload'])

            candidate_ref = target_for(query_read, 'read_passage_attribution', 'B_A')
            engine.step(lambda p: {'action': 'read_passage_attribution',
                                   'args': {'target_ref': candidate_ref}})
            paired = engine.prepare(admit=False)
            excerpts = paired['payload']['excerpts']
            self.assertTrue(passage_review._contains(query_span,
                [row['span_bytes'] for row in excerpts if row['case_id'] == 'A']))
            self.assertTrue(any(row['case_id'] == 'B_A' and row['span_bytes'][0] <= 0 and
                                row['text'].startswith('B_A identity header.') for row in excerpts),
                            'candidate identity intro should stay visible while reading query/candidate attribution')
            state = engine.context()['passage_session']['comparison_context']
            self.assertEqual(set(state['windows']), {'query_case'})
            self.assertEqual(state['windows']['query_case']['case_id'], 'A')
            self.assertEqual(state['windows']['query_case']['span_bytes'], query_span)
            # Reconstruct the real Engine from the same checkpoint/configuration.
            # Retention is persisted, rather than depending on an in-memory cache.
            resumed, _ = self.make_engine(directory, text, candidate_text=candidate_text)
            resumed.harness.query_paragraphs = engine.harness.query_paragraphs
            after_restart = resumed.prepare(admit=False)
            self.assertEqual(resumed.context()['passage_session']['comparison_context'], state)
            self.assertEqual(after_restart['payload']['excerpts'], excerpts)

    def test_read_visibility_distinguishes_visible_historical_and_unseen(self):
        span = [100, 140]
        self.assertEqual(passage_review._read_visibility(span, [[100, 140]], [[100, 140]]),
                         {'read_mode': 'revisit', 'currently_visible': True, 'previously_delivered': True})
        self.assertEqual(passage_review._read_visibility(span, [], [[100, 140]]),
                         {'read_mode': 'revisit', 'currently_visible': False, 'previously_delivered': True})
        self.assertEqual(passage_review._read_visibility(span, [], []),
                         {'read_mode': 'new_content', 'currently_visible': False, 'previously_delivered': False})

    def test_identity_phase_preserves_comparison_context_and_frozen_role_refs(self):
        from pipeline_v2.experiments.context_manager_v2.cli import choose
        text = 'The Court applied the notice fairness rule in this dispute. ' + 'Background sentence. ' * 70
        with TemporaryDirectory() as directory:
            engine, _ = self.make_engine(directory, text)
            cut = len('The Court applied the notice fairness rule in this dispute.'.encode())
            engine.harness.query_paragraphs = (
                {'handle': 'p000001', 'span_bytes': [0, cut]},
                {'handle': 'p000002', 'span_bytes': [cut, len(text.encode())]})
            engine.identity_check_enabled = True
            fixtures.PassageReviewTests().start(engine)
            opened, _ = fixtures.PassageReviewTests().survey_then_open(engine, 'B_A')
            read = choose(opened, 'read_query_citation_context')
            span = opened['manifest']['handles'][read['args']['target_ref']]['span_bytes']
            engine.step(read)
            current = engine.prepare(admit=False)
            fields = fixtures.PassageReviewTests().identity_check_fields(current)
            roles = {role: [field['items']['enum'][0]] for role, field in fields.items()}
            engine.step({'action': 'request_identity_check', 'args': roles})
            frozen = engine.prepare(admit=False)
            packet = engine.context()['passage_session']['identity_packet']
            rows = frozen['payload']['excerpts']
            self.assertTrue(passage_review._contains(span,
                [row['span_bytes'] for row in rows if row['case_id'] == 'A']))
            self.assertTrue(any(row['case_id'] == 'B_A' and row['span_bytes'][0] == 0 for row in rows))
            self.assertEqual({t['name'] for t in frozen['payload']['available_tools']}, {'conclude_candidate'})
            for role in roles:
                self.assertLessEqual(len(packet[role]), 8)
                self.assertTrue(set(packet[role]) <= {row['ref'] for row in frozen['manifest']['excerpts']})
            self.assertFalse(engine.context().get('candidate_conclusions'))

    def test_policy_is_opt_in_and_does_not_change_eight_reference_cap_or_loop_guard(self):
        from pipeline_v2.experiments.context_manager_v2 import evidence_packet
        with TemporaryDirectory() as directory:
            engine, _ = fixtures.PassageReviewTests().make_engine(directory)
            self.assertEqual(getattr(engine, 'evidence_continuity_policy', 'legacy_v1'), 'legacy_v1')
            self.assertEqual(evidence_packet.MAX_ROLE_REFS, 8)
            self.assertEqual(engine.loop_guard_mode, 'warn')
            self.assertEqual(evidence_continuity.survey_prefix_spans(engine, [[0, 5]]), [])


if __name__ == '__main__':
    unittest.main()
