"""Host protocol regressions on disposable scripted sources; no inference."""
from copy import deepcopy
import json
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2 import source_gate, survey_policy
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tool_repair import evidence_identity, bind_repair, guard_repair_fallback
from pipeline_v2.experiments.context_manager_v2.tests import test_survey_read_fit as fit_tests
from pipeline_v2.experiments.context_manager_v2.tests import test_context_request_runtime as context_tests
from pipeline_v2.experiments.context_manager_v2.tests import test_model_controlled_survey as model_tests
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as passage_tests
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen


class HostStallFixTests(unittest.TestCase):
    def test_union_replaces_only_context_placeholder_and_preserves_children(self):
        with TemporaryDirectory() as directory:
            engine,_=fit_tests.SurveyReadFitTests().make(directory,'First statement. Second statement.')
            engine.step(context_tests.ContextRequestRuntimeTests().request)
            def settle(packet):
                segments=packet['payload']['m6']['source_gate_segments']
                refs=[ref for ref,row in segments.items() if row['span_bytes'] in ([0,17],[17,34]) and not row.get('negative_only')]
                return choose(packet,'assess_source_needs',items=[choose(packet,'assess_source_need',
                    paragraph_ref=segments[ref]['paragraph_ref'],proposition_ref=ref,
                    decision='no_search_needed',context_complete=True,attribution='court',reason_code='facts',
                    reason='Protocol fixture accepts this primary span.')['args'] for ref in refs])
            engine.step(settle)
            context=engine.context()
            parent=next(row for row in context['source_gate'].values() if row.get('context_request'))
            self.assertEqual(parent['status'],'superseded')
            self.assertEqual(len(parent['replacement_refs']),2)
            self.assertEqual(context['survey']['context_requests'][0]['status'],'resolved')
            frozen=deepcopy(context);survey_policy.reconcile_context_requests(context)
            self.assertEqual(context,frozen)
            engine.step(lambda packet:choose(packet,'complete_source_survey',reason='The exact fixture spans are covered.'))
            engine.step(lambda packet:choose(packet,'finish_case_review',reason='complete_policy'))
            self.assertEqual(engine.state().final['stop_reason'],'complete')
            self.assertEqual(engine.state().final['unresolved_source_need_ids'],[])

    def test_coverage_ignores_deferred_support_and_other_revision(self):
        parent={'status':'unresolved','decision':'need_more_context','context_request':True,
                'source_hash':'a','paragraph_handle':'p','visible_span_bytes':[0,10],'decision_revision':2}
        child={'source_hash':'a','paragraph_handle':'p','decision':'no_search_needed',
               'status':'screened','proposition':{'span_bytes':[0,10]},'decision_revision':1}
        context={'source_gate':{'parent':parent,'child':child},'survey':{'context_requests':[]}}
        source_gate.reconcile_context_needs(context);self.assertEqual(parent['status'],'unresolved')
        child['decision_revision']=2;child['status']='deferred'
        source_gate.reconcile_context_needs(context);self.assertEqual(parent['status'],'unresolved')
        child['status']='screened';child['proposition']['span_bytes']=[0,9]
        child['a_supports']=[{'span_bytes':[9,10]}]
        source_gate.reconcile_context_needs(context);self.assertEqual(parent['status'],'unresolved')
        child['proposition']['span_bytes']=[0,10]
        source_gate.reconcile_context_needs(context);self.assertEqual(parent['replacement_refs'],['child'])

    def test_new_child_span_revisions_replace_revised_parent_via_explicit_lineage(self):
        with TemporaryDirectory() as directory:
            engine,_=fit_tests.SurveyReadFitTests().make(directory,'First statement. Second statement.')
            engine.step(context_tests.ContextRequestRuntimeTests().request)
            engine.step(lambda packet:choose(packet,'complete_source_survey',reason='Freeze this unresolved fixture target.'))
            closure=deepcopy(engine.context()['survey']['closures'][0])
            engine.step(lambda packet:choose(packet,'resume_source_survey',reason='Explicitly revise the unresolved fixture target.'))
            engine.step(lambda packet:choose(packet,'revise_source_need'))
            parent_ref=next(iter(engine.context()['source_gate']))
            parent=engine.context()['source_gate'][parent_ref]
            self.assertEqual(parent['decision_revision'],2)
            def settle(packet):
                segments=packet['payload']['m6']['source_gate_segments']
                refs=[ref for ref,row in segments.items() if row['span_bytes'] in ([0,17],[17,34]) and not row.get('negative_only')]
                return choose(packet,'assess_source_needs',items=[choose(packet,'assess_source_need',
                    paragraph_ref=segments[ref]['paragraph_ref'],proposition_ref=ref,
                    decision='no_search_needed',context_complete=True,attribution='court',reason_code='facts',
                    reason='Accepted primary child after the explicit parent revision.')['args'] for ref in refs])
            engine.step(settle)
            context=engine.context();parent=context['source_gate'][parent_ref]
            self.assertEqual(parent['status'],'superseded')
            children=[context['source_gate'][ref] for ref in parent['replacement_refs']]
            self.assertEqual([row['decision_revision'] for row in children],[1,1])
            identity={'source_need_ref':parent_ref,'stable_source_id':parent['stable_source_id'],'decision_revision':2,
                      'context_request_binding':parent['context_request_binding']}
            self.assertTrue(all(identity in row['replacement_context_parents'] for row in children))
            self.assertEqual(context['survey']['closures'][0],closure)

    def test_old_child_or_stale_parent_link_cannot_resolve_new_parent_revision(self):
        parent={'source_need_ref':'parent@r2','stable_source_id':'parent','decision_revision':2,
                'source_hash':'hash','paragraph_handle':'p','visible_span_bytes':[0,10],
                'decision':'need_more_context','status':'unresolved','context_request':True,
                'requires_replacement_lineage':True}
        child={'decision_revision':1,'source_hash':'hash','paragraph_handle':'p','decision':'no_search_needed',
               'status':'screened','proposition':{'span_bytes':[0,10]}}
        context={'source_gate':{'parent@r2':parent,'child':child},'survey':{'context_requests':[]}}
        source_gate.reconcile_context_needs(context)
        self.assertEqual(parent['status'],'unresolved')
        child['replacement_context_parents']=[{'source_need_ref':'parent','stable_source_id':'parent','decision_revision':1}]
        source_gate.reconcile_context_needs(context)
        self.assertEqual(parent['status'],'unresolved')
        child['replacement_context_parents']=[{'source_need_ref':'parent@r2','stable_source_id':'parent','decision_revision':2}]
        source_gate.reconcile_context_needs(context)
        self.assertEqual(parent['status'],'superseded')

    def test_new_context_generation_rejects_old_child_link_until_new_acceptance(self):
        def assessment(key,span,decision,binding):
            return {'source_need_ref':key,'source_hash':'hash','source_ref':'raw', 'paragraph_handle':'p',
                'paragraph_span_bytes':[0,10],'visible_span_bytes':span,'context_binding':binding,
                'paragraph':{'paragraph_coverage':'full','span_bytes':span},'reason':'Protocol lineage probe.',
                'decision':decision,'status':'unresolved' if decision=='need_more_context' else 'screened',
                'proposition':None if decision=='need_more_context' else {'span_bytes':span,'text':'source'},
                'settled_spans':[] if decision=='need_more_context' else [span],
                **({'context_request':True,'context_request_binding':binding} if decision=='need_more_context' else {})}
        context={'survey':survey_policy.initial(),'source_gate':{}}
        source_gate.commit_decision(context,assessment('parent',[0,10],'need_more_context','generation-one'))
        source_gate.commit_decision(context,assessment('left',[0,5],'no_search_needed','child-one'))
        source_gate.commit_decision(context,assessment('right',[5,10],'no_search_needed','child-two'))
        first_links=deepcopy(context['source_gate']['left']['replacement_context_parents'])
        # New evidence at the same parent ref/revision is a new context request.
        source_gate.commit_decision(context,assessment('parent',[0,10],'need_more_context','generation-two'))
        source_gate.reconcile_context_needs(context)
        self.assertEqual(context['source_gate']['parent']['status'],'unresolved')
        self.assertEqual(context['source_gate']['left']['replacement_context_parents'],first_links)
        source_gate.commit_decision(context,assessment('left',[0,5],'no_search_needed','child-new-one'))
        source_gate.reconcile_context_needs(context)
        self.assertEqual(context['source_gate']['parent']['status'],'unresolved')
        source_gate.commit_decision(context,assessment('right',[5,10],'no_search_needed','child-new-two'))
        survey_policy.reconcile_context_requests(context)
        self.assertEqual(context['source_gate']['parent']['status'],'superseded')
        self.assertEqual(context['survey']['context_requests'][1]['status'],'resolved')
        self.assertEqual(context['source_gate']['left']['replacement_context_parents'][0]['context_request_binding'],'generation-two')

    def test_valid_quote_context_keeps_independent_quotes_and_normalized_anchor(self):
        with TemporaryDirectory() as directory:
            engine,_=fit_tests.SurveyReadFitTests().make(directory,'First statement. Second statement.')
            def request(packet):
                action=context_tests.ContextRequestRuntimeTests().request(packet)
                action['args']['proposition_quote']='First  statement.'
                return action
            engine.step(request)
            row=next(iter(engine.context()['source_gate'].values()))
            self.assertEqual(row['selector_resolution']['status'],'bound')
            self.assertEqual(row['proposition']['text'],'First statement.')
            packet=engine.prepare(admit=False)
            self.assertTrue(any('proposition_quote' in str(branch) for branch in packet['manifest']['schema']['anyOf']))

    def test_invalid_quote_repetition_has_bounded_repair_without_paragraph_ban(self):
        with TemporaryDirectory() as directory:
            engine,_=fit_tests.SurveyReadFitTests().make(directory,'First statement. Second statement.')
            def wrong(packet):
                return choose(packet,'assess_source_need',decision='search_needed',proposition_quote='Absent literal statement.',
                    attribution='court',context_complete=True,sufficient_for_search=True,
                    reason_code='authority_reference',reason='Protocol fixture repeats a quote that is absent.')
            engine.step(wrong)
            self.assertEqual(next(iter(engine.context()['source_gate'].values()))['selector_resolution']['status'],'not_found')
            packet=engine.prepare();engine.reply(packet['request_id'],wrong(packet))
            self.assertEqual(engine.state().last_receipt['cm_tool_repair']['code'],'source_quote_not_found')
            packet=engine.prepare()
            self.assertTrue(any('proposition_quote' in str(branch) for branch in packet['manifest']['schema']['anyOf']))
            engine.reply(packet['request_id'],wrong(packet))
            self.assertEqual(engine.state().final['stop_reason'],'no_progress')

    def test_warn_repeated_batch_uses_durable_single_fallback(self):
        with TemporaryDirectory() as directory:
            engine,_=model_tests.ModelControlledSurveyTests().make(directory);engine.loop_guard_mode='warn'
            action=None
            for _ in range(2):
                packet=engine.prepare()
                single=choose(packet,'assess_source_need',decision='no_search_needed',context_complete=True,
                    attribution='court',reason_code='facts',reason='Protocol primary span only.')
                action=choose(packet,'assess_source_needs',items=[single['args'],single['args']])
                engine.reply(packet['request_id'],action)
            repair=engine.state().last_receipt['cm_tool_repair']
            self.assertFalse(repair['correction_allowed']);self.assertTrue(repair['retry_allowed'])
            self.assertEqual(repair['fallback'],'single_assessment')
            restored,_=model_tests.ModelControlledSurveyTests().make(directory)
            packet=restored.prepare(admit=False)
            self.assertNotIn('assess_source_needs',{tool['name'] for tool in packet['payload']['available_tools']})
            with self.assertRaises(HarnessError):guard_repair_fallback(restored._events(),action,packet['manifest'])
            restored.step(lambda packet:choose(packet,'assess_source_need',decision='no_search_needed',
                context_complete=True,attribution='court',reason_code='facts',reason='Use the offered single-span fallback.'))
            self.assertIsNone(restored.state().final)
            self.assertEqual(len(restored.context()['source_gate']),1)

    def test_repair_evidence_identity_is_pack_order_invariant(self):
        a={'case_id':'A','source_hash':'s','span_bytes':[0,4],'text':'abcd','ref':'x'}
        b={**a,'span_bytes':[0,2],'text':'ab','ref':'y'}
        c={**a,'span_bytes':[2,4],'text':'cd','ref':'z'}
        self.assertEqual(evidence_identity({'excerpts':[a]}),evidence_identity({'excerpts':[c,b,b]}))

    def test_repair_explicit_target_survives_repacking_but_unselected_windows_differ(self):
        full={'case_id':'A','source_hash':'s','span_bytes':[0,6],'text':'abcdef','ref':'raw-full'}
        left={**full,'span_bytes':[0,3],'text':'abc','ref':'raw-left'}
        right={**full,'span_bytes':[3,6],'text':'def','ref':'raw-right'}
        def manifest(ref,span,rows):
            return {'context':{'source_gate':{},'need_id':None,'candidate_id':None},'excerpts':rows,
                'dispatch_m6':{'a_paragraphs':{ref:{'source_hash':'s','paragraph_handle':'p','span_bytes':span}},
                    'source_gate_segments':{'literal':{'paragraph_ref':ref,'span_bytes':[0,2]}}}}
        first=manifest('p@0:6',[0,6],[full]);second=manifest('p@0:3',[0,3],[right,left])
        feedback={'tool':'assess_source_need','code':'source_quote_not_found','fields':['proposition_quote'], 'hint':'correct','refs':{}}
        def scoped(m,ref,quote=None):
            args={'paragraph_ref':ref,'decision':'search_needed','reason':'irrelevant explanation'}
            if quote is not None:args['proposition_quote']=quote
            return bind_repair([],feedback,m,{'action':'assess_source_need','args':args})['scope']
        self.assertEqual(scoped(first,'p@0:6','Absent   quote'),scoped(second,'p@0:3','Absent quote'))
        self.assertNotEqual(scoped(first,'p@0:6'),scoped(second,'p@0:3'))
        self.assertNotEqual(scoped(first,'p@0:6','Absent quote'),scoped(first,'p@0:6','ABSENT quote'))

    def test_b_attribution_can_be_revisited_after_identity(self):
        with TemporaryDirectory() as directory:
            helper=passage_tests.PassageReviewTests();engine,_=helper.make_engine(directory)
            engine.identity_check_enabled=True
            helper.start(engine);helper.survey_then_open(engine,'B_A')
            for _ in range(2):engine.step(lambda packet:choose(packet,'read_passage_attribution'))
            engine.step(lambda packet:choose(packet,'read_candidate_identity'))
            before=deepcopy(engine._runtime.delivered)
            packet=engine.prepare(admit=False)
            self.assertIn('read_passage_attribution',{tool['name'] for tool in packet['payload']['available_tools']})
            engine.step(lambda packet:choose(packet,'read_passage_attribution'))
            reread=engine.prepare(admit=False)
            target=engine.context()['passage_session']['extra_target']
            self.assertEqual(target['read_mode'],'revisit')
            self.assertEqual(target['requested_span'],[1120,4380])
            self.assertTrue(any(row['case_id']=='B_A' and row['span_bytes']==[1120,2320] for row in reread['manifest']['excerpts']))
            self.assertEqual({key:survey_policy.union(spans) for key,spans in engine._runtime.delivered.items()},
                             {key:survey_policy.union(spans) for key,spans in before.items()})

    def test_b_attribution_subdivision_continues_after_identity_and_restart(self):
        with TemporaryDirectory() as directory:
            helper=passage_tests.PassageReviewTests();engine,tools=helper.make_engine(directory)
            engine.identity_check_enabled=True;helper.start(engine);helper.survey_then_open(engine,'B_A')
            engine.step(lambda packet:choose(packet,'read_passage_attribution'))
            original=engine.harness.count_tokens
            def bounded(body):
                packet=json.loads(body)
                oversized=any(row['case_id']=='B_A' and row['span_bytes'][0]>0 and len(row['text'].encode())>300
                              for row in packet.get('excerpts',[]))
                return 9000 if oversized else original(body)
            engine.harness.count_tokens=bounded
            first=engine.prepare(admit=False)
            self.assertTrue(any(list(row['span_bytes'])==[1120,1300] for row in first['manifest']['excerpts']),
                            [(row['case_id'],row['span_bytes']) for row in first['manifest']['excerpts']])
            engine.step(lambda packet:choose(packet,'continue_raw_evidence'))
            continued=engine.prepare(admit=False)
            self.assertTrue(any(list(row['span_bytes'])==[1300,1480] for row in continued['manifest']['excerpts']))
            engine.step(lambda packet:choose(packet,'read_candidate_identity'))
            engine.step(lambda packet:choose(packet,'read_passage_attribution'))
            restored,_=helper.make_engine(directory,tools=tools)
            restored.identity_check_enabled=True;restored.harness.count_tokens=bounded
            resumed=restored.prepare(admit=False)
            self.assertTrue(any(row['case_id']=='B_A' and list(row['span_bytes'])==[1480,1660] for row in resumed['manifest']['excerpts']))
            self.assertEqual(restored.context()['candidate_conclusions'] if 'candidate_conclusions' in restored.context() else {},{})

    def test_same_group_root_is_not_offered_or_executed(self):
        with TemporaryDirectory() as directory:
            engine,tools=model_tests.ModelControlledSurveyTests().make(directory)
            engine.step(lambda packet:screen(packet,tools.a.text))
            engine.step(lambda packet:choose(packet,'select_source_group_root'))
            packet=engine.prepare(admit=False);context=engine.context()
            self.assertNotIn('select_source_group_root',{tool['name'] for tool in packet['payload']['available_tools']})
            with self.assertRaises(HarnessError):
                engine._execute_survey_action(context,engine._state(),'select_source_group_root',
                    {'source_need_ref':context['survey']['group_root']},packet['manifest'],'no-op-probe')
            self.assertEqual(context,engine.context())

    def test_repair_terminal_preserves_validated_supported_selection(self):
        with TemporaryDirectory() as directory:
            helper=passage_tests.PassageReviewTests();engine,_=helper.make_engine(directory)
            helper.start(engine);opened,_=helper.survey_then_open(engine,'B_A')
            engine.step({'action':'conclude_candidate','args':helper.conclusion(opened,'select')})
            state=engine._state();before=engine.events()
            final=engine.harness._repair_final(state)
            self.assertEqual(final['stop_reason'],'no_progress')
            self.assertEqual(final['prediction'],['B_A'])
            self.assertEqual(final['selection_status'],'selected')
            self.assertEqual(set(final['prediction_assessment_ids']),set(state.active_assessments.values()))
            self.assertEqual(final['review_status'],'partial_tool_input_rejection')
            self.assertEqual(engine.events(),before)
            engine.harness.selector=lambda snapshot:{'invalid':'selector-shape'}
            invalid=engine.harness._repair_final(state)
            self.assertTrue(invalid['selection_validation_failed'])
            self.assertIsNone(invalid['prediction'])

    def test_selector_ambiguity_and_no_selector_are_truthful(self):
        with TemporaryDirectory() as directory:
            engine,_=fit_tests.SurveyReadFitTests().make(directory,'Repeated sentence. Repeated sentence.')
            packet=engine.prepare(admit=False)
            payload=context_tests.ContextRequestRuntimeTests().canonical(packet,engine)
            action=context_tests.ContextRequestRuntimeTests().request(packet)
            row=source_gate.evaluate_bound(payload,action['args'],engine.harness.query_paragraphs)
            self.assertEqual(row['selector_resolution']['status'],'none')
            action['args']['proposition_quote']='Repeated sentence.'
            row=source_gate.evaluate_bound(payload,action['args'],engine.harness.query_paragraphs)
            self.assertEqual(row['selector_resolution']['status'],'ambiguous')
            self.assertIsNone(row['proposition'])
            self.assertEqual(row['status'],'unresolved')


if __name__=='__main__':unittest.main()
