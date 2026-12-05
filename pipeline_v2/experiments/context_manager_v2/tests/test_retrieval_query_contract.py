"""New query purpose/version: local protocol and provenance, never model quality."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
import socket

from jsonschema import Draft202012Validator

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import source_gate as gate,survey_policy,query_review
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import registry
from pipeline_v2.experiments.context_manager_v2.model_view import project,restore_action
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.experiments.cm4_modal_runtime import retrieval_policy as policy
from pipeline_v2.experiments.cm4_modal_runtime.compute.core import freeze,canonical_action,action_binding
from pipeline_v2.experiments.cm4_modal_runtime.tests import test_reason_source_wave as wave_fixtures


class RetrievalQueryContractTests(TestCase):
    def setUp(self):
        for name in ('connect','connect_ex'):
            p=patch.object(socket.socket,name,side_effect=AssertionError('No provider/network'))
            p.start();self.addCleanup(p.stop)

    def make(self,directory,tools=None,input_policy=None):
        constructor=fixtures.Engine
        def construct(*a,**kw):
            return constructor(*a,**kw,survey_completion_policy='model_controlled_v1',
                               source_query_contract=gate.QUERY_CONTRACT,**({'input_policy':input_policy}if input_policy else {}))
        with patch.object(fixtures,'Engine',side_effect=construct):
            engine,tools=fixtures.PassageReviewTests().make_engine(directory,tools=tools)
        engine.survey_first=True
        return engine,tools

    def action(self,prepared,name,**values):
        branches=[b for b in prepared['manifest']['schema']['anyOf']if b['properties']['action']['const']==name]
        for branch in branches:
            args=branch['properties']['args'];props=args['properties']
            if 'decision'in props and values.get('decision') not in props['decision']['enum']:continue
            if values.get('decision')=='search_needed':
                selector='proposition_quote'if 'proposition_quote'in values else 'proposition_ref'
                if selector not in props:continue
            supplied={}
            for key in args['required']:
                spec=props[key]
                if key in values:supplied[key]=values[key]
                elif 'enum'in spec:supplied[key]=spec['enum'][0]
                elif spec.get('type')=='boolean':supplied[key]=True
                else:raise AssertionError('Missing scripted value: '+key)
            supplied.update({key:value for key,value in values.items()if key in props})
            action={'action':name,'args':supplied}
            if Draft202012Validator(prepared['manifest']['schema']).is_valid(action):return action
        raise AssertionError('No offered action matches scripted fields')

    def context(self):
        raw=b'First legal proposition.\nSecond legal proposition.\nJustice Beta stated:'
        cut=raw.index(b'\n');second=cut+1;end=raw.index(b'\n',second)
        digest=sha256(raw).hexdigest();rows={}
        for key,span in [('g1',[0,cut]),('g2',[second,end])]:
            query='Find source for '+key
            rows[key]={'source_need_ref':key,'bound_mode':True,'decision':'search_needed','status':'approved',
                'source_query_contract':gate.QUERY_CONTRACT,'source_hash':digest,'source_ref':'refA',
                'paragraph_handle':'pA','paragraph':{'paragraph_handle':'pA'},'visible_span_bytes':span,
                'proposition':{'span_bytes':span,'source_ref':'refA','text':raw[span[0]:span[1]].decode()},
                'retrieval_query':query,'requested_args':{'decision':'search_needed','retrieval_query':query},
                'decision_revision':1,'a_supports':[]}
        rows['g2']['a_supports']=[{'role':'attribution','case_id':'000001.txt','source_hash':digest,
            'source_ref':'refA','span_bytes':[end+1,len(raw)],'text':raw[end+1:].decode()}]
        return raw,{'source_gate':rows,'survey':survey_policy.initial()}

    def origins(self,context):
        return [{'kind':'action_started','action_id':'a','action':{'action':'assess_source_needs',
                    'args':{'assessments':deepcopy(list(context['source_gate'].values()))}}},
                {'kind':'action_result','action_id':'a','status':'success','cm_context':deepcopy(context)}]

    def group(self,context,query='One query for the model-confirmed combined source need'):
        args={'source_need_refs':['g1','g2'],'retrieval_query':query}
        gate.group_needs(context,args['source_need_refs'],'',[],retrieval_query=args['retrieval_query'])
        main=context['source_gate']['g1']
        for support in main.pop('group_context',[]):
            support.setdefault('case_id','000001.txt')
            if support not in main['a_supports']:main['a_supports'].append(support)
        return args

    def test_decision_specific_schema_uses_token_cap_not_character_cap(self):
        segments={'s':{'proposition_selectable':True},'remaining':{'negative_only':True,'proposition_selectable':False}}
        schemas=[{'type':'object','properties':p,'required':r,'additionalProperties':False}
                 for p,r in gate.bound_assessment_variants(['p'],segments,gate.QUERY_CONTRACT)]
        validator=Draft202012Validator({'anyOf':schemas})
        base={'paragraph_ref':'p','proposition_ref':'s','decision':'search_needed','attribution':'court',
              'reason_code':'legal_proposition','context_complete':True,'retrieval_query':'A specific legal rule'}
        self.assertTrue(validator.is_valid(base))
        # XGrammar 0.1.33 length rules also reject escaped quotes/newlines.
        # Blank rejection therefore belongs to the host, before binding.
        for query in ('','   '):
            self.assertTrue(validator.is_valid({**base,'retrieval_query':query}))
            with self.assertRaises(HarnessError):gate.validate_query_budget(query)
        self.assertTrue(validator.is_valid({**base,'retrieval_query':'fairness '*100}))
        self.assertNotIn('maxLength',gate.query_schema())
        self.assertNotIn('minLength',gate.query_schema())
        missing={k:v for k,v in base.items()if k!='retrieval_query'}
        self.assertFalse(validator.is_valid(missing));self.assertFalse(validator.is_valid({**base,'reason':'A reason'}))
        negative={**missing,'decision':'no_search_needed','reason':'This is only facts.'}
        self.assertTrue(validator.is_valid(negative));self.assertFalse(validator.is_valid({**negative,'retrieval_query':'Other'}))
        old=[{'type':'object','properties':p,'required':r,'additionalProperties':False}
             for p,r in gate.bound_assessment_variants(['p'],segments)]
        self.assertTrue(Draft202012Validator({'anyOf':old}).is_valid({**missing,'reason':'Legacy reason'}))

    def test_rendered_source_query_token_boundary_provenance_and_need(self):
        query='word '*415;overflow='word '*416
        self.assertGreater(len(query),240)
        self.assertEqual(gate.validate_query_budget(query),{'input_tokens':448,'max_tokens':448,'accepted':True})
        self.assertEqual(gate.embedding_query_budget(overflow)['input_tokens'],449)
        with self.assertRaisesRegex(HarnessError,'token cap'):gate.validate_query_budget(overflow)
        _,context=self.context();row=context['source_gate']['g1']
        row['retrieval_query']=row['requested_args']['retrieval_query']=query
        source=gate.query_text(row)
        texts,proof=policy.branches(row,source,policy.QUERY_SOURCE_POLICY)
        need={'source_query_contract':gate.QUERY_CONTRACT,'retrieval_policy':policy.QUERY_SOURCE_POLICY,
              'retrieval_query':query,'retrieval_query_provenance':proof,'retrieval_branches':texts}
        self.assertEqual(dict(policy.need_branches(need,source)),texts)
        row['retrieval_query']=row['requested_args']['retrieval_query']=overflow
        with self.assertRaisesRegex(HarnessError,'token cap'):policy.query_provenance(row)
        need['retrieval_query']=overflow
        need['retrieval_query_provenance']['retrieval_query_sha256']=sha256(overflow.encode()).hexdigest()
        need['retrieval_branches']['retrieval_query']=overflow
        with self.assertRaisesRegex(HarnessError,'token cap'):policy.need_branches(need,source)

    def test_both_real_source_and_model_query_overflow_remain_unresolved_without_truncation(self):
        _,context=self.context();context['source_gate'].pop('g2')
        row=context['source_gate']['g1'];overflow='word '*416
        for field in ('retrieval_query','source'):
            trial=deepcopy(context);selected=trial['source_gate']['g1']
            if field=='retrieval_query':selected['retrieval_query']=selected['requested_args']['retrieval_query']=overflow
            else:selected['proposition']['text']=overflow
            gate.fit_query_permits(trial,'000001.txt')
            self.assertEqual(selected['status'],'unresolved')
            budget=selected['retrieval_query_budget']if field=='retrieval_query'else selected['embedding_query_budget']
            self.assertEqual(budget,{'input_tokens':449,'max_tokens':448,'accepted':False})
            self.assertEqual(selected['retrieval_query']if field=='retrieval_query'else selected['proposition']['text'],overflow)

    def test_actual_engine_accepts_long_query_and_parks_token_overflow_before_search(self):
        for repetitions,expected in ((415,'approved'),(416,'unresolved')):
            with self.subTest(repetitions=repetitions),TemporaryDirectory()as d:
                engine,tools=self.make(d);query='word '*repetitions
                engine.step(self.action(engine.prepare(admit=False),'assess_source_need',
                    decision='search_needed',retrieval_query=query))
                row=next(iter(engine.context()['source_gate'].values()))
                self.assertEqual(row['status'],expected)
                self.assertEqual(row['retrieval_query'],query)
                self.assertEqual(row['retrieval_query_budget']['accepted'],expected=='approved')
                self.assertEqual(tools.hybrid.queries,[])
                if expected=='approved':policy.verify_accepted_queries(engine.context(),engine.events())

    def test_group_query_uses_same_exact_token_cap_without_character_limit(self):
        _,baseline=self.context()
        for repetitions,expected in ((415,'approved'),(416,'unresolved')):
            context=deepcopy(baseline);query='word '*repetitions
            self.group(context,query)
            gate.fit_query_permits(context,'000001.txt')
            root=context['source_gate']['g1']
            self.assertEqual(root['status'],expected);self.assertEqual(root['retrieval_query'],query)
            self.assertEqual(root['group_members'],['g1','g2'])
            self.assertEqual(root['retrieval_query_budget']['input_tokens'],448 if expected=='approved' else 449)
            self.assertIn('Justice Beta stated:',gate.query_text(root))

    def test_retired_character_query_contract_and_policy_do_not_fall_back(self):
        _,context=self.context();row=context['source_gate']['g1']
        row['source_query_contract']='cm4-source-bound-v3'
        with self.assertRaises(HarnessError):gate.query_text(row)
        with self.assertRaises(HarnessError):policy.query_provenance(row)
        with self.assertRaises(HarnessError):policy.validate_policy('retrieval_query_plus_attributed_source_v1')

    def test_source_only_attribution_change_is_opt_in_literal_order_and_no_duplicate(self):
        _,context=self.context();row=context['source_gate']['g2'];old=deepcopy(row);old.pop('source_query_contract')
        self.assertEqual(gate.query_text(old),row['proposition']['text'])
        expected=row['proposition']['text']+'\nJustice Beta stated:'
        self.assertEqual(gate.query_text(row),expected)
        row['a_supports'].append(deepcopy(row['a_supports'][0]));self.assertEqual(gate.query_text(row),expected)
        row['a_supports'].append({'role':'attribution','text':row['proposition']['text']})
        self.assertEqual(gate.query_text(row),expected)

    def test_new_prompt_and_literal_wire_query_keep_legacy_registry_exact(self):
        legacy=registry();self.assertNotIn('source_query_contract',legacy)
        new=registry(source_query_contract=gate.QUERY_CONTRACT)
        for phase in ('source_survey','source_resolution'):
            self.assertIn('standalone English search query',new['templates'][phase])
            self.assertIn('not reason',new['templates'][phase])
        self.assertIn('locked source proposition',new['templates']['permit_selection'])
        self.assertNotIn('resume_source_survey',str(new))
        payload,schema,_=fixtures_model_view_fixture()
        text='a'*64;payload['m6']['literal_probe']={'retrieval_query':text}
        wire,_,aliases=project(payload,schema,compact_v2=True)
        self.assertEqual(wire['m6']['literal_probe']['retrieval_query'],text)
        self.assertEqual(restore_action({'action':'assess_source_need','args':{'retrieval_query':'r1'}},
                         {'r1':text},compact_v2=True)['args']['retrieval_query'],'r1')

    def test_real_engine_same_assessment_action_durable_origin_then_two_branch_search(self):
        with TemporaryDirectory()as d:
            engine,tools=self.make(d);p=engine.prepare(admit=False)
            engine.step(self.action(p,'assess_source_need',decision='search_needed',retrieval_query='Notice fairness source decision'))
            row=next(iter(engine.context()['source_gate'].values()))
            self.assertEqual(row['retrieval_query'],'Notice fairness source decision');self.assertNotIn('reason',row)
            policy.verify_accepted_queries(engine.context(),engine.events())
            engine.step(self.action(engine.prepare(admit=False),'complete_source_survey',reason='The selected need is ready.'))
            self.assertEqual(len(tools.hybrid.queries),0)
            engine.step(self.action(engine.prepare(admit=False),'search_cases_by_issue'))
            self.assertEqual(tools.hybrid.queries,['Notice fairness source decision',tools.a.text])
            query=query_review.active(engine.events(),engine.context())
            self.assertEqual(query['source_need']['retrieval_policy'],policy.QUERY_SOURCE_POLICY)
            self.assertEqual(query['source_need']['source_query_contract'],gate.QUERY_CONTRACT)
            actions=[e['action']['action']for e in engine.events()if e['kind']=='action_started']
            self.assertEqual(actions,['assess_source_need','complete_source_survey','search_corpus'])

    def test_durable_query_and_support_transplants_rejected(self):
        _,context=self.context();events=self.origins(context)
        policy.verify_accepted_queries(context,events)
        for mutate in ('query','support','args','contract'):
            bad=deepcopy(context);row=bad['source_gate']['g2']
            if mutate=='query':row['retrieval_query']=row['requested_args']['retrieval_query']='Changed query'
            elif mutate=='support':row['a_supports'][0]['text']='Other source text'
            elif mutate=='args':row['requested_args']['extra']='forged'
            else:row['source_query_contract']=gate.BOUND_VERSION
            with self.subTest(mutate=mutate),self.assertRaises(HarnessError):policy.verify_accepted_queries(bad,events)

    def test_source_choice_confirms_new_query_in_same_existing_action(self):
        with TemporaryDirectory()as d:
            engine,_=self.make(d)
            action=self.action(engine.prepare(admit=False),'assess_source_need',decision='search_needed',
                proposition_quote='This exact quotation is absent from the delivered source.',retrieval_query='An initial unresolved source query')
            engine.step(action)
            prepared=engine.prepare(admit=False)
            choices=[b for b in prepared['manifest']['schema']['anyOf']if b['properties']['action']['const']=='choose_source_span']
            self.assertTrue(choices)
            self.assertIn('retrieval_query',choices[0]['properties']['args']['required'])
            corrected=self.action(prepared,'choose_source_span',retrieval_query='Notice fairness confirmed source decision')
            engine.step(corrected)
            approved=[row for row in engine.context()['source_gate'].values()if row['status']=='approved']
            self.assertEqual(len(approved),1)
            self.assertEqual(approved[0]['retrieval_query'],'Notice fairness confirmed source decision')
            policy.verify_accepted_queries(engine.context(),engine.events())

    def test_actual_tokenizer_short_batch_and_max_single_query_output_fit(self):
        from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
        from pipeline_v2.agent_harness.contracts import encode
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
        from pipeline_v2.tests.test_m6_adaptive import source
        root=Path(__file__).resolve().parents[4]
        transport=ModalQwenTransport(root/'cache/tokenizers/qwen36_27b_fp8',
            remote_factory=lambda:(_ for _ in()).throw(AssertionError('No provider')))
        input_policy=InputPolicy(transport,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',
            survey_completion_policy='model_controlled_v1',source_query_contract=gate.QUERY_CONTRACT)
        texts=['Prior notice is required.','A meaningful opportunity to respond is required.','The decision maker must consider relevant representations.']
        text='\n'.join(texts);tools=fixtures.PassageTools();tools.a=source('A',text)
        paragraphs=[{'handle':'paragraph-'+'1'*20,'span_bytes':[0,len(text)]}]
        tools.query_paragraphs=tuple(paragraphs)
        with TemporaryDirectory()as d:
            engine,_=self.make(d,tools,input_policy);prepared=engine.prepare(admit=False)
            spec=prepared['manifest']['cm_prompt_spec']
            self.assertEqual(transport.verify_frozen_request(encode(prepared['payload']),prepared['manifest']['schema'],spec)[1],prepared['input_tokens'])
            query=('Notice and a meaningful opportunity to respond before a decision; preserve applicable qualifications. '*4)[:240]
            segments=prepared['payload']['m6']['source_gate_segments'];items=[]
            for ref,row in segments.items():
                if not row.get('proposition_selectable',True) or row.get('negative_only'):continue
                paragraph_ref=row['paragraph_ref']
                items.append({'paragraph_ref':paragraph_ref,'proposition_ref':ref,'decision':'search_needed',
                    'attribution':'court','reason_code':'legal_proposition','context_complete':True,'retrieval_query':query})
            action={'action':'assess_source_needs','args':{'items':items}}
            support_refs=[item['proposition_ref']for item in items]
            for item in items:
                item['a_supports']=[{'role':'citation','span_ref':ref}for ref in support_refs]
                item['a_supports'].append({'role':'attribution','span_ref':support_refs[0]})
            self.assertTrue(Draft202012Validator(prepared['manifest']['schema']).is_valid(action))
            self.assertEqual(len(items),3)
            self.assertLessEqual(len(transport._tokenizer.encode(encode(action).decode()).ids),1024)
            # The new 448-token query allowance is independent of the 1024-token
            # whole structured response cap. One long item fits; three need the
            # existing smaller-batch/recovery route rather than a larger output cap.
            long_action=deepcopy(action)
            for item in long_action['args']['items']:item['retrieval_query']='word '*415
            self.assertTrue(Draft202012Validator(prepared['manifest']['schema']).is_valid(long_action))
            self.assertGreater(len(transport._tokenizer.encode(encode(long_action).decode()).ids),1024)
            long_action['args']['items']=long_action['args']['items'][:1]
            self.assertEqual(gate.validate_query_budget(long_action['args']['items'][0]['retrieval_query'])['input_tokens'],448)
            self.assertTrue(Draft202012Validator(prepared['manifest']['schema']).is_valid(long_action))
            self.assertLessEqual(len(transport._tokenizer.encode(encode(long_action).decode()).ids),1024)
            engine.step(action)
            self.assertEqual(len(engine.context()['source_gate']),3)
            policy.verify_accepted_queries(engine.context(),engine.events())
            self.assertEqual({row['paragraph_handle']for row in engine.context()['source_gate'].values()},
                             {row['handle']for row in paragraphs})

    def test_group_has_new_query_all_member_supports_and_strict_group_origin(self):
        _,context=self.context();events=self.origins(context);args=self.group(context)
        root=context['source_gate']['g1']
        self.assertIn('Justice Beta stated:',gate.query_text(root))
        with self.assertRaises(HarnessError):policy.verify_accepted_queries(context,events)
        events.extend([{'kind':'action_started','action_id':'group','action':{'action':'group_source_needs','args':args}},
            {'kind':'action_result','action_id':'group','status':'success','cm_context':deepcopy(context)}])
        policy.verify_accepted_queries(context,events)
        bad=deepcopy(context);bad['source_gate']['g1']['group_members'].reverse()
        with self.assertRaises(HarnessError):policy.verify_accepted_queries(bad,events)

    def test_revising_child_restores_ungrouped_query_and_invalidate_identity(self):
        _,context=self.context();original=deepcopy(context['source_gate']['g1']);events=self.origins(context)
        self.group(context);group_identity=survey_policy.decision_identity(context['source_gate']['g1'])
        survey_policy.revise(context,'g2')
        root=context['source_gate']['g1']
        self.assertEqual(root['retrieval_query'],original['retrieval_query'])
        self.assertEqual(root['a_supports'],original['a_supports']);self.assertNotIn('group_query_args',root)
        self.assertNotEqual(group_identity,survey_policy.decision_identity(root))
        policy.verify_accepted_queries(context,events)

    def test_oversized_group_not_automatically_repartitioned_or_truncated(self):
        _,context=self.context();self.group(context);before=deepcopy(context['source_gate']['g1'])
        gate.fit_query_permits(context,'000001.txt',lambda text:{'accepted':False,'input_tokens':99999})
        root=context['source_gate']['g1']
        self.assertEqual(root['status'],'unresolved');self.assertEqual(root['retrieval_query'],before['retrieval_query'])
        self.assertEqual(root['group_members'],before['group_members']);self.assertEqual(root['a_supports'],before['a_supports'])

    def test_equal_branch_one_vote_and_new_policy_has_no_legacy_fallback(self):
        _,context=self.context();row=context['source_gate']['g1'];source=gate.query_text(row)
        row['retrieval_query']=row['requested_args']['retrieval_query']=source
        texts,proof=policy.branches(row,source,policy.QUERY_SOURCE_POLICY)
        self.assertEqual(texts,{'source':source})
        need={'source_query_contract':gate.QUERY_CONTRACT,'retrieval_policy':policy.QUERY_SOURCE_POLICY,
              'retrieval_query':source,'retrieval_query_provenance':proof,'retrieval_branches':texts}
        self.assertEqual(policy.need_branches(need,source),(('source',source),))
        need.pop('retrieval_query');need['reason_query']=source
        with self.assertRaises(HarnessError):policy.need_branches(need,source)


def fixtures_model_view_fixture():
    from . import test_model_view
    return test_model_view.ModelViewTests().fixture()


if __name__=='__main__':main()
