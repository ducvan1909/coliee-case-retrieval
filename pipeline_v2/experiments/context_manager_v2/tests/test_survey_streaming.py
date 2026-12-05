"""Engine integration: exact-source packets, continuation and unresolved parking."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, encode
from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixture
from pipeline_v2.tests.test_m6_adaptive import source


def make(directory, texts, **options):
    tools = fixture.PassageTools()
    tools.a = source('A', '\n'.join(texts))
    paragraphs, cursor = [], 0
    for i, text in enumerate(texts):
        end = cursor + len(text.encode())
        paragraphs.append({'handle': f'p{i+1:06}', 'span_bytes': [cursor, end]})
        cursor = end + 1
    tools.query_paragraphs = tuple(paragraphs)
    constructor = engine_module.Engine
    with patch.object(fixture, 'Engine', side_effect=lambda *a, **kw: constructor(
            *a, **kw, survey_completion_policy='model_controlled_v1', **options)):
        engine, _ = fixture.PassageReviewTests().make_engine(directory, tools=tools)
    engine.survey_first = True
    engine.identity_check_enabled = True
    return engine, tools


def raw_limit(engine, cap):
    original = engine.harness.count_tokens
    def count(body):
        payload = json.loads(body)
        size = sum(len(row['text'].encode()) for row in payload.get('excerpts', []))
        return 9000 if size > cap else original(body)
    engine.harness.count_tokens = count


def negative(prepared, paragraph=None):
    paragraph=paragraph or next(iter(prepared['payload']['m6']['a_paragraphs']))
    segment=next(ref for ref,row in prepared['payload']['m6']['source_gate_segments'].items()
                 if row['paragraph_ref']==paragraph and row.get('proposition_selectable',True)
                 and not row.get('negative_only'))
    return choose(prepared, 'assess_source_need', decision='no_search_needed',
                  attribution='court', reason_code='facts', reason='This exact visible statement is factual.',
                  context_complete=True, paragraph_ref=paragraph,proposition_ref=segment)


class SurveyStreamingTests(unittest.TestCase):
    def test_context_guard_still_rejects_unrelated_drift_before_action(self):
        with TemporaryDirectory() as directory:
            engine,_=make(directory,['A factual statement.'],survey_pack_mode='multi_span_v1')
            packet=engine.prepare()
            engine.reply(packet['request_id'],negative(packet))
            context=engine.context();context['unrelated_drift']=True
            with patch.object(engine,'context',return_value=context):
                with self.assertRaisesRegex(HarnessError,'Context changed since admission'):
                    engine.execute_pending()
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'],0)

    def test_finished_multi_packet_clear_survives_next_single_admission_and_restore(self):
        texts=['First factual statement.','Second factual statement.','Third factual statement.']
        opts={'survey_pack_mode':'multi_span_v1','survey_read_order':'mechanical_need_observe_v1'}
        with TemporaryDirectory() as directory:
            engine,_=make(directory,texts,**opts)
            p=engine.prepare(admit=False)
            items=[negative(p,ref)['args'] for ref in p['payload']['m6']['a_paragraphs']]
            self.assertEqual(len(items),2)
            engine.step({'action':'assess_source_needs','args':{'items':items}})
            self.assertEqual(len(engine.context()['survey_packet_pending']),2)
            before=engine.events()
            preview=engine.prepare(admit=False)
            self.assertEqual(engine.events(),before)
            self.assertEqual(preview['manifest']['context']['survey_packet_pending'],[])
            admitted=engine.prepare()
            # This checks the exact guard which failed at live B request 13.
            frozen=engine._manifest(engine.state().in_flight)
            self.assertEqual(engine.context(),frozen['context'])
            restored,_=make(directory,texts,**opts)
            self.assertEqual(restored.context(),frozen['context'])
            restored.reply(admitted['request_id'],negative(admitted))
            restored.execute_pending()
            self.assertEqual(restored.state().usage()['actions'],2)
            self.assertEqual(restored.inspect()['source_survey']['coverage']['unassessed_bytes'],0)
            self.assertEqual(restored.context()['survey_packet_pending'],[])

    def test_finished_multi_packet_is_replaced_by_new_packet_without_losing_clear(self):
        texts=['First statement.','Second statement.','Third statement.','Fourth statement.']
        opts={'survey_pack_mode':'multi_span_v1','survey_read_order':'mechanical_priority_v1'}
        with TemporaryDirectory() as directory:
            engine,_=make(directory,texts,**opts)
            for expected in (texts[:2],texts[2:]):
                p=engine.prepare(admit=False)
                self.assertEqual([r['text'] for r in p['payload']['excerpts']],expected)
                items=[negative(p,ref)['args'] for ref in p['payload']['m6']['a_paragraphs']]
                engine.step({'action':'assess_source_needs','args':{'items':items}})
            self.assertEqual(engine.inspect()['source_survey']['coverage']['unassessed_bytes'],0)

    def test_literal_lead_in_survives_a_later_read_in_the_same_paragraph(self):
        text='The judge stated:\nFirst quoted sentence. Second quoted sentence.'
        start=len('The judge stated:\nFirst quoted sentence. '.encode())
        with TemporaryDirectory() as directory:
            engine,_=make(directory,[text],survey_boundary_policy='sentence_v1')
            view,packet=engine._fit_model_survey_read(engine.state(),engine.context(),
                [start,len(text.encode())],logical_scope=[start,len(text.encode())])
            self.assertEqual(view['survey_context_spans'],[[0,len('The judge stated:'.encode())]])
            excerpts=packet[0]['excerpts']
            self.assertIn('The judge stated:',[row['text'] for row in excerpts])
            self.assertIn('Second quoted sentence.',[row['text'] for row in excerpts])

    def test_optional_catalog_cannot_force_a_fitting_sentence_into_fragments(self):
        text='A condition; '+ 'applies '*180+'here.'
        with TemporaryDirectory() as directory:
            engine,_=make(directory,[text,'Another factual statement.'],survey_boundary_policy='sentence_v1')
            original=engine.harness.count_tokens
            def count(body):
                payload=json.loads(body)
                rows=payload.get('excerpts',[])
                full=any(row['text']==text for row in rows)
                minimal=payload.get('last_action_feedback',{}).get('source_catalog_scope')
                return 9000 if full and not minimal else original(body)
            engine.harness.count_tokens=count
            packet=engine.prepare(admit=False)
            self.assertEqual(packet['payload']['excerpts'][0]['text'],text)
            self.assertFalse(packet['manifest']['dispatch_m6']['survey_read']['missing_suffix'])
            self.assertIn('source_catalog_scope',packet['payload']['last_action_feedback'])
            engine.step(negative)
            following=engine.prepare(admit=False)
            self.assertIn('survey_browser',following['payload']['m6'])
            self.assertIn('Another factual statement.',[r['text'] for r in following['payload']['excerpts']])

    def test_unfit_atomic_word_parks_without_overflow_or_stopping_other_work(self):
        texts=['X'*2000,'Other factual statement.']
        with TemporaryDirectory() as directory:
            engine,_=make(directory,texts,survey_boundary_policy='sentence_v1')
            raw_limit(engine,250)
            before=deepcopy(engine.context())
            p=engine.prepare(admit=False)
            self.assertEqual(p['status'],'ready')
            self.assertEqual(engine.context(),before)
            self.assertIn(texts[1],[r['text'] for r in p['payload']['excerpts']])
            engine.prepare()
            self.assertEqual(engine.context()['survey']['deferred_regions'][0]['span_bytes'],[0,2000])
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'],0)
            self.assertFalse(engine.state().final)

    def test_batch_validation_is_atomic_for_last_invalid_item(self):
        with TemporaryDirectory() as directory:
            engine,_=make(directory,['First factual statement.','Second factual statement.'],
                          survey_pack_mode='multi_span_v1')
            p=engine.prepare(admit=False)
            refs=list(p['payload']['m6']['a_paragraphs'])
            self.assertEqual(len(refs),2)
            first=negative(p,refs[0])['args'];second=negative(p,refs[1])['args']
            second['proposition_ref']=first['proposition_ref']
            engine.step({'action':'assess_source_needs','args':{'items':[first,second]}})
            self.assertEqual(engine.context().get('source_gate',{}),{})
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'],0)
            self.assertTrue(engine.state().last_receipt.get('cm_tool_repair'))

    def test_valid_batch_settles_only_its_own_source_spans(self):
        texts=['First factual statement.','Second factual statement.','Third factual statement.']
        with TemporaryDirectory() as directory:
            engine,_=make(directory,texts,survey_pack_mode='multi_span_v1')
            p=engine.prepare(admit=False)
            items=[negative(p,ref)['args'] for ref in p['payload']['m6']['a_paragraphs']]
            engine.step({'action':'assess_source_needs','args':{'items':items}})
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'],
                             len(texts[0].encode())+len(texts[1].encode()))
            following=engine.prepare(admit=False)
            self.assertIn(texts[2],[r['text'] for r in following['payload']['excerpts']])

    def test_multi_packet_retains_second_peer_until_assessed_and_restores(self):
        texts = ['First factual statement.', 'Second factual statement.', 'Third factual statement.']
        options = {'survey_pack_mode': 'multi_span_v1', 'survey_read_order': 'mechanical_priority_v1'}
        with TemporaryDirectory() as directory:
            engine, tools = make(directory, texts, **options)
            before = engine.events()
            packet = engine.prepare(admit=False)
            self.assertEqual(len(packet['payload']['excerpts']), 2)
            self.assertEqual(engine.events(), before)
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'], 0)
            engine.step(negative)
            second = engine.prepare(admit=False)
            self.assertIn(texts[1], [r['text'] for r in second['payload']['excerpts']])
            self.assertNotIn(texts[2], [r['text'] for r in second['payload']['excerpts']])
            restored, _ = make(directory, texts, **options)
            self.assertEqual(restored.prepare(admit=False)['payload'], second['payload'])
            engine.step(negative)
            third = engine.prepare(admit=False)
            self.assertIn(texts[2], [r['text'] for r in third['payload']['excerpts']])

    def test_whole_sentence_larger_than_soft_target_is_preserved(self):
        text = 'A ' + 'condition ' * 180 + 'applies.'
        with TemporaryDirectory() as directory:
            engine, _ = make(directory, [text], survey_boundary_policy='sentence_v1')
            p = engine.prepare(admit=False)
            self.assertEqual(p['payload']['excerpts'][0]['text'], text)
            self.assertGreater(len(text.encode()), 1024)
            self.assertNotIn('long_sentence_draft', engine.context()['survey'])

    def test_long_sentence_continues_without_assessing_and_can_park(self):
        text = 'A long clause; ' + 'condition ' * 150 + 'applies.'
        texts = [text, 'Other factual statement.']
        opts = {'survey_boundary_policy': 'sentence_v1'}
        with TemporaryDirectory() as directory:
            engine, tools = make(directory, texts, **opts)
            raw_limit(engine, 250)
            first = engine.prepare(admit=False)
            read = first['manifest']['dispatch_m6']['survey_read']
            self.assertLess(read['offered_span'][1], len(text.encode()))
            self.assertTrue(read['missing_suffix'])
            self.assertIn('continue_long_source', {t['name'] for t in first['payload']['available_tools']})
            before = deepcopy(engine.context())
            self.assertNotIn('long_sentence_draft', before['survey'])  # preview is pure
            engine.step(lambda p: choose(p, 'continue_long_source', note='Provisional fragment only.',
                pending_conditions=['Read the remaining conditions.'], attribution='unknown',
                source_refs=[p['payload']['excerpts'][0]['ref']]))
            after = engine.prepare(admit=False)
            new_read = after['manifest']['dispatch_m6']['survey_read']
            self.assertEqual(new_read['offered_span'][0], read['offered_span'][1])
            self.assertGreater(new_read['offered_span'][1], new_read['offered_span'][0])
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'], 0)
            restored, _ = make(directory, texts, **opts)
            raw_limit(restored, 250)
            self.assertEqual(restored.prepare(admit=False)['payload'], after['payload'])
            engine.step(lambda p: choose(p, 'park_long_source', reason='The relationship remains unresolved.'))
            following = engine.prepare(admit=False)
            self.assertIn(texts[1], [r['text'] for r in following['payload']['excerpts']])
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'], 0)
            self.assertEqual(engine.inspect()['source_survey']['coverage']['deferred_region_count'], 1)
            self.assertNotIn('search_cases_by_issue', {t['name'] for t in following['payload']['available_tools']})

    def test_rendered_real_tokenizer_packet_and_boundary_caps(self):
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
        from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
        with TemporaryDirectory() as directory:
            root = Path(directory)
            text = 'A ' + 'condition ' * 12000 + 'applies.'
            engine, _ = make(root/'session', [text, 'Another statement.'],
                             survey_boundary_policy='sentence_v1', survey_pack_mode='multi_span_v1')
            assets = Path(__file__).resolve().parents[4]/'cache/tokenizers/qwen36_27b_fp8'
            self.assertTrue((assets/'tokenizer.json').exists(), 'Pinned local tokenizer is required')
            transport = ModalQwenTransport(assets, remote_factory=lambda: self.fail('No providers'))
            engine.harness.count_tokens = transport.count_tokens
            engine.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v1',
                instruction_profile='phase_instructions_v1', survey_completion_policy='model_controlled_v1')
            packet = engine.prepare(admit=False)
            spec = packet['manifest']['cm_prompt_spec']
            self.assertLessEqual(spec['input_tokens'], engine.harness.budget.max_payload_tokens)
            self.assertLessEqual(spec['input_tokens'] + engine.harness.budget.max_output_tokens, 12288)
            transport.verify_frozen_request(encode(packet['payload']), packet['manifest']['schema'], spec)
            self.assertTrue(packet['manifest']['dispatch_m6']['survey_read']['missing_suffix'])
            first_end=packet['manifest']['dispatch_m6']['survey_read']['offered_span'][1]
            engine.step(lambda p: choose(p,'continue_long_source',note='Provisional reading.',
                pending_conditions=['Unfinished sentence.'],attribution='unknown',
                source_refs=[p['payload']['excerpts'][0]['ref']]))
            next_packet=engine.prepare(admit=False)
            self.assertEqual(next_packet['manifest']['dispatch_m6']['survey_read']['offered_span'][0],first_end)
            self.assertLessEqual(next_packet['input_tokens'],engine.harness.budget.max_payload_tokens)

    def test_no_progress_parks_only_long_scope_and_keeps_it_unassessed(self):
        texts=['A long clause; '+'condition '*150+'applies.','Other factual statement.']
        with TemporaryDirectory() as directory:
            engine,_=make(directory,texts,survey_boundary_policy='sentence_v1')
            raw_limit(engine,250)
            # Explicitly rereading the same source is a valid action, but does
            # not count as progress merely because it has a fresh request ID.
            for _ in range(4):
                p=engine.prepare(admit=False)
                regions=p['payload']['m6']['survey_browser']['map']['items']
                engine.step(lambda q,ref=regions[0]['region_ref']:choose(q,'read_survey_region',region_ref=ref))
            self.assertTrue(engine.context()['survey'].get('deferred_regions'))
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'],0)
            self.assertIn(texts[1],[r['text'] for r in engine.prepare(admit=False)['payload']['excerpts']])

    def test_retained_raw_refs_survive_continuation_and_explicit_reopen(self):
        texts=['A long clause; '+'condition '*150+'applies.','Other factual statement.']
        with TemporaryDirectory() as directory:
            engine,_=make(directory,texts,survey_boundary_policy='sentence_v1')
            raw_limit(engine,250)
            old_refs=[]
            def keep(p):
                if not old_refs:old_refs.append(p['payload']['excerpts'][0]['ref'])
                return choose(p,'continue_long_source',note='Still provisional.',
                    pending_conditions=['More source remains.'],attribution='unknown',source_refs=old_refs)
            engine.step(keep)
            engine.step(keep)
            retained=engine.context()['survey']['long_sentence_draft']['source_refs']
            self.assertEqual(len(retained),1)
            self.assertIn(retained[0],engine.state().delivered)
            self.assertEqual(engine.state().catalog[retained[0]]['span_bytes'][0],0)
            engine.step(lambda p:choose(p,'park_long_source',reason='Keep this source unresolved.'))
            p=engine.prepare(admit=False)
            scope=engine.context()['survey']['deferred_regions'][0]['span_bytes']
            target=next(row['region_ref'] for row in p['payload']['m6']['survey_browser']['map']['items']
                        if row['span_bytes'][0]==scope[0])
            engine.step(lambda q:choose(q,'reopen_source_region',region_ref=target))
            self.assertFalse(engine.context()['survey']['deferred_regions'])


if __name__ == '__main__':
    unittest.main()
