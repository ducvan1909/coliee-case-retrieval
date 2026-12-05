"""Independent offline acceptance for the five host-stall fixes in plan 5.7.

These exercise host state and routing only. They do not assess legal meaning or
COLIEE retrieval quality, and they make no provider calls.
"""
from copy import deepcopy
from hashlib import sha256
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness import SourceExcerpt
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import (
    test_context_request_runtime as ctx_tests,
    test_model_controlled_survey as model_tests,
    test_passage_review as passage_tests,
    test_survey_read_fit as fit_tests,
    test_tool_repair as repair_tests,
)
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen


class HostStallAcceptanceTests(unittest.TestCase):
    def _duplicate_batch(self, packet, reason='The same offered span is duplicated.'):
        single = choose(packet, 'assess_source_need', decision='no_search_needed',
            attribution='court', context_complete=True, reason_code='facts', reason=reason)
        return choose(packet, 'assess_source_needs', items=[deepcopy(single['args']), deepcopy(single['args'])])

    def test_same_invalid_batch_quarantines_under_warn_then_single_fallback_executes(self):
        """Warn mode cannot reopen identical malformed input after restart."""
        with TemporaryDirectory() as directory:
            factory = model_tests.ModelControlledSurveyTests()
            engine, _ = factory.make(directory)
            engine.loop_guard_mode = 'warn'
            first = engine.prepare()
            invalid = self._duplicate_batch(first)
            self.assertTrue(Draft202012Validator(first['manifest']['schema']).is_valid(invalid))
            engine.reply(first['request_id'], invalid)
            self.assertEqual(engine.state().last_receipt['status'], 'malformed')

            # Durable identity ignores reason wording, request IDs and revisions.
            engine, _ = factory.make(directory)
            second = engine.prepare()
            repeated = self._duplicate_batch(second, 'A changed explanation is not new evidence.')
            self.assertTrue(Draft202012Validator(second['manifest']['schema']).is_valid(repeated))
            engine.reply(second['request_id'], repeated)
            receipt = engine.state().last_receipt
            repair = receipt.get('cm_tool_repair') or {}
            self.assertFalse(repair.get('correction_allowed', True),
                             'repeated bad batch must no longer be eligible for another correction')
            self.assertIsNone(engine.state().final, 'quarantine must retain a usable nonterminal route')

            fallback = engine.prepare(admit=False)
            self.assertIn('assess_source_need', {t['name'] for t in fallback['payload']['available_tools']})
            self.assertNotIn('assess_source_needs', {t['name'] for t in fallback['payload']['available_tools']})
            engine.step(lambda packet: choose(packet, 'assess_source_need', decision='no_search_needed',
                attribution='court', context_complete=True, reason_code='facts',
                reason='Execute the valid single-span fallback for the offered text.'))
            rows = engine.context().get('source_gate', {})
            self.assertEqual(len(rows), 1, 'rejected duplicate batch must not partially commit gate rows')
            self.assertEqual(next(iter(rows.values()))['status'], 'screened')
            self.assertGreaterEqual(engine.state().usage().get('requests', 0), 2,
                                    'both failed model requests remain accounted')

    def test_repeated_provenance_failure_is_bounded_on_execution_branch(self):
        """The assess_links execution-time provenance repair shares H2's durable bound."""
        from unittest.mock import patch
        import pipeline_v2.agent_harness.harness as harness_module
        from pipeline_v2.agent_harness.assessment import AssessmentStateError

        with TemporaryDirectory() as directory:
            tools_module = __import__(
                'pipeline_v2.experiments.context_manager_v2.tests.test_tool_repair',
                fromlist=['Tools'])
            tools = tools_module.Tools()
            text = 'The court applies its own rule. In Case X it said: "notice is required."'
            raw = text.encode('utf-8')
            digest = sha256(raw).hexdigest()
            start_quote = raw.index(b'"')
            lead_start = raw.index(b'In Case X')
            tools.b = SourceExcerpt('B', digest, (0, len(raw)), text, digest, {'components': [
                {'unit_id':'own-reasoning','span_bytes':[0, raw.index(b'.')+1],
                 'unit_kind':'paragraph','paragraph_role':'current_case'},
                {'unit_id':'source-x','span_bytes':[lead_start,start_quote],
                 'unit_kind':'paragraph','paragraph_role':'current_case'},
                {'unit_id':'quote-x','span_bytes':[start_quote,len(raw)],
                 'unit_kind':'paragraph','paragraph_role':'quoted','attribution_unit_id':'source-x',
                 'role_evidence_refs':[{'span_bytes':[lead_start,start_quote]}]},
            ]})
            engine = repair_tests.ToolRepairTests().make_reading_engine(directory, tools)
            with patch.object(harness_module, 'validate_assessment_state',
                              side_effect=AssessmentStateError('container_ref_lacks_matching_provenance')):
                first = engine.prepare()
                payload = first['payload']
                pair_ref = next(iter(payload['m6']['pair_refs']))
                option = next(row for row in payload['m6']['assessment_attribution_options'][pair_ref]
                              if row['role'] == 'court' and row.get('type') == 'adopted_reasoning'
                              and row.get('quote_chain_refs'))
                invalid = repair_tests.make_action(payload, first['manifest']['schema'], 'assess_case_link', overrides={
                    'pair_ref':pair_ref, 'case_relation':'unknown', 'passage_location':'bounded',
                    'speaker':{'role':option['role'],'type':option['type'],'side':option['side']},
                    'speaker_evidence_refs':option['speaker_refs'],
                    'container_refs':option['container_refs'], 'quote_chain_refs':option['quote_chain_refs'],
                })
                self.assertTrue(Draft202012Validator(first['manifest']['schema']).is_valid(invalid))
                engine.reply(first['request_id'], invalid)
                engine.execute_pending()
                first_repair = engine.events()[-1]['cm_tool_repair']
                self.assertTrue(first_repair['correction_allowed'])
                self.assertEqual(first_repair['code'], 'container_ref_lacks_matching_provenance')

                retry = engine.prepare()
                retry_action = repair_tests.make_action(retry['payload'], retry['manifest']['schema'], 'assess_case_link', overrides={
                    'pair_ref':pair_ref, 'case_relation':'unknown', 'passage_location':'bounded',
                    'speaker':{'role':option['role'],'type':option['type'],'side':option['side']},
                    'speaker_evidence_refs':option['speaker_refs'],
                    'container_refs':option['container_refs'], 'quote_chain_refs':option['quote_chain_refs'],
                })
                engine.reply(retry['request_id'], retry_action)
                engine.execute_pending()
                second_repair = engine.events()[-1]['cm_tool_repair']
                self.assertFalse(second_repair['correction_allowed'])
                self.assertFalse(second_repair['retry_allowed'])
                self.assertEqual(engine.state().final['stop_reason'], 'no_progress')
                self.assertEqual(len(engine.state().active_assessments), 0)

    def test_parent_context_need_supersedes_only_after_accepted_child_union(self):
        """Two accepted child spans settle their placeholder as a union."""
        with TemporaryDirectory() as directory:
            engine, _ = fit_tests.SurveyReadFitTests().make(directory, 'First statement. Second statement.')
            engine.step(ctx_tests.ContextRequestRuntimeTests().request)
            parent_ref, original = next(iter(engine.context()['source_gate'].items()))
            original = deepcopy(original)
            self.assertEqual(original['status'], 'unresolved')

            def settle_children(packet):
                segments = packet['payload']['m6']['source_gate_segments']
                refs = [ref for ref, row in segments.items()
                        if row['span_bytes'] in ([0, 17], [17, 34]) and not row.get('negative_only')]
                self.assertEqual(len(refs), 2)
                items = [choose(packet, 'assess_source_need', paragraph_ref=segments[ref]['paragraph_ref'],
                    proposition_ref=ref, decision='no_search_needed', attribution='court',
                    context_complete=True, reason_code='facts',
                    reason='This protocol fixture settles the exact offered span.')['args'] for ref in refs]
                return choose(packet, 'assess_source_needs', items=items)

            engine.step(settle_children)
            context = engine.context()
            old_parent = context['source_gate'][parent_ref]
            self.assertEqual(old_parent['status'], 'superseded')
            replacements = old_parent.get('replacement_refs') or [old_parent.get('replacement_ref')]
            replacements = [ref for ref in replacements if ref]
            self.assertEqual(len(replacements), 2)
            self.assertTrue(all(context['source_gate'][ref]['status'] == 'screened' for ref in replacements))
            progress = source_gate.progress(context, engine.harness.query_paragraphs)
            self.assertEqual(progress['unresolved_count'], 0)
            self.assertEqual(progress['paragraphs_screened'], 1)

    def test_gap_and_deferred_child_do_not_settle_parent(self):
        """Coverage is an interval union; a deferred child is not coverage."""
        with TemporaryDirectory() as directory:
            engine, _ = fit_tests.SurveyReadFitTests().make(directory, 'First statement. Second statement.')
            engine.step(ctx_tests.ContextRequestRuntimeTests().request)
            parent_ref, parent = next(iter(engine.context()['source_gate'].items()))

            def settle_one(packet):
                segments = packet['payload']['m6']['source_gate_segments']
                ref = next(ref for ref, row in segments.items() if row['span_bytes'] == [0, 17])
                return choose(packet, 'assess_source_need', paragraph_ref=segments[ref]['paragraph_ref'],
                    proposition_ref=ref, decision='no_search_needed', attribution='court',
                    context_complete=True, reason_code='facts', reason='One exact child span only.')

            engine.step(settle_one)
            live = engine.context()['source_gate'][parent_ref]
            self.assertEqual(live['status'], 'unresolved')
            self.assertEqual(live['visible_span_bytes'], parent['visible_span_bytes'])
            self.assertGreater(source_gate.progress(engine.context(), engine.harness.query_paragraphs)['unresolved_count'], 0)

    def test_valid_quote_with_context_request_keeps_independent_quote_options(self):
        """One unresolved context request must not hide all quote branches."""
        with TemporaryDirectory() as directory:
            engine, _ = fit_tests.SurveyReadFitTests().make(directory, 'First statement. Second statement.')

            def request_with_valid_quote(packet):
                action = ctx_tests.ContextRequestRuntimeTests().request(packet)
                action['args']['proposition_quote'] = 'First statement.'
                return action

            engine.step(request_with_valid_quote)
            context_row = next(iter(engine.context()['source_gate'].values()))
            self.assertEqual(context_row['status'], 'unresolved', 'context request is not an assessment')
            self.assertEqual(context_row['selector_resolution']['status'], 'bound')
            self.assertEqual(context_row['selector_resolution']['input_kind'], 'quote')
            prepared = engine.prepare(admit=False)
            quote_branches = [branch for branch in prepared['manifest']['schema']['anyOf']
                if branch['properties']['action']['const'] in ('assess_source_need', 'assess_source_needs')
                and 'proposition_quote' in str(branch)]
            self.assertTrue(quote_branches, 'valid quote request should not suppress unrelated quote paths')

    def test_ambiguous_quote_stays_unresolved_and_offers_literal_confirmations(self):
        with TemporaryDirectory() as directory:
            engine, _ = fit_tests.SurveyReadFitTests().make(directory, 'Repeat. Middle. Repeat.')
            engine.step(lambda packet: choose(packet, 'assess_source_need', decision='no_search_needed',
                attribution='court', reason_code='facts', context_complete=True,
                reason='The repeated literal is intentionally ambiguous in this fixture.',
                proposition_quote='Repeat.'))
            row = next(iter(engine.context()['source_gate'].values()))
            self.assertEqual(row['status'], 'unresolved')
            self.assertEqual(row['selector_resolution']['status'], 'ambiguous')
            self.assertGreaterEqual(len(row.get('resolution_choices', [])), 2)
            self.assertFalse(row.get('settled_spans'), 'ambiguous quote cannot settle source coverage')

    def test_current_group_root_is_not_offered_as_a_new_root(self):
        with TemporaryDirectory() as directory:
            engine, tools = model_tests.ModelControlledSurveyTests().make(directory)
            engine.step(lambda packet: screen(packet, tools.a.text))
            engine.step(lambda packet: choose(packet, 'select_source_group_root'))
            prepared = engine.prepare(admit=False)
            current = engine.context()['survey']['group_root']
            before = deepcopy(engine.context())
            revision = before['survey']['revision']
            with self.assertRaises(HarnessError):
                engine._execute_survey_action(engine.context(), engine._state(), 'select_source_group_root',
                    {'source_need_ref': current}, prepared['manifest'], 'host-noop-acceptance')
            after = engine.context()
            self.assertEqual(after['survey']['group_root'], current)
            self.assertEqual(after['survey']['revision'], revision)

            branch = next((row for row in prepared['manifest']['schema']['anyOf']
                           if row['properties']['action']['const'] == 'select_source_group_root'), None)
            if branch is None:
                self.assertNotIn('select_source_group_root',
                                 {t['name'] for t in prepared['payload']['available_tools']})
            else:
                offered = branch['properties']['args']['properties']['source_need_ref']['enum']
                current = engine.context()['survey']['group_root']
                self.assertNotIn(current, offered)

    def test_attribution_can_be_revisited_after_identity_context_swap(self):
        """A direct reread route remains available when historical B text is absent."""
        with TemporaryDirectory() as directory:
            fixture = passage_tests.PassageReviewTests()
            engine, _ = fixture.make_engine(directory)
            engine.identity_check_enabled = True
            fixture.start(engine)
            fixture.survey_then_open(engine, 'B_A')
            engine.step(lambda packet: choose(packet, 'read_passage_attribution'))
            engine.step(lambda packet: choose(packet, 'read_passage_attribution'))
            engine.step(lambda packet: choose(packet, 'read_candidate_identity'))
            prepared = engine.prepare(admit=False)
            names = {tool['name'] for tool in prepared['payload']['available_tools']}
            self.assertIn('read_passage_attribution', names)
            tool = next(tool for tool in prepared['payload']['available_tools']
                        if tool['name'] == 'read_passage_attribution')
            target_ref = tool['parameters']['properties']['target_ref']['enum'][0]
            target = prepared['manifest']['handles'][target_ref]
            self.assertEqual(target['case_id'], 'B_A')
            requested = target['requested_span']
            self.assertTrue(requested[0] <= target['span_bytes'][0] < target['span_bytes'][1] <= requested[1])
            engine.step(lambda packet: choose(packet, 'read_passage_attribution', target_ref=target_ref))
            reopened = engine.prepare(admit=False)
            records = [row for row in reopened['payload']['excerpts'] if row['case_id'] == 'B_A']
            self.assertTrue(engine.harness.m3.verify_source('B_A', target['source_hash']))
            self.assertTrue(any(max(row['span_bytes'][0], target['span_bytes'][0]) <
                                min(row['span_bytes'][1], target['span_bytes'][1]) for row in records))
            next_tool = next((row for row in reopened['payload']['available_tools']
                              if row['name'] == 'read_passage_attribution'), None)
            if next_tool:
                next_ref = next_tool['parameters']['properties']['target_ref']['enum'][0]
                next_target = reopened['manifest']['handles'][next_ref]
                self.assertNotEqual(next_target['span_bytes'], target['span_bytes'],
                                    'purpose cursor should advance across the original attribution window')


if __name__ == '__main__':
    unittest.main()
