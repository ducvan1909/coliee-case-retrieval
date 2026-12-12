"""Offline regressions for blocked source-context recovery and partial closure."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import unittest

from pipeline_v2.experiments.context_manager_v2 import survey_policy, source_gate
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.cm4_local_runtime import campaign
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as passage_fixtures
from pipeline_v2.experiments.context_manager_v2.tests import test_model_controlled_survey as survey_fixtures
from pipeline_v2.tests.test_m6_adaptive import source


ROOT = Path(__file__).resolve().parents[4]
REAL_016438 = ROOT / 'data/task1_train_files_2026/cases/016438.txt'
MASKED_SPAN = [7872, 7978]


def paragraphs(raw):
    text = raw.decode('utf-8')
    markers = list(re.finditer(r'(?m)^\[\d+\]', text))
    result = []
    for index, marker in enumerate(markers):
        end_char = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        start = len(text[:marker.start()].encode('utf-8'))
        end = len(text[:end_char].encode('utf-8'))
        while end > start and raw[end - 1] in (10, 13):
            end -= 1
        result.append({'handle': f'p{index + 1:06d}', 'span_bytes': [start, end]})
    return tuple(result)


class ContextRequestRecoveryTests(unittest.TestCase):
    def build(self, directory, text, paragraph_rows=None):
        tools = passage_fixtures.PassageTools()
        tools.a = source('A', text)
        raw = text.encode('utf-8')
        tools.query_paragraphs = tuple(paragraph_rows or ({'handle': 'p000001',
            'span_bytes': [0, len(raw)]},))
        return survey_fixtures.ModelControlledSurveyTests().make(directory, tools)

    def request_context(self, prepared, *, quote=None, ref=None):
        args = dict(decision='need_more_context', attribution='unknown',
            reason_code='attribution_unclear',
            reason='The displayed source leaves the speaker or authority unclear.',
            context_complete=False, missing_context='Read adjacent source before deciding.')
        if quote is not None:
            args['proposition_quote'] = quote
        if ref is not None:
            args['proposition_ref'] = ref
        return choose(prepared, 'assess_source_need', **args)

    def test_016438_masked_authority_reads_neighbors_without_assessing_them_or_exceeding_cap(self):
        if not REAL_016438.is_file():
            self.skipTest('Canonical 016438 query case source is unavailable')
        raw = REAL_016438.read_bytes()
        self.assertEqual(sha256(raw).hexdigest(),
                         'a2cd0333033142674b4a51a69fc21259aa62488fd741ba51b117b77659880f45')
        self.assertIn(b'FRAGMENT_SUPPRESSED', raw[slice(*MASKED_SPAN)])
        left, right = MASKED_SPAN
        paragraph_rows = (
            {'handle': 'p000010', 'span_bytes': [left - 512, left]},
            {'handle': 'p000011', 'span_bytes': MASKED_SPAN},
            {'handle': 'p000012', 'span_bytes': [right, right + 512]},
        )
        with TemporaryDirectory() as directory:
            engine, tools = self.build(directory, raw.decode('utf-8'), paragraph_rows)
            # Simulate the already-visible masked paragraph from the paused run.
            context = engine.context()
            context.update(mode='query_span', stage='ready',
                query_span_record=survey_policy.record(engine, MASKED_SPAN),
                survey_read_request=MASKED_SPAN, survey_read={})
            engine._runtime.context = deepcopy(context)
            original = engine.prepare()
            self.assertEqual(original['manifest']['dispatch_m6']['survey_read']['offered_span'], MASKED_SPAN)
            self.assertIn('FRAGMENT_SUPPRESSED', original['payload']['excerpts'][0]['text'])
            before = survey_policy.coverage(engine.context(), tools.query_paragraphs,
                                            engine.harness.identity.query_source_hash)
            engine.reply(original['request_id'], self.request_context(original))
            engine.execute_pending()

            # Keep all context reads within a deterministic byte allowance.
            engine.harness.count_tokens = lambda body: 9000 if sum(
                len(row['text'].encode('utf-8')) for row in __import__('json').loads(body).get('excerpts', [])
            ) > 800 else 1
            expanded, packet = engine._context_request_read(engine._state(), engine.context(), None)
            _wire, _schema, _handles, excerpt_rows, *_rest = packet
            request = expanded['survey']['context_requests'][-1]
            self.assertEqual(request['paragraph_scope'], MASKED_SPAN)
            self.assertTrue(request['neighbor_spans'])
            self.assertTrue(any(left <= MASKED_SPAN[0] and right >= MASKED_SPAN[1]
                                for left, right in [row['span_bytes'] for row in excerpt_rows]))
            delivered = [row for row in excerpt_rows
                         if row['case_id'] == engine.harness.identity.query_id]
            total = sum(len(row['text'].encode('utf-8')) for row in delivered)
            self.assertLessEqual(total, 800)
            neighbor_bytes = [raw[left:right] for left, right in request['neighbor_spans']]
            for neighbor in neighbor_bytes:
                self.assertTrue(any(neighbor in row['text'].encode('utf-8') for row in delivered))
            for row in delivered:
                left, right = row['span_bytes']
                self.assertEqual(row['text'].encode('utf-8'), raw[left:right])
            after = survey_policy.coverage(engine.context(), tools.query_paragraphs,
                                           engine.harness.identity.query_source_hash)
            self.assertEqual(after['assessed_bytes'], before['assessed_bytes'])
            self.assertEqual(after['unassessed_spans'], before['unassessed_spans'])
            self.assertEqual(engine.harness.hybrid_search.queries, [])

    def test_same_bytes_cannot_repeat_request_through_quote_selector(self):
        with TemporaryDirectory() as directory:
            # Use the full source gate with both selectors available; the quote
            # is exactly the bytes initially selected through its reference.
            engine, tools = passage_fixtures.PassageReviewTests().make_engine(directory)
            engine.survey_first = False
            prepared = engine.prepare(admit=False)
            payload = deepcopy(prepared['payload'])
            payload['m6'] = deepcopy(prepared['manifest']['dispatch_m6'])
            payload['excerpts'] = deepcopy(prepared['manifest']['excerpts'])
            payload['current_payload_source_refs'] = [row['ref'] for row in payload['excerpts']]
            payload['query_source_hash'] = engine.harness.identity.query_source_hash
            ref, segment = next((ref, row) for ref, row in payload['m6']['source_gate_segments'].items())
            span = segment['span_bytes']
            quote = tools.a.text.encode('utf-8')[span[0]:span[1]].decode('utf-8')
            first = {'paragraph_ref': segment['paragraph_ref'], 'proposition_ref': ref,
                'decision': 'need_more_context', 'attribution': 'unknown',
                'reason_code': 'attribution_unclear', 'reason': 'The authority remains unclear.',
                'context_complete': False}
            assessment = source_gate.evaluate_bound(payload, first, engine.harness.query_paragraphs)
            context = engine.context()
            context['survey'] = {'phase': 'survey', 'policy': 'model_controlled_v1',
                'context_requests': [], 'unavailable_context': [], 'consumed': {}, 'forks': {}}
            source_gate.commit_decision(context, assessment)
            payload['m6']['requested_context_bindings'] = [assessment['context_request_binding']]
            second = {**first, 'proposition_ref': None, 'proposition_quote': quote}
            second.pop('proposition_ref')
            with self.assertRaisesRegex(Exception, 'already requested'):
                source_gate.evaluate_bound(payload, second, engine.harness.query_paragraphs)
            self.assertEqual(len(context['survey']['context_requests']), 1)

    def test_unavailable_context_closes_as_explicit_partial_and_survives_reopen(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.build(directory, 'Only one source paragraph remains unresolved.')
            prepared = engine.prepare(admit=False)
            engine.step(lambda p: self.request_context(p))
            expanded = engine.prepare(admit=False)
            names = {row['name'] for row in expanded['payload']['available_tools']}
            self.assertIn('source_context_unavailable', names)
            request_id = expanded['payload']['available_tools'][
                [row['name'] for row in expanded['payload']['available_tools']].index(
                    'source_context_unavailable')]['parameters']['properties']['request_id']['enum'][0]
            engine.step(lambda p: choose(p, 'source_context_unavailable', request_id=request_id,
                reason='Original source cannot provide the missing context.'))
            context = engine.context()
            self.assertEqual(context['source_gate'][next(iter(context['source_gate']))]['status'],
                             'context_unavailable')
            coverage = survey_policy.coverage(context, tools.query_paragraphs,
                                               engine.harness.identity.query_source_hash)
            self.assertEqual(coverage['assessed_bytes'], 0)
            self.assertEqual(coverage['unassessed_bytes'], coverage['total_bytes'])
            self.assertEqual(context['survey']['unavailable_context'][0]['span_bytes'], [0, len(tools.a.text.encode())])

            engine.step(lambda p: choose(p, 'complete_source_survey',
                reason='The unresolved primary source context is explicitly recorded as unavailable.'))
            engine.step(lambda p: choose(p, 'finish_case_review', reason='complete_policy'))
            final = engine.state().final
            self.assertEqual(final['stop_reason'], 'partial')
            self.assertEqual(final['review_status'], 'partial_source_context')
            self.assertEqual(final['source_survey']['coverage']['assessed_bytes'], 0)
            self.assertEqual(final['source_context_unavailable'], context['survey']['unavailable_context'])
            events = engine.events()
            usage = engine.state().usage()
            restored, _ = self.build(directory, 'Only one source paragraph remains unresolved.')
            self.assertEqual(restored.events(), events)
            self.assertEqual(restored.state().final, final)
            self.assertEqual(restored.state().usage(), usage)
            summary = campaign.summarize_case({'query_id': '016438.txt'}, {
                'state': {'final': final, 'usage': usage}, 'controller_api_cost': {}, 'helpers': {}})
            self.assertEqual(summary['status'], 'ACCEPTED_PARTIAL')
            self.assertEqual(summary['accepted_outcome'], 'explicit_source_context_unavailable')

    def test_unavailable_first_paragraph_does_not_close_survey_with_other_bytes_pending(self):
        first = 'The source fragment has no authority name.'
        second = 'A separate paragraph is still unread.'
        text = first + '\n' + second
        cut = len(first.encode('utf-8'))
        rows = ({'handle': 'p000001', 'span_bytes': [0, cut]},
                {'handle': 'p000002', 'span_bytes': [cut + 1, len(text.encode('utf-8'))]})
        with TemporaryDirectory() as directory:
            engine, tools = self.build(directory, text, rows)
            engine.prepare(admit=False)
            engine.step(lambda p: self.request_context(p))
            offered = engine.prepare(admit=False)
            self.assertIn('source_context_unavailable',
                          {row['name'] for row in offered['payload']['available_tools']})
            request_id = next(row for row in offered['payload']['available_tools']
                              if row['name'] == 'source_context_unavailable'
                              )['parameters']['properties']['request_id']['enum'][0]
            engine.step(lambda p: choose(p, 'source_context_unavailable', request_id=request_id,
                reason='The primary source stays masked after reading its adjacent paragraph.'))
            context = engine.context()
            snapshot = survey_policy.coverage(context, tools.query_paragraphs,
                                              engine.harness.identity.query_source_hash)
            self.assertEqual(snapshot['assessed_bytes'], 0)
            self.assertGreater(snapshot['unassessed_bytes'], 0)
            next_view = engine.prepare(admit=False)
            self.assertIn('complete_source_survey',
                          {row['name'] for row in next_view['payload']['available_tools']})
            engine.step(lambda p: choose(p, 'complete_source_survey',
                reason='Close this survey while preserving the other unassessed paragraph.'))
            engine.step(lambda p: choose(p, 'finish_case_review', reason='complete_policy'))
            final = engine.state().final
            self.assertEqual(final['review_status'], 'partial_source_survey')
            self.assertEqual(final['survey_scope'], 'partial')
            summary = campaign.summarize_case({'query_id': 'test.txt'}, {
                'state': {'final': final, 'usage': engine.state().usage()},
                'controller_api_cost': {}, 'helpers': {}})
            self.assertEqual(summary['status'], 'INCOMPLETE')


if __name__ == '__main__':
    unittest.main()
