"""Survey budget regressions; pure projection cases need no native services."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.experiments.context_manager_v2 import survey_budget


class SurveyBudgetPureTests(unittest.TestCase):
    def payload(self, count=10):
        return {'query_id':'A', 'excerpts':[{'case_id':'A','span_bytes':[100,200]}],
            'last_action_feedback':{'next_options':['read_survey_region'], 'tool_repair':{'error_code':'bad'}},
            'm6':{'source_survey':{'policy':'model_controlled_v1'},
                'a_paragraphs':{'p1':{'span_bytes':[100,200]}},
                'settled_source_spans':[[100,130],[130,150],*[[1000+i*4,1001+i*4] for i in range(count)]],
                'survey_browser':{'needs':{'items':{'n1':{'preview':'x'*320,
                    'preview_truncated':False,'members':[{'ref':'n1'}], 'decision_revision':4}}}},
                'source_context_request':{'status':'pending','target_span':[150,200],
                    'source_hash':'secret-host-hash','evidence_binding':'host-binding','reason':'Need the full sentence'}}}

    def test_settled_history_is_clipped_merged_and_canonical_input_detached(self):
        payload = self.payload(1000)
        saved = deepcopy(payload)
        wire = survey_budget.project(deepcopy(payload))
        self.assertEqual(payload,saved)
        self.assertEqual(wire['m6']['settled_source_spans'],[[100,150]])
        self.assertEqual(wire['m6']['settled_source_summary']['interval_count'],1001)
        self.assertEqual(wire['m6']['settled_source_summary']['bytes'],1050)

    def test_remote_history_does_not_expand_visible_interval_list(self):
        small = survey_budget.project(self.payload(10))
        large = survey_budget.project(self.payload(1000))
        self.assertEqual(small['m6']['settled_source_spans'],large['m6']['settled_source_spans'])
        self.assertEqual(len(large['m6']['survey_browser']['needs']['items']['n1']['preview']),96)
        self.assertTrue(large['m6']['survey_browser']['needs']['items']['n1']['preview_truncated'])
        self.assertEqual(large['m6']['survey_browser']['needs']['items']['n1']['member_count'],1)

    def test_support_window_kept_and_projection_idempotent(self):
        payload = self.payload()
        payload['m6']['a_paragraphs']['support'] = {'span_bytes':[1000,1001]}
        wire = survey_budget.project(payload)
        self.assertEqual(wire['m6']['settled_source_spans'],[[100,150],[1000,1001]])
        self.assertEqual(survey_budget.project(deepcopy(wire)),wire)
        self.assertNotIn('next_options',wire['last_action_feedback'])
        self.assertIn('tool_repair',wire['last_action_feedback'])
        self.assertNotIn('evidence_binding',wire['m6']['source_context_request'])

    def test_prefixes_skip_case_names_reporter_abbreviations_and_colon(self):
        for text in ['This rule follows Smith v. Jones and requires a notice before trial.',
                     'The court cited 2001 F.C. 12 and then rejected the appeal.',
                     'The company was Acme Inc. and the court agreed.',
                     'The court stated as follows: a quotation still follows here.']:
            raw = text.encode()
            self.assertEqual(survey_budget.prefix_ends(raw,0,len(raw)),[len(raw)])

    def test_short_complete_remainder_allowed_but_budget_fragment_rejected(self):
        raw = b'A long sentence remains unread.'
        self.assertEqual(survey_budget.prefix_ends(raw,0,1,[0,len(raw)]),[])
        self.assertEqual(survey_budget.prefix_ends(raw,0,1,[0,1]),[1])
        short = 'é.'.encode()
        self.assertEqual(survey_budget.prefix_ends(short,0,len(short),[0,len(short)]),[len(short)])

    def test_prefixes_only_at_utf8_sentence_or_clause_boundaries(self):
        raw = 'The court heard several arguments; it then required proper notice. More follows here.'.encode()
        ends = survey_budget.prefix_ends(raw,0,len(raw))
        self.assertGreater(len(ends),1)
        for end in ends:
            self.assertIn(raw[:end].decode()[-1],'.;')


class SurveyBudgetIntegrationTests(unittest.TestCase):
    def make(self, root, text=None):
        from pipeline_v2.experiments.context_manager_v2.tests import test_survey_read_fit as reads
        from pipeline_v2.tests import test_m4_modal_qwen as transports
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
        engine, tools = reads.SurveyReadFitTests().make(root/'session',text or 'The court required proper notice. '*30)
        transport = transports.ModalQwenTransportTests().build_transport(root,lambda:self.fail('No provider calls'))
        transport._count_prompt = lambda prompt: len(prompt.encode())//8+1
        engine.input_policy = InputPolicy(transport,catalog_profile='compact_catalog_v1',
            instruction_profile='phase_instructions_v1',survey_completion_policy='model_controlled_v1')
        return engine, tools, transport

    def test_descriptor_enums_match_decoder_and_preserve_preview_purity(self):
        from pipeline_v2.agent_harness.contracts import encode
        with TemporaryDirectory() as directory:
            engine,_,transport = self.make(Path(directory),'The court required proper notice. '*70)
            before = engine.events()
            prepared = engine.prepare(admit=False)
            self.assertEqual(engine.events(),before)
            payload = prepared['payload']
            self.assertEqual(payload['m6']['survey_projection'],survey_budget.VERSION)
            choices = payload['m6']['survey_tool_choices']
            interned = 0
            for tool in payload['available_tools']:
                if tool['name'] not in ('read_survey_region','reopen_source_region'): continue
                branch = next(b for b in prepared['manifest']['schema']['anyOf']
                    if b['properties']['action']['const']==tool['name'])
                field = tool['parameters']['properties']['region_ref']
                if 'choices_from' in field:
                    interned += 1
                    self.assertEqual(choices[field['choices_from'].split('.')[-1]],
                        branch['properties']['args']['properties']['region_ref']['enum'])
                else:
                    self.assertEqual(field['enum'],
                        branch['properties']['args']['properties']['region_ref']['enum'])
            self.assertEqual(interned,2)
            transport.verify_frozen_request(encode(payload),prepared['manifest']['schema'],prepared['manifest']['cm_prompt_spec'])

    def test_tiny_budget_fit_never_admitted_and_full_short_tail_allowed(self):
        with TemporaryDirectory() as directory:
            engine,_,transport = self.make(Path(directory))
            transport._count_prompt = lambda prompt: 9000 if 'court' in prompt else 1
            before = engine.events()
            result = engine.prepare()
            self.assertEqual(result['status'],'unfit')
            self.assertFalse(result['admitted'])
            self.assertEqual(engine.events(),before)

    def test_details_are_view_only_no_survey_revision_and_can_read_original(self):
        from pipeline_v2.experiments.context_manager_v2.cli import choose
        from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
        with TemporaryDirectory() as directory:
            engine,tools,_ = self.make(Path(directory))
            engine.step(lambda p:screen(p,tools.a.text))
            before = engine.inspect()['source_survey']['coverage']
            revision = engine.context()['survey']['revision']
            engine.step(lambda p:choose(p,'show_source_need_details',member_offset=0))
            view = engine.prepare(admit=False)
            detail = view['payload']['m6']['survey_browser']['need_details']
            self.assertTrue(detail['members'])
            self.assertTrue(next(iter(detail['members'].values()))['read_ref'])
            self.assertEqual(engine.context()['survey']['revision'],revision)
            self.assertEqual(engine.inspect()['source_survey']['coverage'],before)
            read_ref = next(iter(detail['members'].values()))['read_ref']
            engine.step(lambda p:choose(p,'read_survey_region',region_ref=read_ref))
            self.assertNotIn('need_details',engine.context()['survey'])


if __name__ == '__main__':
    unittest.main()
