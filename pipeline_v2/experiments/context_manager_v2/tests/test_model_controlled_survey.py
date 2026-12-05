"""Opt-in survey closures, source revisions and presentation-only intervals."""
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import encode, fingerprint, HarnessError
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2 import survey_policy, source_gate, query_review
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
from pipeline_v2.tests.test_m6_adaptive import source


class ModelControlledSurveyTests(unittest.TestCase):
    def make(self, directory, tools=None):
        with patch.object(fixtures, 'Engine', side_effect=lambda *a, **kw: Engine(
                *a, **kw, survey_completion_policy='model_controlled_v1')):
            engine, tools = fixtures.PassageReviewTests().make_engine(directory, tools=tools)
        engine.survey_first = True
        engine.identity_check_enabled = True
        return engine, tools

    def names(self, prepared):
        return {tool['name'] for tool in prepared['payload']['available_tools']}

    def test_preview_has_authoritative_phase_exact_count_and_no_state_changes(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            before = engine.events()
            first = engine.prepare(admit=False)
            self.assertEqual(first['payload']['m6']['source_survey']['phase'], 'survey')
            self.assertIn('complete_source_survey', self.names(first))
            self.assertNotIn('search_cases_by_issue', self.names(first))
            self.assertEqual(first['input_tokens'], engine.harness._count(encode(first['payload'])))
            coverage = first['payload']['m6']['source_survey']['coverage']
            self.assertNotIn('unassessed_spans', coverage)
            self.assertEqual(coverage['unassessed_interval_count'], 1)
            self.assertEqual(engine.inspect()['source_survey']['coverage']['unassessed_spans'],
                             [list(engine.harness.query_paragraphs[0]['span_bytes'])])
            self.assertEqual(engine.events(), before)
            self.assertEqual(engine.context()['survey']['revision'], 0)

    def test_zero_needs_early_closure_allows_partial_empty_prediction(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory)
            engine.step(lambda p: choose(p, 'complete_source_survey', reason='Enough source questions were recorded for this probe.'))
            self.assertEqual(engine.context()['survey']['phase'], 'retrieval')
            self.assertEqual(tools.hybrid.queries, [])
            prepared = engine.prepare(admit=False)
            self.assertIn('finish_case_review', self.names(prepared))
            engine.step(lambda p: choose(p, 'finish_case_review', reason='complete_policy'))
            final = engine.state().final
            self.assertEqual((final['stop_reason'], final['prediction']), ('partial', []))
            self.assertTrue(final['source_survey']['survey_completed_by_model'])
            self.assertEqual(final['survey_scope'], 'partial')
            self.assertTrue(final['source_survey']['coverage']['unassessed_spans'])
            self.assertTrue(engine.context()['survey']['closures'][-1]['coverage']['unassessed_spans'])

    def test_need_stays_unsearched_until_explicit_complete_and_closed_permit_is_immutable(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory)
            engine.step(lambda p: screen(p, tools.a.text))
            self.assertNotIn('search_cases_by_issue', self.names(engine.prepare(admit=False)))
            engine.step(lambda p: choose(p, 'complete_source_survey', reason='This source need is ready to retrieve.'))
            closure = deepcopy(engine.context()['survey']['closures'][-1])
            self.assertIn('search_cases_by_issue', self.names(engine.prepare(admit=False)))
            self.assertNotIn('finish_case_review', self.names(engine.prepare(admit=False)))
            engine.step(lambda p: choose(p, 'search_cases_by_issue'))
            self.assertTrue(tools.hybrid.queries)
            self.assertEqual(engine.context()['survey']['closures'][-1], closure)
            self.assertEqual(len(engine.context()['survey']['consumed_permits']), 1)
            query = query_review.active(engine._events(), engine.context())
            self.assertEqual(query['source_need']['survey_closure_id'], closure['closure_id'])

    def test_skip_reopen_does_not_assess_or_invent_exposure(self):
        tools = fixtures.PassageTools()
        first, second, third = ('First source paragraph.', 'Second source paragraph.', 'Third source paragraph.')
        tools.a = source('A', '\n'.join((first,second,third)))
        cursor = 0
        paragraphs = []
        for i, text in enumerate((first,second,third), 1):
            paragraphs.append({'handle':f'p{i:06}', 'span_bytes':[cursor,cursor+len(text)]})
            cursor += len(text)+1
        tools.query_paragraphs = tuple(paragraphs)
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory, tools)
            before = engine.state().usage()
            prepared = engine.prepare(admit=False)
            target = prepared['payload']['m6']['survey_browser']['map']['items'][0]['region_ref']
            self.assertEqual(engine.state().usage(), before)
            engine.step(lambda p: choose(p, 'skip_source_region', region_ref=target, reason='This interval is intentionally skipped.'))
            context = engine.context()
            cov = survey_policy.coverage(context, tools.query_paragraphs, tools.a.source_hash)
            self.assertEqual(cov['assessed_bytes'], 0)
            self.assertGreater(cov['skipped_unassessed_bytes'], 0)
            prepared = engine.prepare(admit=False)
            target = prepared['payload']['m6']['survey_browser']['hidden']['items'][0]['region_ref']
            old_skips = deepcopy(context['survey']['skipped'])
            engine.step(lambda p: choose(p, 'reopen_source_region', region_ref=target))
            self.assertEqual(engine.context()['survey']['skipped'], old_skips)
            self.assertEqual(survey_policy.coverage(engine.context(), tools.query_paragraphs, tools.a.source_hash)['assessed_bytes'],0)

    def test_grouped_consumed_member_revision_forks_without_changing_closure_or_root(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory)
            engine.step(lambda p: screen(p, tools.a.text))
            engine.step(lambda p: choose(p, 'complete_source_survey', reason='Retrieve the committed source need.'))
            engine.step(lambda p: choose(p, 'search_cases_by_issue'))
            context = engine.context()
            old = deepcopy(context['survey'])
            key = next(iter(context['survey']['consumed']))
            # Exercise the explicit revision transition at a safe simulated
            # query boundary; no provider or legal decision is involved.
            context['survey']['phase'] = 'survey'
            survey_policy.revise(context, key)
            fork = old['consumed'][key]['stable_source_id'] + '@r2'
            self.assertEqual(context['survey']['consumed'], old['consumed'])
            self.assertEqual(context['survey']['closures'], old['closures'])
            self.assertEqual(context['source_gate'][fork]['status'], 'unresolved')
            self.assertNotIn(key, context['source_gate'])

    def test_unclosed_and_stale_permit_search_direct_bypass_is_rejected(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory)
            engine.step(lambda p: screen(p, tools.a.text))
            context = engine.context(); key = next(iter(context['source_gate']))
            self.assertIsNone(survey_policy.permit(context, key))
            with self.assertRaises(HarnessError):
                engine._verify_search_permit({'action':'search_corpus','args':{'_m6_need':{'source_gate_ref':key}}}, context)
            self.assertEqual(tools.hybrid.queries, [])

    def test_actual_group_search_resume_and_member_revise_preserve_consumed_root(self):
        tools = fixtures.PassageTools()
        texts = ['The Court applied the fairness notice rule.', 'The Court relied on the same notice authority.']
        tools.a = source('A', '\n'.join(texts))
        cut = len(texts[0].encode())
        tools.query_paragraphs = ({'handle':'p000001','span_bytes':[0,cut]},
            {'handle':'p000002','span_bytes':[cut+1,len(tools.a.text.encode())]})
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory, tools)
            for _ in range(2):
                engine.step(lambda p: screen(p, 'unused'))
            self.assertEqual(engine.context()['survey']['phase'], 'survey')
            p = engine.prepare(admit=False)
            fields = next(b['properties']['args']['properties'] for b in p['manifest']['schema']['anyOf']
                          if b['properties']['action']['const']=='group_source_needs')
            refs = fields['source_need_refs']['items']['enum'][:2]
            engine.step(lambda q: choose(q,'group_source_needs',source_need_refs=refs,
                                        reason='These source spans identify the same notice decision.'))
            group = next(row for row in engine.context()['source_gate'].values() if len(row.get('group_members',[]))==2)
            engine.step(lambda q: choose(q,'complete_source_survey',reason='The grouped source is ready to retrieve.'))
            closure = deepcopy(engine.context()['survey']['closures'][-1])
            engine.step(lambda q: choose(q,'search_cases_by_issue'))
            context = engine.context()
            self.assertEqual(len(context['survey']['consumed']),2)
            self.assertEqual(context['survey']['closures'][-1],closure)
            old = deepcopy(context['survey']['consumed'])
            root = next(key for key,row in context['source_gate'].items() if row['status']=='searched')
            member = next(key for key in old if key!=root)
            # Current workflow policy requires every retrieved pair to have a
            # final decision before closing the query. This fixture concerns
            # grouped-source revision, not reopening unfinished candidate work.
            active=query_review.active(engine._events(),context)
            for case in query_review.workflow_pending(active):
                opened,_=fixtures.PassageReviewTests().survey_then_open(engine,case)
                fields=next(b['properties']['args']['properties'] for b in opened['manifest']['schema']['anyOf']
                            if b['properties']['action']['const']=='conclude_candidate')
                rows=opened['payload']['excerpts']
                values={'decision':'not_select','disposition':'insufficient_identity',
                        'identity_relation':'insufficient_evidence',
                        'reason':'This scripted pair is final with insufficient evidence.',
                        'bridge':'The fixture does not assert a source identity.',
                        'a_refs':[next(r['ref'] for r in rows if r['case_id']=='A')],
                        'b_refs':[next(r['ref'] for r in rows if r['case_id']==case)],'identity_refs':[]}
                engine.step(choose(opened,'conclude_candidate',**{k:v for k,v in values.items() if k in fields}))
            engine.step(lambda q: choose(q,'conclude_search_query',reason='This scripted query remains partial.'))
            engine.step(lambda q: choose(q,'resume_source_survey',reason='Inspect one prior grouped source member.'))
            p = engine.prepare(admit=False)
            wire_member = next((alias for alias,value in p['manifest']['wire_aliases'].items() if value==member), member)
            engine.step(lambda q: choose(q,'revise_source_need',source_need_ref=wire_member))
            context = engine.context()
            self.assertEqual(context['survey']['consumed'],old)
            self.assertEqual(context['survey']['closures'][-1],closure)
            self.assertEqual(context['source_gate'][root]['status'],'searched')
            fork = old[member]['stable_source_id']+'@r2'
            self.assertIn(fork,context['source_gate'])
            self.assertNotIn('search_cases_by_issue',self.names(engine.prepare(admit=False)))
            # The automatic pending view must let the model actually assess
            # the new Y revision, despite Y's prior consumed assessment.
            prepared = engine.prepare(admit=False)
            self.assertEqual(prepared['payload']['excerpts'][0]['text'],old[member]['proposition']['text'])
            engine.step(lambda q: screen(q, 'unused'))
            self.assertEqual(engine.context()['source_gate'][fork]['status'],'approved')
            engine.step(lambda q: choose(q,'complete_source_survey',reason='The revised member alone needs a new source search.'))
            self.assertEqual(list(engine.context()['survey']['closures'][-1]['permits']),[fork])
            engine.step(lambda q: choose(q,'search_cases_by_issue'))
            self.assertEqual(len(tools.hybrid.queries),2)
            self.assertEqual(tools.hybrid.queries[-1],old[member]['proposition']['text'])
            self.assertEqual(engine.context()['survey']['closures'][0],closure)
            self.assertEqual(engine.context()['survey']['consumed'][root],old[root])

    def test_stop_status_is_not_relabelled_complete_by_a_survey_closure(self):
        for stop_status in ('no_progress', 'failure', 'budget'):
            with self.subTest(stop_status=stop_status), TemporaryDirectory() as directory:
                engine, _ = self.make(directory)
                engine.step(lambda p: choose(p,'complete_source_survey',reason='End this scripted survey phase.'))
                engine.stop('operator or failure boundary', status=stop_status)
                self.assertEqual(engine.state().final['stop_reason'],stop_status)
                self.assertEqual(engine.state().final['source_survey']['survey_scope'],'partial')

    def test_full_assessment_still_requires_model_closure_then_can_complete(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            engine.step(lambda p: choose(p,'assess_source_need',decision='no_search_needed',
                attribution='court',context_complete=True,reason_code='facts',
                reason='This scripted test settles only the offered exact span.'))
            prepared = engine.prepare(admit=False)
            self.assertEqual(prepared['payload']['m6']['source_survey']['phase'],'survey')
            self.assertNotIn('finish_case_review',self.names(prepared))
            engine.step(lambda p: choose(p,'complete_source_survey',reason='No additional source reading is needed in this fixture.'))
            engine.step(lambda p: choose(p,'finish_case_review',reason='complete_policy'))
            self.assertEqual(engine.state().final['stop_reason'],'complete')
            self.assertEqual(engine.state().final['prediction'],[])

    def test_closure_is_after_cap_normalization_and_resume_replays_exact_context(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory)
            engine.step(lambda p: screen(p, tools.a.text))
            with patch.object(engine,'_embedding_query_budget',return_value={
                    'input_tokens':10,'max_tokens':1,'accepted':False}):
                engine.step(lambda p: choose(p,'complete_source_survey',reason='Normalize this source before recording closure.'))
            context = engine.context()
            closure = context['survey']['closures'][-1]
            self.assertEqual(closure['permits'],{})
            self.assertTrue(any(row['status']=='unresolved' for row in closure['source_gate'].values()))
            same, _ = self.make(directory)
            self.assertEqual(same.context(), context)
            self.assertEqual(same._runtime.state.__dict__, RunState(Ledger(directory).read()).__dict__)
            self.assertEqual(same._runtime.prefix_sha256, fingerprint(Ledger(directory).read()))
            self.assertTrue(same.inspect()['source_survey']['survey_completed_by_model'])
            self.assertEqual(same.inspect()['source_survey']['survey_completion_count'], 1)
            same.step(lambda p: choose(p,'resume_source_survey',reason='Choose a smaller source proposition.'))
            resumed, _ = self.make(directory)
            self.assertEqual(resumed.context(),same.context())
            self.assertEqual(resumed.context()['survey']['closures'],context['survey']['closures'])
            self.assertFalse(resumed.inspect()['source_survey']['survey_completed_by_model'])
            self.assertEqual(resumed.inspect()['source_survey']['survey_completion_count'], 1)

    def test_pinned_group_root_can_group_with_need_on_another_page(self):
        tools = fixtures.PassageTools()
        texts = [f'The Court relied on the notice authority for point {i}.' for i in range(6)]
        tools.a = source('A','\n'.join(texts))
        cursor = 0; paragraphs = []
        for i,text in enumerate(texts):
            paragraphs.append({'handle':f'p{i:06}','span_bytes':[cursor,cursor+len(text.encode())]})
            cursor += len(text.encode())+1
        tools.query_paragraphs = tuple(paragraphs)
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory,tools)
            for _ in texts:
                engine.step(lambda p: screen(p,'unused'))
            p = engine.prepare(admit=False)
            root = next(iter(p['payload']['m6']['survey_browser']['needs']['items']))
            canonical_root = p['manifest']['wire_aliases'].get(root,root)
            engine.step(lambda q: choose(q,'select_source_group_root',source_need_ref=root))
            p = engine.prepare(admit=False)
            page = p['payload']['m6']['survey_browser']['needs']['pages'][0]
            engine.step(lambda q: choose(q,'show_survey_page',page_ref=page))
            p = engine.prepare(admit=False)
            browser = p['payload']['m6']['survey_browser']['needs']
            self.assertEqual(browser['offset'],5)
            self.assertIn('selected_group_root',browser)
            fields = next(b['properties']['args']['properties'] for b in p['manifest']['schema']['anyOf']
                          if b['properties']['action']['const']=='group_source_needs')
            refs = fields['source_need_refs']['items']['enum']
            wire_root = next(ref for ref in refs if p['manifest']['wire_aliases'].get(ref,ref)==canonical_root)
            target = next(ref for ref in refs if ref!=wire_root)
            engine.step(lambda q: choose(q,'group_source_needs',source_need_refs=[wire_root,target],
                reason='These original spans identify the same decision across pages.'))
            self.assertEqual(len(engine.context()['source_gate'][canonical_root]['group_members']),2)


if __name__ == '__main__':
    unittest.main()
