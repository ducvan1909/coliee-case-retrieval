"""One closure, immutable source needs, ordinary evidence and recovery retained."""
from copy import deepcopy
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import source_gate as gate, survey_policy
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import registry,InputPolicy
from . import test_retrieval_query_contract as fixtures


class OneWaySurveyTests(TestCase):
    def test_new_contract_rejects_implicit_or_mismatched_legacy_survey_before_ledger(self):
        original=fixtures.fixtures.Engine
        cases=({}, {'survey_completion_policy':'model_controlled_v1','input_policy':SimpleNamespace(
            source_query_contract=gate.QUERY_CONTRACT,survey_completion_policy='full_coverage')})
        for options in cases:
            with self.subTest(options=options),TemporaryDirectory()as d:
                def construct(*a,**kw):
                    return original(*a,**kw,source_query_contract=gate.QUERY_CONTRACT,**options)
                with patch.object(fixtures.fixtures,'Engine',side_effect=construct),self.assertRaises(HarnessError):
                    fixtures.fixtures.PassageReviewTests().make_engine(d)
                self.assertFalse(list(Path(d).rglob('events.sqlite3')))
        with self.assertRaises(HarnessError):InputPolicy(object(),source_query_contract=gate.QUERY_CONTRACT)

    def test_new_schema_has_no_regex_and_legacy_schema_is_explicit(self):
        self.assertNotIn('pattern',gate.query_schema())
        self.assertNotIn('maxLength',gate.query_schema())
        self.assertNotIn('minLength',gate.query_schema())
        self.assertEqual(gate.query_schema(gate.LEGACY_QUERY_CONTRACT)['pattern'],r'\S')
        for contract in (gate.LEGACY_QUERY_CONTRACT,gate.QUERY_CONTRACT):
            prompts=registry('model_controlled_v1','citation_v1','citation_v2',contract)
            self.assertEqual('resume_source_survey' in str(prompts),contract==gate.LEGACY_QUERY_CONTRACT)
        with self.assertRaises(HarnessError):gate.validate_query_budget(' \n ')

    def test_actual_engine_closed_catalog_and_bypass_guards(self):
        fixture=fixtures.RetrievalQueryContractTests()
        with TemporaryDirectory()as d:
            engine,_=fixture.make(d)
            engine.step(fixture.action(engine.prepare(admit=False),'assess_source_need',
                decision='search_needed',retrieval_query='Notice and opportunity to correct adverse evidence'))
            engine.step(fixture.action(engine.prepare(admit=False),'complete_source_survey',
                reason='The source need is ready.'))
            context=engine.context();before=deepcopy(context);key=next(iter(context['source_gate']))
            names={t['name']for t in engine.prepare(admit=False)['payload']['available_tools']}
            self.assertIn('search_cases_by_issue',names)
            self.assertNotIn('resume_source_survey',names)
            forbidden=('resume_source_survey','assess_source_need','assess_source_needs',
                'choose_source_span','revise_source_need','group_source_needs','reopen_source_region',
                'skip_source_region','complete_source_survey','select_source_group_root')
            for name in forbidden:
                with self.subTest(name=name),self.assertRaises(HarnessError):
                    engine._verify_gate_mutation(name,context)
            with self.assertRaises(HarnessError):survey_policy.revise(context,key)
            with self.assertRaises(HarnessError):survey_policy.close(engine,context,'Again','second')
            self.assertEqual(context,before)
            # A forged phase cannot unlock the original closed source needs.
            context['survey']['phase']='survey'
            with self.assertRaises(HarnessError):engine._verify_gate_mutation('group_source_needs',context)
            with self.assertRaises(HarnessError):survey_policy.revise(context,key)
            for name in ('read_survey_region','show_survey_page','show_source_need_details',
                         'defer_approved_source_need','resume_approved_source_need'):
                engine._verify_gate_mutation(name,before)

    def test_zero_need_closure_preserves_partial_completion_and_restores_phase(self):
        fixture=fixtures.RetrievalQueryContractTests()
        with TemporaryDirectory()as d:
            engine,_=fixture.make(d)
            engine.step(fixture.action(engine.prepare(admit=False),'complete_source_survey',
                reason='No further discovery is needed for this fixture.'))
            closure=deepcopy(engine.context()['survey']['closures'][0])
            engine._runtime.invalidate()
            self.assertEqual(engine.context()['survey']['phase'],'retrieval')
            self.assertEqual(engine.context()['survey']['closures'],[closure])
            engine.step(fixture.action(engine.prepare(admit=False),'finish_case_review',reason='complete_policy'))
            self.assertEqual(engine.state().final['stop_reason'],'partial')
            self.assertEqual(engine.state().final['survey_scope'],'partial')
            self.assertEqual(len(engine.context()['survey']['closures']),1)
