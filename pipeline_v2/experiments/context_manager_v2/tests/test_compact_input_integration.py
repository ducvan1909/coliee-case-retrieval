"""Real Engine/profile integration with local transports only."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
import socket

from jsonschema import Draft202012Validator

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.context_manager_v2 import citation_contract,passage_review
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.experiments.context_manager_v2.tests import test_citation_contract as citation_fixtures
from pipeline_v2.experiments.context_manager_v2.input_compaction import expand_tool_descriptors

ROOT=Path(__file__).resolve().parents[4]


class CompactInputIntegrationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.transport=ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',
            remote_factory=lambda:(_ for _ in()).throw(AssertionError('No provider')))

    def setUp(self):
        for name in('connect','connect_ex'):
            p=patch.object(socket.socket,name,side_effect=AssertionError('No network'))
            p.start();self.addCleanup(p.stop)

    def policy(self,catalog='compact_catalog_v2',survey='full_coverage'):
        return InputPolicy(self.transport,catalog_profile=catalog,
            instruction_profile='phase_instructions_v1',survey_completion_policy=survey,
            decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2')

    def make_review(self,directory,catalog='compact_catalog_v2'):
        # Legacy setup helpers inspect inline tool descriptors. Attach the new
        # input policy before real review/identity admission, not to those helpers.
        constructor=fixtures.Engine
        bootstrap=self.policy('compact_catalog_v1')
        def construct(*args,**kwargs):
            return constructor(*args,**{**kwargs,'input_policy':bootstrap})
        with patch.object(fixtures,'Engine',side_effect=construct):
            engine,tools=citation_fixtures.CitationContractTests().make(directory)
        engine.input_policy=self.policy(catalog)
        return engine,tools

    def assert_frozen_count(self,engine,prepared):
        spec=prepared['manifest']['cm_prompt_spec'];body=encode(prepared['payload'])
        _,actual=self.transport.verify_frozen_request(body,prepared['manifest']['schema'],spec)
        self.assertEqual(actual,prepared['input_tokens'])
        self.assertEqual(actual,spec['input_tokens'])
        self.assertLessEqual(actual,engine.harness.budget.max_payload_tokens)

    def test_actual_engine_v2_projection_freeze_alias_restore_and_positive(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            engine,tools=self.make_review(d)
            prepared=engine.prepare(admit=False);self.assert_frozen_count(engine,prepared)
            self.assertTrue(engine.input_policy.compact_v2)
            self.assertNotIn('candidate_count',prepared['payload'])
            self.assertTrue(prepared['manifest']['wire_aliases'])
            for row in prepared['payload']['excerpts']:
                canonical=prepared['manifest']['wire_aliases'].get(row['ref'],row['ref'])
                original=next(r for r in prepared['manifest']['excerpts']if r['ref']==canonical)
                self.assertEqual(row['text'],original['text'])
                self.assertEqual(list(row['span_bytes']),list(original['span_bytes']))
            helper=citation_fixtures.CitationContractTests();frozen,roles=helper.freeze(engine)
            self.assert_frozen_count(engine,frozen)
            rules=frozen['manifest']['cm_prompt_spec']['instructions']
            self.assertIn('Shared parties, judge',rules)
            self.assertNotIn('Shared parties, judge',frozen['payload']['available_tools'][0]['description'])
            self.assertNotIn('guidance',frozen['payload']['last_action_feedback'])
            helper.finish(engine,frozen,roles,'cites_B')
            edge=next(iter(engine.context()['citation_edges'].values()))
            self.assertTrue(all(not ref.startswith('r')or len(ref)>10 for ref in edge['a_refs']))
            self.assertEqual(citation_contract.reduce(engine.context())['prediction'],['B_A'])
            after=engine.prepare(admit=False)
            for card in after['payload']['m6']['cm_page']['candidates']:
                if card.get('review_complete')and card.get('conclusion_status')=='final':
                    self.assertNotIn('preview',card)
                    self.assertIn('accepted_conclusion',card)

    def test_actual_engine_rejects_unbound_positive_preserves_uncertainty(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            engine,_=self.make_review(d)
            helper=citation_fixtures.CitationContractTests();prepared,roles=helper.freeze(engine,'unbound',empty_identity=True)
            invalid={'action':'conclude_candidate','args':{'citation_relation':'cites_B',
                'a_refs':roles['a_refs'],'identity_refs':[],'b_refs':[],'reason':'Invalid source identity claim.'}}
            self.assertFalse(Draft202012Validator(prepared['manifest']['schema']).is_valid(invalid))
            helper.finish(engine,prepared,roles,'unresolved')
            self.assertEqual(citation_contract.reduce(engine.context())['unresolved_citation_decisions'],1)

    def test_batch_survey_aliases_restore_in_nested_args(self):
        policy=self.policy(survey='model_controlled_v1')
        def construct(*a,**kw):
            # A real opaque paragraph handle exercises nested batch alias restore.
            tools=kw['tools']
            tools.query_paragraphs=({'handle':'paragraph-'+'a'*20,
                                     'span_bytes':tools.a.span_bytes},)
            return Engine(*a,**{**kw,'input_policy':policy,'survey_completion_policy':'model_controlled_v1',
                                'decision_contract':citation_contract.VERSION})
        with TemporaryDirectory(dir=ROOT/'cache')as d,patch.object(fixtures,'Engine',side_effect=construct):
            engine,tools=fixtures.PassageReviewTests().make_engine(d)
            engine.survey_first=True;engine.identity_check_enabled=True
            prepared=engine.prepare(admit=False);self.assert_frozen_count(engine,prepared)
            # Script from the actual wire schema, never the legacy helper's first
            # segment (which may be the negative-only remaining-visible choice).
            branch=next(b for b in prepared['manifest']['schema']['anyOf']
                        if b['properties']['action']['const']=='assess_source_needs')
            variants=branch['properties']['args']['properties']['items']['items']['anyOf']
            props=next(v['properties']for v in variants
                       if v['properties']['decision']['enum']==['search_needed']
                       and 'proposition_ref'in v['properties'])
            args={'paragraph_ref':props['paragraph_ref']['enum'][0],
                  'proposition_ref':props['proposition_ref']['enum'][0],
                  'decision':'search_needed','attribution':'court','reason_code':'authority_reference',
                  'reason':'The supplied source states this legal proposition.','context_complete':True}
            self.assertIn(args['paragraph_ref'],prepared['manifest']['wire_aliases'])
            action={'action':'assess_source_needs','args':{'items':[args]}}
            self.assertEqual(list(Draft202012Validator(prepared['manifest']['schema']).iter_errors(action)),[])
            engine.step(action)
            row=next(iter(engine.context()['source_gate'].values()))
            self.assertEqual(row['proposition']['text'],tools.a.text)
            self.assertEqual(row['source_hash'],tools.a.source_hash)
            self.assertEqual(row['paragraph_handle'],'paragraph-'+'a'*20)
            self.assertNotIn(row['source_ref'],prepared['manifest']['wire_aliases'])

    def test_defer_unfit_source_keeps_projected_aliases_structure_and_exact_count(self):
        policy=self.policy(survey='model_controlled_v1')
        def construct(*a,**kw):
            return Engine(*a,**{**kw,'input_policy':policy,'survey_completion_policy':'model_controlled_v1',
                                'decision_contract':citation_contract.VERSION})
        with TemporaryDirectory(dir=ROOT/'cache')as d,patch.object(fixtures,'Engine',side_effect=construct):
            engine,tools=fixtures.PassageReviewTests().make_engine(d)
            engine.survey_first=True;engine.identity_check_enabled=True
            prepared=engine.prepare(admit=False);manifest=prepared['manifest']
            projected=deepcopy(prepared['payload'])
            # This regression concerns an already-projected source record; the
            # literal paragraph cue must survive the feedback-only defer branch.
            projected['excerpts'][0]['structure']=[{'paragraph':1,'paragraph_ref':'p000001'}]
            rows=deepcopy(manifest['excerpts']);aliases=deepcopy(manifest['wire_aliases'])
            self.assertTrue(aliases)
            packet=(projected,deepcopy(manifest['schema']),deepcopy(manifest['handles']),
                    rows,[],prepared['input_tokens'],deepcopy(manifest['dispatch_m6']),aliases)
            expected_structure=deepcopy(projected['excerpts'][0]['structure'])
            expected_aliases=deepcopy(aliases)
            with patch.object(engine,'_model_survey_no_work_payload',return_value=packet),\
                    patch.object(engine,'_pack_payload',side_effect=AssertionError('Do not reproject wire payload')):
                view,result=engine._defer_unfit_source(engine.state(),engine.context(),tools.a.span_bytes,None)
            payload,schema,handles,returned_rows,coverage,tokens,dispatch,returned_aliases=result
            self.assertTrue(view['survey_deferred_for_fit'])
            self.assertEqual(returned_aliases,expected_aliases)
            self.assertEqual(payload['excerpts'][0]['structure'],expected_structure)
            self.assertEqual(returned_rows,rows)
            self.assertEqual(payload['excerpts'][0]['text'],tools.a.text)
            wire_ref=payload['excerpts'][0]['ref']
            self.assertEqual(returned_aliases[wire_ref],rows[0]['ref'])
            self.assertIn('parked/unassessed',payload['last_action_feedback']['survey_navigation_only'])
            rendered,expected_tokens,spec=policy.prepare(payload,schema,max_payload_tokens=engine._source_input_cap())
            self.assertEqual(tokens,expected_tokens)
            self.assertEqual(tokens,self.transport.verify_frozen_request(encode(rendered),schema,spec)[1])

    def test_legacy_identity_view_keeps_frozen_instruction_representation(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            engine,_=self.make_review(d,'compact_catalog_v1')
            frozen,_=citation_fixtures.CitationContractTests().freeze(engine)
            self.assertIn('Shared parties, judge',frozen['payload']['available_tools'][0]['description'])
            self.assertIn('guidance',frozen['payload']['last_action_feedback'])

    def test_canonical_query_summary_counts_final_labels_without_changing_them(self):
        context={'candidate_conclusions':{'q':{
            'B1':{'status':'final','citation_relation':'cites_B'},
            'B2':{'status':'final','citation_relation':'unresolved'},
            'foreign':{'status':'final','citation_relation':'cites_B'}}}}
        original=deepcopy(context);query={'query_id':'q','candidate_ids':['B1','B2','B3']}
        summary=Engine.canonical_citation_query_summary(None,context,query,'No sources selected.')
        self.assertEqual(summary['relation_counts'],{'cites_B':1,'cites_other':0,'unresolved':1})
        self.assertEqual(summary['selected'],['B1']);self.assertEqual(summary['pending'],['B3'])
        self.assertEqual(context,original)


if __name__=='__main__':main()
