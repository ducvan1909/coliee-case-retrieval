"""Survey cursors must not leak into query navigation after closing a search."""
from copy import deepcopy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.experiments.context_manager_v2 import query_review
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import test_model_controlled_survey as survey_fixtures
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
from pipeline_v2.tests.test_m6_adaptive import source


class QuerySurveyTransitionTests(unittest.TestCase):
    def test_old_cursor_and_batch_cannot_replace_full_query_leaf_or_mutate_context(self):
        for batch in (False, True):
            with self.subTest(batch=batch), TemporaryDirectory() as directory:
                engine, tools = survey_fixtures.ModelControlledSurveyTests().make(directory)
                context = deepcopy(engine.context())
                context.update(mode='query_leaf', query_leaf_region='root',
                    survey_read={'offered_span':[1,10], 'requested_span':[1,10], 'pending_spans':[]},
                    survey_packet_windows=([{'offered_span':[1,10]}] if batch else []),
                    survey_context_spans=[[1,10]], paragraph_context_window=True)
                before = deepcopy(context)
                with patch.object(engine.harness.m3, 'read_leaf',
                                  return_value=ToolResult({}, (tools.a,)), create=True):
                    packet = engine._query_leaf_payload(engine.state(), context)
                self.assertEqual(context, before)
                self.assertEqual(packet[3][0]['span_bytes'], tools.a.span_bytes)
                self.assertNotIn('survey_read', packet[6])
                self.assertNotIn('survey_read_batch', packet[6])

    def test_conclude_prepare_next_need_and_finish_preserve_survey_closure(self):
        tools = fixtures.PassageTools()
        texts = ['The Court applied the fairness notice rule.',
                 'The Court relied on another notice authority.']
        tools.a = source('A', '\n'.join(texts))
        cut = len(texts[0].encode())
        tools.query_paragraphs = ({'handle':'p000001', 'span_bytes':[0,cut]},
            {'handle':'p000002', 'span_bytes':[cut+1,len(tools.a.text.encode())]})
        with TemporaryDirectory() as directory:
            engine, _ = survey_fixtures.ModelControlledSurveyTests().make(directory, tools)
            for _ in range(2):
                engine.step(lambda p: screen(p, 'unused'))
            engine.step(lambda p: choose(p, 'complete_source_survey', reason='Both source needs are ready.'))
            closure = deepcopy(engine.context()['survey']['closures'])
            self.assertTrue(engine.context().get('survey_read'))
            for index in range(2):
                engine.step(lambda p: choose(p, 'search_cases_by_issue'))
                active = query_review.active(engine.events(), engine.context())
                for case in query_review.workflow_pending(active):
                    opened, _ = fixtures.PassageReviewTests().survey_then_open(engine, case)
                    fields = next(b['properties']['args']['properties'] for b in opened['manifest']['schema']['anyOf']
                                  if b['properties']['action']['const']=='conclude_candidate')
                    rows = opened['payload']['excerpts']
                    values = {'decision':'not_select', 'disposition':'insufficient_identity',
                        'identity_relation':'insufficient_evidence', 'reason':'Scripted evidence is insufficient.',
                        'bridge':'No identity is asserted by this fixture.',
                        'a_refs':[next(r['ref'] for r in rows if r['case_id']=='A')],
                        'b_refs':[next(r['ref'] for r in rows if r['case_id']==case)], 'identity_refs':[]}
                    engine.step(choose(opened, 'conclude_candidate', **{k:v for k,v in values.items() if k in fields}))
                engine.step(lambda p: choose(p, 'conclude_search_query', reason='Candidate review is complete.'))
                context = engine.context()
                self.assertEqual(context['survey']['phase'], 'retrieval')
                self.assertEqual(context['survey']['closures'], closure)
                self.assertFalse(context['survey_read'])
                self.assertFalse(context['survey_packet_windows'])
                self.assertIsNone(context['query_span_record'])
                prepared = engine.prepare(admit=False)
                names = {row['name'] for row in prepared['payload']['available_tools']}
                self.assertNotIn('assess_source_need', names)
                self.assertIn('search_cases_by_issue' if index==0 else 'finish_case_review', names)
            self.assertEqual(len(tools.hybrid.queries), 2)
            self.assertEqual(len(engine.context()['survey']['consumed']), 2)
            engine.step(lambda p: choose(p, 'finish_case_review', reason='All scripted source needs were reviewed.'))
            self.assertTrue(engine.state().final)


if __name__ == '__main__':
    unittest.main()
