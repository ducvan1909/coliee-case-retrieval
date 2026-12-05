"""No-provider regressions for source-bearing survey reads under growing context."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2.tests import test_model_controlled_survey as fixtures
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as passages
from pipeline_v2.tests.test_m6_adaptive import source
from pipeline_v2.tests import test_m4_modal_qwen as transport_fixtures


class SurveyReadFitTests(unittest.TestCase):
    def make(self, directory, text='The court considered the notice requirement. ' * 30):
        tools = passages.PassageTools()
        tools.a = source('A', text)
        tools.query_paragraphs = ({'handle':'p000001','span_bytes':tools.a.span_bytes},)
        return fixtures.ModelControlledSurveyTests().make(directory, tools)

    def bounded(self, engine, max_bytes):
        original = engine.harness.count_tokens
        def count(body):
            import json
            payload = json.loads(body)
            size = sum(len(row['text'].encode()) for row in payload.get('excerpts', []))
            return 9000 if size > max_bytes else original(body)
        engine.harness.count_tokens = count

    def test_explicit_read_is_subdivided_preview_pure_and_admission_restores(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory)
            self.bounded(engine, 200)
            first = engine.prepare(admit=False)
            target = first['payload']['m6']['survey_browser']['map']['items'][0]
            requested = target['span_bytes']
            engine.step(lambda p: choose(p,'read_survey_region',region_ref=target['region_ref']))
            before = deepcopy(engine.context()); before_events = engine.events()
            preview = engine.prepare(admit=False)
            self.assertTrue(preview['payload']['excerpts'])
            info = preview['manifest']['dispatch_m6']['survey_read']
            self.assertEqual(info['requested_span'], requested)
            self.assertEqual(info['offered_span'][0], requested[0])
            self.assertLessEqual(info['offered_span'][1]-info['offered_span'][0], 200)
            self.assertEqual(info['pending_spans'], [[info['offered_span'][1],requested[1]]])
            self.assertEqual(engine.context(),before)
            self.assertEqual(engine.events(),before_events)
            admitted = engine.prepare()
            self.assertEqual(admitted['payload'],preview['payload'])
            self.assertEqual(engine.context()['survey_read'],info)
            # Reopen same runtime configuration; the fitted view came from
            # admission overlay, not a fabricated source-read action/result.
            restored, _ = self.make(directory)
            self.assertEqual(restored.context()['survey_read'],info)
            self.assertEqual(restored._runtime.prefix_sha256,fingerprint(restored.events()))

    def test_partial_assessment_then_growth_reads_remaining_bytes_not_empty_fallback(self):
        text = 'First statement. Second statement. Third statement. Fourth statement.'
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory,text)
            first = engine.prepare(admit=False)
            engine.step(lambda p: choose(p,'assess_source_need',decision='no_search_needed',
                attribution='court',reason_code='facts',reason='Only this exact first statement is settled.',
                context_complete=True))
            done = next(iter(engine.context()['source_gate'].values()))['visible_span_bytes']
            self.bounded(engine,20)
            next_read = engine.prepare(admit=False)
            self.assertTrue(next_read['payload']['excerpts'])
            offered = next_read['manifest']['dispatch_m6']['survey_read']['offered_span']
            self.assertEqual(offered[0],done[1])
            self.assertGreater(offered[1],offered[0])
            self.assertLessEqual(offered[1]-offered[0],20)
            self.assertNotIn('query_context_fallback',next_read['payload']['last_action_feedback'])
            self.assertEqual(next_read['input_tokens'],engine.harness._count(encode(next_read['payload'])))

    def test_utf8_minimum_fit_and_truly_unfit_has_no_admission_or_coverage(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory,'é漢🙂 original source. ' * 20)
            self.bounded(engine,2)
            first = engine.prepare(admit=False)
            self.assertEqual(first['payload']['excerpts'][0]['text'],'é')
            self.assertEqual(first['manifest']['dispatch_m6']['survey_read']['offered_span'],[0,2])
            before = engine.events()
            engine.harness.count_tokens = lambda body: 9000
            for _ in range(2):
                result = engine.prepare(admit=False)
                self.assertEqual(result['status'],'unfit')
                self.assertFalse(result['admitted'])
                self.assertEqual(result['model_requests'],0)
            self.assertEqual(engine.events(),before)
            self.assertEqual(engine.state().usage()['requests'],0)
            self.assertEqual(engine.context()['source_gate'] if 'source_gate' in engine.context() else {},{})

    def test_skip_before_target_uses_same_fitter(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            self.bounded(engine,160)
            target = engine.prepare(admit=False)['payload']['m6']['survey_browser']['map']['items'][1]
            engine.step(lambda p: choose(p,'skip_before_survey_region',region_ref=target['region_ref'],
                reason='Explicitly skip the earlier source intervals.'))
            prepared = engine.prepare(admit=False)
            self.assertTrue(prepared['payload']['excerpts'])
            read = prepared['manifest']['dispatch_m6']['survey_read']
            self.assertEqual(read['requested_span'],target['span_bytes'])
            self.assertLessEqual(read['offered_span'][1]-read['offered_span'][0],160)

    def test_fitted_packet_compact_phase_freeze_counts_actual_body(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            engine, _ = self.make(root/'session')
            self.bounded(engine,160)
            legacy = engine.prepare(admit=False)
            transport = transport_fixtures.ModalQwenTransportTests().build_transport(
                root, lambda: self.fail('No provider calls'))
            transport._count_prompt = lambda prompt: len(prompt.encode('utf-8'))//8+1
            engine.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v1',
                instruction_profile='phase_instructions_v1', survey_completion_policy='model_controlled_v1')
            preview = engine.prepare(admit=False)
            self.assertGreater(len(preview['payload']['excerpts'][0]['text']),
                               len(legacy['payload']['excerpts'][0]['text']))
            self.assertEqual(preview['manifest']['dispatch_m6']['survey_read']['offered_span'],[0,1024])
            self.assertEqual(preview['manifest']['dispatch_m6']['survey_read']['budget_policy'],
                             'model_survey_rendered_fit_v1')
            spec = preview['manifest']['cm_prompt_spec']
            self.assertEqual(spec['profile_id'],'source_survey')
            self.assertEqual(spec['input_tokens'],preview['input_tokens'])
            transport.verify_frozen_request(encode(preview['payload']),preview['manifest']['schema'],spec)
            self.assertIn('survey_read',preview['payload']['m6'])
            names = {tool['name'] for tool in preview['payload']['available_tools']}
            self.assertIn('read_survey_region',names)
            self.assertNotIn('continue_raw_evidence',names)
            self.assertNotIn('read_query_passages',names)
            admitted = engine.prepare()
            self.assertEqual(admitted['payload'],preview['payload'])
            self.assertEqual(engine.events()[-1]['cm_prompt_spec'],spec)

    def test_rendered_counter_shrinks_and_minimum_unfit_never_admits(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            engine, _ = self.make(root/'session')
            transport = transport_fixtures.ModalQwenTransportTests().build_transport(
                root, lambda: self.fail('No provider calls'))
            transport._count_prompt = lambda prompt: (9000 if prompt.count('The court considered')>8
                                                       else len(prompt.encode())//8+1)
            engine.input_policy = InputPolicy(transport,catalog_profile='compact_catalog_v1',
                instruction_profile='phase_instructions_v1',survey_completion_policy='model_controlled_v1')
            preview = engine.prepare(admit=False)
            span = preview['manifest']['dispatch_m6']['survey_read']['offered_span']
            self.assertGreater(span[1],0)
            self.assertLess(span[1],1024)
            transport.verify_frozen_request(encode(preview['payload']),preview['manifest']['schema'],
                                             preview['manifest']['cm_prompt_spec'])
            before = engine.events()
            transport._count_prompt = lambda prompt: 9000
            result = engine.prepare()
            self.assertEqual(result['status'],'unfit')
            self.assertFalse(result['admitted'])
            self.assertEqual(engine.events(),before)
            # Only the dedicated cap exception is shrinkable; configuration,
            # binding or schema failures must not be mistaken for a size probe.
            from pipeline_v2.agent_harness.contracts import HarnessError
            with patch.object(engine.input_policy,'prepare',side_effect=HarnessError('binding drift')):
                with self.assertRaisesRegex(HarnessError,'binding drift'):
                    engine.prepare(admit=False)

    def test_default_evidence_policy_fingerprint_keeps_legacy_formula(self):
        from pipeline_v2.experiments.context_manager_v2.catalog_descriptor import VERSION as catalog_version
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import registry
        with TemporaryDirectory() as directory:
            transport = transport_fixtures.ModalQwenTransportTests().build_transport(
                Path(directory),lambda: self.fail('No provider calls'))
            policy = InputPolicy(transport,catalog_profile='compact_catalog_v1',
                                 instruction_profile='phase_instructions_v1')
            legacy = fingerprint({'catalog':[catalog_version,'compact_catalog_v1'],
                'instructions':['phase_instructions_v1',registry()],
                'evidence_policy':'legacy_evidence_plan_v1','survey_completion_policy':'full_coverage',
                'counter':transport.tokenizer_fingerprint,'legacy_prompt':transport.prompt_fingerprint})
            self.assertEqual(policy.evidence_policy,'legacy_evidence_plan_v1')
            self.assertEqual(policy.fingerprint,legacy)
            self.assertNotIn('survey_completion_policy',policy.registry)

    def test_omitted_tail_can_be_read_before_any_assessment(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            self.bounded(engine,160)
            first = engine.prepare(admit=False)
            read = first['manifest']['dispatch_m6']['survey_read']
            tail = first['payload']['m6']['survey_browser']['read_continuations']['items'][0]
            self.assertEqual(tail['span_bytes'],read['pending_spans'][0])
            self.assertEqual(tail['span_bytes'][0],read['offered_span'][1])
            engine.step(lambda p: choose(p,'read_survey_region',region_ref=tail['region_ref']))
            self.assertFalse(engine.context().get('source_gate'))
            next_read = engine.prepare(admit=False)
            next_info = next_read['manifest']['dispatch_m6']['survey_read']
            self.assertEqual(next_info['requested_span'],tail['span_bytes'])
            self.assertEqual(next_info['offered_span'][0],read['offered_span'][1])
            self.assertTrue(next_read['payload']['excerpts'])
            self.assertFalse(engine.context().get('source_gate'))


if __name__ == '__main__':
    unittest.main()

