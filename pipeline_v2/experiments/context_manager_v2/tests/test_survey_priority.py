"""Behavioral checks for mechanical survey ordering and canonical pending work."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.context_manager_v2.survey_priority import PriorityIndex


class SurveyPriorityTests(unittest.TestCase):
    def test_engine_reads_highest_mechanical_priority_before_source_order(self):
        from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
        from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixture
        from pipeline_v2.tests.test_m6_adaptive import source

        tools = fixture.PassageTools()
        texts = ['Routine facts are stated.', 'ISSUES:\nThe notice question is before the court.',
                 'The court cited 2010 SCC 3.']
        tools.a = source('A', '\n'.join(texts))
        cursor = 0
        paragraphs = []
        for i, text in enumerate(texts):
            end = cursor + len(text.encode('utf-8'))
            paragraphs.append({'handle': f'p{i+1}', 'span_bytes': [cursor, end]})
            cursor = end + 1
        tools.query_paragraphs = tuple(paragraphs)
        real_engine = engine_module.Engine
        with TemporaryDirectory() as directory, patch.object(fixture, 'Engine', side_effect=lambda *a, **kw:
                real_engine(*a, **kw, survey_completion_policy='model_controlled_v1',
                            survey_read_order='mechanical_priority_v1', survey_boundary_policy='sentence_v1')):
            engine, _ = fixture.PassageReviewTests().make_engine(directory, tools=tools)
            engine.survey_first = True
            prepared = engine.prepare(admit=False)
            first = prepared['payload']['excerpts'][0]
            self.assertEqual(first['span_bytes'], paragraphs[1]['span_bytes'])
            self.assertEqual(first['text'], texts[1])
            # Selecting a higher-ranked interval is navigation only; it must not
            # alter coverage or settle the earlier source interval.
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'], 0)
            self.assertEqual(engine.context().get('source_gate', {}), {})

    def test_feature_points_are_once_per_category_and_labels_are_not_lists(self):
        raw = (b'ISSUES:\n[1] First issue text.\n'
               b'Ordinary factual text only.\n'
               b'(a) A quoted holding was stated. 2020 SCC 7; (b) another item.')
        # Use computed paragraph boundaries so the fixture itself cannot hide
        # an off-by-one by relying on hand-counted offsets.
        pieces = [b'ISSUES:\n[1] First issue text.', b'Ordinary factual text only.',
                  b'(a) A quoted holding was stated. 2020 SCC 7; (b) another item.']
        offsets, cursor = [], 0
        for piece in pieces:
            offsets.append({'handle': f'p{len(offsets)+1}', 'span_bytes': [cursor, cursor+len(piece)]})
            cursor += len(piece)+1
        index = PriorityIndex(b'\n'.join(pieces), offsets)
        rows = {row['unit_handle']: row for row in index.units}
        self.assertEqual(rows['p1']['features']['heading_hint'], 1)
        self.assertEqual(rows['p1']['features']['enumeration_hint'], 0)  # [1] is a paragraph label
        self.assertEqual(rows['p1']['score'], 2)
        self.assertEqual(rows['p2']['score'], 0)
        self.assertEqual(rows['p3']['features'], {
            'heading_hint': 0, 'citation_hint': 1, 'quotation_hint': 1, 'enumeration_hint': 1})
        self.assertEqual(rows['p3']['score'], 4)
        for row in index.units:
            a, b = row['span_bytes']
            for span in row['matched_spans'].values():
                if span:
                    x, y = span
                    self.assertTrue(a <= x < y <= b)
                    raw[x:y].decode('utf-8')

    def test_stable_offsets_ties_zero_fallback_and_pending_union(self):
        raw = 'Facts only.\névidence facts.\nMore facts.'.encode()
        paragraphs = []
        cursor = 0
        for n, text in enumerate(('Facts only.', 'évidence facts.', 'More facts.'), 1):
            end = cursor + len(text.encode())
            paragraphs.append({'handle': f'p{n}', 'span_bytes': [cursor, end]})
            cursor = end + 1
        index = PriorityIndex(raw, paragraphs, group_size=3)
        # Every feature score is zero, so source order is the deterministic tie-break.
        pending = [[0, len(raw)]]
        ordered = index.order(pending, mode='mechanical_priority_v1')
        ordered = index.order([row['span_bytes'] for row in paragraphs], mode='mechanical_priority_v1')
        self.assertEqual([row['unit_handle'] for row in ordered], ['p1', 'p2', 'p3'])
        # Missing metadata/gaps remain represented as fallback intervals.
        requested = [[0, 5], [15, 19], [len(raw)-2, len(raw)]]
        with_gap = index.candidates(requested)
        got = sorted(row['span_bytes'] for row in with_gap)
        self.assertEqual(got, requested)

    def test_group_ordinals_are_stable_when_pending_shrinks(self):
        pieces = [b'ANALYSIS', b'ISSUES', b'REASONS', b'APPLICABLE LAW']
        raw = b'\n'.join(pieces)
        rows, start = [], 0
        for i, piece in enumerate(pieces):
            rows.append({'handle': f'p{i}', 'span_bytes': [start, start+len(piece)]})
            start += len(piece)+1
        index = PriorityIndex(raw, rows, group_size=2)
        whole = {row['unit_handle']: row['group_ordinal'] for row in index.order([[0, len(raw)]])}
        subset = {row['unit_handle']: row['group_ordinal'] for row in index.order(
            [[rows[2]['span_bytes'][0], len(raw)]])}
        self.assertEqual(whole['p2'], subset['p2'])
        self.assertEqual(whole['p3'], subset['p3'])

    def test_need_observe_has_exact_mechanical_parity_and_local_cannot_cross_score_tier(self):
        pieces = [b'P1 low-signal facts.', b'ISSUES:\nP2 legal issue. 2010 SCC 9.',
                  b'P3 ordinary details.', b'P4 citation 2010 SCC 3.']
        raw = b'\n'.join(pieces)
        rows, start = [], 0
        for i, piece in enumerate(pieces):
            rows.append({'handle': f'p{i+1}', 'span_bytes': [start, start+len(piece)]})
            start += len(piece)+1
        index = PriorityIndex(raw, rows, group_size=3)
        pending = [row['span_bytes'] for row in rows]
        relevance = {'p1': 1.0, 'p2': 0.0, 'p3': 1.0, 'p4': 1.0}
        mechanical = index.order(pending, mode='mechanical_priority_v1')
        observe = index.order(pending, mode='mechanical_need_observe_v1', relevance=relevance)
        local = index.order(pending, mode='mechanical_need_local_v1', relevance=relevance)
        self.assertEqual([r['unit_handle'] for r in observe], [r['unit_handle'] for r in mechanical])
        self.assertEqual(local[0]['unit_handle'], 'p2')
        # Relevance cannot lift the later, citation-bearing P4 above P2's
        # higher mechanical tier, even though P4 has a maximal query score.
        self.assertLess(local.index(next(r for r in local if r['unit_handle']=='p2')),
                        local.index(next(r for r in local if r['unit_handle']=='p4')))


if __name__ == '__main__':
    unittest.main()
