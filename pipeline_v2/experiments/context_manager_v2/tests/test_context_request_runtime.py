"""Durable context requests are navigation obligations, never assessments."""
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, encode
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import test_survey_read_fit as fixtures


class ContextRequestRuntimeTests(unittest.TestCase):
    def canonical(self,prepared,engine):
        payload=deepcopy(prepared['payload'])
        payload['m6']=deepcopy(prepared['manifest']['dispatch_m6'])
        payload['excerpts']=deepcopy(prepared['manifest']['excerpts'])
        payload['current_payload_source_refs']=[row['ref'] for row in payload['excerpts']]
        payload['query_source_hash']=engine.harness.identity.query_source_hash
        return payload

    def request(self, prepared):
        action = choose(prepared,'assess_source_need',decision='need_more_context',attribution='unknown',
            reason_code='attribution_unclear',reason='The visible source does not establish the speaker or complete condition.',
            context_complete=False,missing_context='Need surrounding source text, without deciding its meaning.')
        action['args'].pop('proposition_ref',None)
        return action

    def test_firstclass_request_expands_before_admission_and_survives_restart(self):
        with TemporaryDirectory() as directory:
            helper=fixtures.SurveyReadFitTests()
            engine,_=helper.make(directory)
            original=engine.step(self.request)
            row=next(iter(engine.context()['source_gate'].values()))
            self.assertTrue(row['context_request'])
            self.assertEqual(row['status'],'unresolved')
            self.assertEqual(row['settled_spans'],[])
            self.assertNotIn('quote',row['validation_message'])
            before=engine.events(); context=engine.context()
            expanded=engine.prepare(admit=False)
            offered=expanded['manifest']['dispatch_m6']['survey_read']['offered_span']
            self.assertEqual(offered[0],0)
            self.assertGreater(offered[1],original['manifest']['dispatch_m6']['survey_read']['offered_span'][1])
            self.assertEqual(engine.events(),before)
            self.assertEqual(engine.context(),context)
            self.assertEqual(expanded['input_tokens'],engine.harness._count(encode(expanded['payload'])))
            admitted=engine.prepare()
            self.assertEqual(admitted['payload'],expanded['payload'])
            self.assertEqual(engine.context()['survey']['context_requests'][-1]['status'],'offered')
            restored,_=helper.make(directory)
            self.assertEqual(restored.context(),engine.context())
            self.assertEqual(source_gate._settled_spans(restored.context()),{})

    def test_exhausted_same_evidence_cannot_repeat_request_with_new_reason(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory,'Short complete original source paragraph.')
            first=engine.step(self.request)
            prepared=engine.prepare(admit=False)
            self.assertEqual(prepared['payload']['m6']['source_context_request']['status'],'blocked')
            for branch in prepared['manifest']['schema']['anyOf']:
                fields=branch['properties']['args'].get('properties',{})
                if not {'proposition_ref','proposition_quote'} & fields.keys():
                    self.assertNotIn('need_more_context',fields.get('decision',{}).get('enum',[]))
            self.assertNotIn('requested_context_bindings',prepared['payload']['m6'])
            self.assertTrue(prepared['manifest']['dispatch_m6']['requested_context_bindings'])
            payload=deepcopy(prepared['payload'])
            payload['m6']=deepcopy(prepared['manifest']['dispatch_m6'])
            payload['excerpts']=deepcopy(prepared['manifest']['excerpts'])
            payload['current_payload_source_refs']=[row['ref'] for row in payload['excerpts']]
            payload['query_source_hash']=engine.harness.identity.query_source_hash
            args=deepcopy(next(iter(engine.context()['source_gate'].values()))['requested_args'])
            args['reason']='A differently worded reason cannot create new evidence.'
            with self.assertRaisesRegex(HarnessError,'already requested'):
                source_gate.evaluate_bound(payload,args,engine.harness.query_paragraphs)
            self.assertTrue({t['name'] for t in payload['available_tools']} & {'read_survey_region','complete_source_survey'})
            self.assertEqual(source_gate._settled_spans(engine.context()),{})

    def test_automatic_scope_refills_past_old_packet_end(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory)
            first=engine.step(lambda p: choose(p,'assess_source_need',decision='no_search_needed',
                attribution='court',reason_code='facts',reason='Only these visible bytes are settled.',
                context_complete=True))
            prepared=engine.prepare(admit=False)
            read=prepared['manifest']['dispatch_m6']['survey_read']
            self.assertGreater(read['offered_span'][1],first['manifest']['dispatch_m6']['survey_read']['offered_span'][1])
            self.assertEqual(read['logical_scope'][1],len(engine.harness.m3.a.text.encode()))

    def test_distinct_anchors_in_same_evidence_batch_keep_independent_requests(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory)
            prepared=engine.prepare(admit=False)
            payload=self.canonical(prepared,engine)
            selected=[(ref,row) for ref,row in payload['m6']['source_gate_segments'].items()
                      if row.get('proposition_selectable',True) and not row.get('negative_only')][:2]
            self.assertEqual(len(selected),2)
            items=[{'paragraph_ref':row['paragraph_ref'],'proposition_ref':ref,'decision':'need_more_context',
                    'attribution':'unknown','reason_code':'attribution_unclear','reason':'Need the surrounding speaker.',
                    'context_complete':False} for ref,row in selected]
            assessments=source_gate.evaluate_batch(payload,items,engine.harness.query_paragraphs)
            context=engine.context()
            for assessment in assessments: source_gate.commit_decision(context,assessment)
            self.assertEqual(len(context['survey']['context_requests']),2)
            self.assertNotEqual(assessments[0]['context_request_binding'],assessments[1]['context_request_binding'])
            self.assertTrue(all(row['proposition'] for row in assessments))

    def test_new_adjacent_source_evidence_allows_same_anchor_context_request(self):
        from pipeline_v2.agent_harness.evidence import source_record
        from pipeline_v2.agent_harness.contracts import SourceExcerpt
        from hashlib import sha256
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory)
            original=engine.step(self.request)
            payload=self.canonical(original,engine)
            previous=next(iter(engine.context()['source_gate'].values()))
            args=deepcopy(previous['requested_args'])
            payload['m6']['requested_context_bindings']=[previous['context_request_binding']]
            raw=engine.store.raw_reader('A'); left=original['manifest']['excerpts'][0]['span_bytes'][1]
            text=raw[left:].decode()
            row=source_record(SourceExcerpt('A',engine.harness.identity.query_source_hash,(left,len(raw)),text,
                sha256(text.encode()).hexdigest()))
            payload['excerpts'].append(row); payload['current_payload_source_refs'].append(row['ref'])
            assessment=source_gate.evaluate_bound(payload,args,engine.harness.query_paragraphs)
            self.assertNotEqual(assessment['context_request_binding'],previous['context_request_binding'])
            self.assertTrue(assessment['context_request'])
            context=engine.context()
            source_gate.commit_decision(context,assessment)
            self.assertEqual(len(context['survey']['context_requests']),2)

    def test_explicit_tail_request_expands_backward_for_attribution(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory)
            initial=engine.prepare(admit=False)
            target=initial['payload']['m6']['survey_browser']['map']['items'][1]
            engine.step(lambda p: choose(p,'read_survey_region',region_ref=target['region_ref']))
            tail=engine.step(self.request)
            requested=tail['manifest']['dispatch_m6']['survey_read']['offered_span']
            expanded=engine.prepare(admit=False)['manifest']['dispatch_m6']['survey_read']['offered_span']
            self.assertLess(expanded[0],requested[0])
            self.assertEqual(expanded[1],requested[1])

    def test_explicit_subspan_stays_bounded_until_model_requests_context(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory)
            initial=engine.prepare(admit=False)
            target=initial['payload']['m6']['survey_browser']['map']['items'][0]
            engine.step(lambda p: choose(p,'read_survey_region',region_ref=target['region_ref']))
            explicit=engine.step(lambda p: choose(p,'assess_source_need',decision='no_search_needed',
                attribution='court',reason_code='facts',reason='Only the selected literal source span is settled.',
                context_complete=True))
            prepared=engine.prepare(admit=False)
            read=prepared['manifest']['dispatch_m6']['survey_read']
            self.assertEqual(read['origin'],'explicit')
            self.assertEqual(read['logical_scope'],target['span_bytes'])
            self.assertLessEqual(read['offered_span'][1],target['span_bytes'][1])

    def test_context_request_unfit_leaves_pending_obligation_and_no_admission(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory,'é漢🙂 source conditions. '*80)
            engine.step(self.request)
            before=engine.events(); context=engine.context()
            engine.harness.count_tokens=lambda body:9000
            result=engine.prepare()
            self.assertEqual(result['status'],'unfit')
            self.assertFalse(result['admitted'])
            self.assertEqual(engine.events(),before)
            self.assertEqual(engine.context(),context)
            self.assertEqual(context['survey']['context_requests'][-1]['status'],'pending')

    def test_closed_survey_does_not_automatically_fulfill_pending_request(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory)
            engine.step(self.request)
            # Exercise the legal safe phase transition with pending context
            # directly; a normal next prepare may already offer the expansion.
            context=engine.context(); state=engine._state()
            from pipeline_v2.experiments.context_manager_v2 import survey_policy
            survey_policy.close(engine,context,'Further reading is unnecessary for this explicit survey closure.','closure-probe')
            closure=deepcopy(context['survey']['closures'][-1])
            self.assertIsNone(engine._context_request_read(state,context,None))
            self.assertEqual(context['survey']['context_requests'][-1]['status'],'pending')
            context['survey'].update(phase='survey',completion=None)
            view,packet=engine._context_request_read(state,context,None)
            self.assertGreater(view['survey_read']['offered_span'][1],context['survey']['context_requests'][-1]['evidence_span'][1])
            self.assertEqual(context['survey']['closures'][-1],closure)

    def test_automatic_refill_honors_skip_but_manual_hidden_read_remains_available(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory)
            initial=engine.prepare(admit=False)
            skipped=initial['payload']['m6']['survey_browser']['map']['items'][0]
            engine.step(lambda p: choose(p,'skip_source_region',region_ref=skipped['region_ref'],
                reason='Intentionally leave this original interval unassessed.'))
            prepared=engine.prepare(admit=False)
            read=prepared['manifest']['dispatch_m6']['survey_read']
            self.assertEqual(read['offered_span'][0],skipped['span_bytes'][1])
            hidden=next(row for row in prepared['payload']['m6']['survey_browser']['hidden']['items']
                        if row['span_bytes']==skipped['span_bytes'])
            engine.step(lambda p: choose(p,'read_survey_region',region_ref=hidden['region_ref']))
            manual=engine.prepare(admit=False)['manifest']['dispatch_m6']['survey_read']
            self.assertEqual(manual['offered_span'],skipped['span_bytes'])
            self.assertEqual(manual['origin'],'explicit')
            self.assertFalse(engine.context().get('source_gate'))

    def test_whole_source_skip_is_intentional_browser_only_and_hidden_read_works(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory,'A short original source paragraph.')
            first=engine.prepare(admit=False)
            target=first['payload']['m6']['survey_browser']['map']['items'][0]
            engine.step(lambda p: choose(p,'skip_source_region',region_ref=target['region_ref'],
                reason='Intentionally skip this entire source interval.'))
            prepared=engine.prepare(admit=False)
            self.assertEqual(prepared['payload']['excerpts'],[])
            self.assertEqual(prepared['payload']['m6']['survey_browser']['map']['total'],0)
            names={row['name'] for row in prepared['payload']['available_tools']}
            self.assertIn('complete_source_survey',names)
            self.assertNotIn('assess_source_need',names)
            self.assertNotIn('assess_source_needs',names)
            hidden=prepared['payload']['m6']['survey_browser']['hidden']['items'][0]
            engine.step(lambda p: choose(p,'read_survey_region',region_ref=hidden['region_ref']))
            manual=engine.prepare(admit=False)
            self.assertEqual(manual['manifest']['dispatch_m6']['survey_read']['offered_span'],target['span_bytes'])
            self.assertTrue(manual['payload']['excerpts'])
            self.assertFalse(engine.context().get('source_gate'))

    def test_explicit_skip_blocks_pending_context_obligation_without_settling_it(self):
        with TemporaryDirectory() as directory:
            engine,_=fixtures.SurveyReadFitTests().make(directory,'A short original source paragraph.')
            prepared=engine.step(self.request)
            context=engine.context()
            ref=next(ref for ref,target in prepared['manifest']['handles'].items()
                     if target['kind']=='survey_region')
            engine._execute_survey_action(context,engine._state(),'skip_source_region',
                {'region_ref':ref,'reason':'Explicitly skip this requested unresolved target.'},
                prepared['manifest'],'skip-pending-probe')
            request=context['survey']['context_requests'][-1]
            self.assertEqual(request['status'],'blocked')
            self.assertEqual(request['blocker'],'context_target_explicitly_skipped')
            self.assertIsNone(engine._context_request_read(engine._state(),context,None))
            self.assertEqual(source_gate._settled_spans(context),{})


