"""Independent acceptance checks for model-controlled A survey semantics.

These checks focus on source intervals and visible survey state. Engine-level
action/replay checks will be added after the runtime wiring lands.
"""
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from pipeline_v2.agent_harness import RunIdentity
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2 import survey_policy, source_gate
from pipeline_v2.experiments.context_manager_v2.tests import test_engine
from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import HybridBinding, PassageTools
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
from pipeline_v2.tests.test_m6_adaptive import source
from pipeline_v2.agent_harness.selection import select_supported_cases, selector_fingerprint
from pipeline_v2.m6 import AdaptiveConfig


class ModelSurveyIntervalAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.digest = 'a' * 64
        # Paragraphs deliberately have a gap and are measured in UTF-8 bytes.
        self.paragraphs = [
            {'handle': 'p1', 'span_bytes': [0, 9]},
            {'handle': 'p2', 'span_bytes': [12, 21]},
        ]
        self.context = {
            'survey': survey_policy.initial(),
            'source_gate': {
                'assessed-p1': {
                    'status': 'screened', 'source_hash': self.digest,
                    'paragraph_handle': 'p1', 'settled_spans': [[0, 3], [6, 9]],
                    'visible_span_bytes': [0, 9],
                },
            },
        }

    def test_map_contains_only_unassessed_unskipped_absolute_intervals(self):
        """A judgment of two spans cannot silently settle the bytes between them."""
        self.context['survey']['skipped'] = [{'spans': [[13, 16]], 'reason': 'Not relevant yet'}]

        actual = survey_policy.visible_intervals(self.context, self.paragraphs, self.digest)

        self.assertEqual(actual, [[3, 6], [12, 13], [16, 21]])
        self.assertEqual(survey_policy.pending_intervals(self.context, self.paragraphs, self.digest), actual)

    def test_reopen_makes_skipped_interval_visible_without_erasing_skip_history(self):
        skipped = {'spans': [[13, 16]], 'reason': 'Not relevant yet'}
        self.context['survey']['skipped'] = [skipped]
        self.context['survey']['reopened'] = [[14, 20]]

        actual = survey_policy.visible_intervals(self.context, self.paragraphs, self.digest)

        # The preexisting unskipped tail [20, 21] remains visible as well.
        self.assertEqual(actual, [[3, 6], [12, 13], [14, 21]])
        self.assertEqual(self.context['survey']['skipped'], [skipped])

    def test_consumed_revision_keeps_its_assessment_but_new_revision_is_separate(self):
        self.context['survey']['consumed']['need@r1'] = {
            'source_hash': self.digest, 'visible_span_bytes': [12, 15],
            'settled_spans': [[12, 15]],
        }
        self.context['source_gate']['need@r2'] = {
            'status': 'unresolved', 'source_hash': self.digest,
            'paragraph_handle': 'p2', 'visible_span_bytes': [12, 18],
            'settled_spans': [[15, 18]],
        }

        actual = survey_policy.visible_intervals(self.context, self.paragraphs, self.digest)
        coverage = survey_policy.coverage(self.context, self.paragraphs, self.digest)

        # The unresolved revision [15, 18] remains visible; only the consumed
        # prior decision [12, 15] stays assessed.
        self.assertEqual(actual, [[3, 6], [15, 21]])
        self.assertEqual(coverage['assessed_bytes'], 9)
        self.assertEqual(coverage['unassessed_spans'], actual)
        self.assertEqual(coverage['scope'], 'partial')

    def test_partial_paragraph_coverage_stays_partial_and_preserves_utf8_offsets(self):
        # 'é' occupies two bytes; a character-count implementation would move
        # this interval boundary and return a noncanonical source span.
        raw = 'éabc'.encode('utf-8')
        paragraph = [{'handle': 'utf8', 'span_bytes': [0, len(raw)]}]
        context = {'survey': survey_policy.initial(), 'source_gate': {
            'one-span': {'status': 'screened', 'source_hash': self.digest,
                         'paragraph_handle': 'utf8', 'settled_spans': [[0, 2]],
                         'visible_span_bytes': [0, 2]},
        }}

        self.assertEqual(survey_policy.visible_intervals(context, paragraph, self.digest), [[2, 5]])
        self.assertEqual(survey_policy.coverage(context, paragraph, self.digest)['scope'], 'partial')


class ModelSurveyRuntimeAcceptanceTests(unittest.TestCase):
    def make_engine(self, directory, *, policy='model_controlled_v1', text=None, paragraphs=None,
                    tools=None, identity=None):
        tools = tools or PassageTools()
        if text is not None:
            tools.a = source('A', text)
            pieces = text.split('\n')
            derived_paragraphs, offset = [], 0
            for index, piece in enumerate(pieces, 1):
                end = offset + len(piece.encode('utf-8'))
                if piece:
                    derived_paragraphs.append({'handle': f'p{index}', 'span_bytes': [offset, end]})
                offset = end + 1
            tools.query_paragraphs = tuple(derived_paragraphs)
        if paragraphs is not None:
            tools.query_paragraphs = tuple(paragraphs)
        tools.hybrid = HybridBinding(tools)
        rows = {'A': tools.a, 'B_A': tools.b, 'B_B': tools.c}
        identity = identity or RunIdentity('cm4-model-survey', 'A', tools.a.source_hash,
            'candidate-set', 'index', 'profile', 'model', 'prompt', 'tools', 'tokenizer')
        engine = Engine(directory, identity=identity, tools=tools, count_tokens=test_engine.count,
            raw_reader=lambda case: rows[case].text.encode('utf-8'), config=AdaptiveConfig(channel='hybrid'),
            hybrid_search=tools.hybrid, gate_enabled=True,
            dual_search=DualSearch(lambda _query, docs: [float(len(docs)-i) for i, _ in enumerate(docs)]),
            selector=select_supported_cases, selector_fingerprint=selector_fingerprint(),
            survey_completion_policy=policy)
        # The historical survey-first switch is still an explicit profile flag.
        engine.survey_first = True
        return engine, tools

    @staticmethod
    def names(prepared):
        return {branch['properties']['action']['const'] for branch in prepared['manifest']['schema']['anyOf']}

    def test_model_can_close_partial_zero_need_survey_and_final_preserves_empty_prediction(self):
        text = 'The applicant filed a procedural motion.'
        with TemporaryDirectory() as directory:
            engine, tools = self.make_engine(directory, text=text)
            before = engine.prepare(admit=False)
            self.assertEqual(before['payload']['m6']['source_survey']['phase'], 'survey')
            self.assertNotIn('search_cases_by_issue', self.names(before))
            engine.step(lambda p: choose(p, 'complete_source_survey', reason='The visible A contains no source need.'))

            retrieval = engine.prepare(admit=False)
            self.assertEqual(retrieval['payload']['m6']['source_survey']['phase'], 'retrieval')
            self.assertEqual(retrieval['payload']['m6']['source_survey']['survey_scope'], 'partial')
            self.assertEqual(retrieval['payload']['m6']['source_survey']['coverage']['unassessed_bytes'], len(text.encode()))
            self.assertIn('finish_case_review', self.names(retrieval))
            engine.step(lambda p: choose(p, 'finish_case_review', reason='complete_policy'))

            self.assertEqual(engine.state().final['stop_reason'], 'partial')
            self.assertEqual(engine.state().final['prediction'], [])
            self.assertEqual(tools.hybrid.queries, [])

    def test_approved_permit_survives_restart_but_unresolved_need_is_not_searchable(self):
        text = 'The Court relied on 2010 FC 413.\nThe tribunal considered an unclear procedural issue.'
        with TemporaryDirectory() as directory:
            engine, tools = self.make_engine(directory, text=text)
            engine.step(lambda p: screen(p, 'The Court relied on 2010 FC 413.'))
            engine.step(lambda p: screen(p, 'The tribunal considered an unclear procedural issue.',
                                          decision='need_more_context'))
            engine.step(lambda p: choose(p, 'complete_source_survey', reason='Search the approved need and preserve the unresolved one.'))

            approved = [key for key, row in engine.context()['source_gate'].items() if row['status'] == 'approved']
            unresolved = [key for key, row in engine.context()['source_gate'].items() if row['status'] == 'unresolved']
            self.assertEqual(len(approved), 1)
            self.assertEqual(len(unresolved), 1)
            closure_id = engine.context()['survey']['completion']
            revision = engine.context()['survey']['revision']
            engine, tools = self.make_engine(directory, text=text, tools=tools, identity=engine.harness.identity)
            resumed = engine.prepare(admit=False)

            self.assertEqual(resumed['payload']['m6']['source_survey']['phase'], 'retrieval')
            self.assertEqual(engine.context()['survey']['completion'], closure_id)
            self.assertEqual(engine.context()['survey']['revision'], revision)
            self.assertIn('search_cases_by_issue', self.names(resumed))
            decision = engine.context()['source_gate'][approved[0]]
            query_text = source_gate.query_text(decision)
            need = {'source_gate_ref': approved[0], 'survey_closure_id': closure_id,
                    'a_anchor': decision['proposition'], 'source_bound': True,
                    'a_supports': decision.get('a_supports', []),
                    'source_query_text': query_text,
                    'source_query_sha256': sha256(query_text.encode()).hexdigest()}
            engine._verify_search_permit({'action': 'search_corpus', 'args': {
                '_m6_need': need, 'text': query_text}}, engine.context())
            with self.assertRaises(HarnessError):
                engine._verify_search_permit({'action': 'search_corpus', 'args': {
                    '_m6_need': {'source_gate_ref': unresolved[0], 'survey_closure_id': closure_id}}}, engine.context())
            self.assertEqual(tools.hybrid.queries, [])

    def test_default_policy_keeps_legacy_full_coverage_gate(self):
        text = 'The Court relied on 2010 FC 413.'
        with TemporaryDirectory() as directory:
            engine, _tools = self.make_engine(directory, policy='full_coverage', text=text)
            before = engine.prepare(admit=False)
            self.assertNotIn('policy', before['payload']['m6'].get('source_survey', {}))
            self.assertNotIn('search_cases_by_issue', self.names(before))
            engine.step(lambda p: screen(p, text))
            after = engine.prepare(admit=False)
            self.assertEqual(after['payload']['m6']['source_survey']['phase'], 'retrieval')
            self.assertIn('search_cases_by_issue', self.names(after))

    def test_resuming_survey_invalidates_old_permit_at_schema_and_host_boundaries(self):
        text = 'The Court relied on 2010 FC 413.'
        with TemporaryDirectory() as directory:
            engine, tools = self.make_engine(directory, text=text)
            engine.step(lambda p: screen(p, text))
            engine.step(lambda p: choose(p, 'complete_source_survey', reason='A source need is recorded.'))
            self.assertIn('search_cases_by_issue', self.names(engine.prepare(admit=False)))
            engine.step(lambda p: choose(p, 'resume_source_survey', reason='Recheck the A source map.'))

            resumed = engine.prepare(admit=False)
            self.assertEqual(resumed['payload']['m6']['source_survey']['phase'], 'survey')
            self.assertNotIn('search_cases_by_issue', self.names(resumed))
            before_actions = [row for row in engine.events() if row['kind'] == 'action_started']
            engine.step(lambda _p: {'action': 'search_cases_by_issue', 'args': {
                'issue': '2010 FC 413 rule', 'source_proposition': 'The Court relied on 2010 FC 413.'}})
            after_actions = [row for row in engine.events() if row['kind'] == 'action_started']
            self.assertEqual(after_actions, before_actions)
            self.assertEqual(tools.hybrid.queries, [])

            # Exercise the host guard independently of the schema rejection.
            # The old source decision still exists, but cannot authorize a
            # search after the survey has been resumed.
            ref = next(iter(engine.context()['source_gate']))
            closure_id = engine.context()['survey']['closures'][-1]['closure_id']
            with self.assertRaises(HarnessError):
                engine._verify_search_permit({'action': 'search_corpus', 'args': {
                    '_m6_need': {'source_gate_ref': ref, 'survey_closure_id': closure_id}}}, engine.context())

    def test_reading_paragraph_three_does_not_assess_or_hide_paragraphs_one_and_two(self):
        text = 'paragraph one\nparagraph two\nparagraph three'
        with TemporaryDirectory() as directory:
            engine, _tools = self.make_engine(directory, text=text)
            preview = engine.prepare(admit=False)
            rows = preview['payload']['m6']['survey_browser']['map']['items']
            third = next(row for row in rows if row['span_bytes'][0] == text.encode().index(b'paragraph three'))
            engine.step(lambda p: choose(p, 'read_survey_region', region_ref=third['region_ref']))
            opened = engine.prepare()

            expected_spans = [row['span_bytes'] for row in engine.harness.query_paragraphs]
            self.assertTrue(any(row['text'] == 'paragraph three' for row in opened['payload']['excerpts']))
            self.assertEqual(opened['payload']['m6']['source_survey']['coverage']['unassessed_interval_count'],
                             len(expected_spans))
            # An admitted packet is not exposed until its response receipt is
            # durable. Respond with another read action, which must not assess.
            engine.reply(opened['request_id'], choose(opened, 'read_survey_region', region_ref=third['region_ref']))
            engine.execute_pending()
            report = engine.inspect()['source_survey']
            self.assertEqual(report['coverage']['assessed_bytes'], 0)
            self.assertEqual(report['coverage']['unassessed_spans'], expected_spans)
            self.assertEqual(report['coverage']['exposed_bytes'],
                len('paragraph one'.encode()) + len('paragraph three'.encode()))
            self.assertEqual(engine.context().get('source_gate', {}), {})

    def test_skip_hide_reopen_and_read_preserve_unassessed_bytes_without_fake_exposure(self):
        text = 'skip this region\nkeep this region'
        with TemporaryDirectory() as directory:
            engine, _tools = self.make_engine(directory, text=text)
            preview = engine.prepare(admit=False)
            rows = preview['payload']['m6']['survey_browser']['map']['items']
            skipped = rows[1]
            skipped_span = skipped['span_bytes']
            engine.step(lambda p: choose(p, 'skip_source_region', region_ref=skipped['region_ref'],
                                          reason='Skip this procedural paragraph for now.'))

            hidden = engine.prepare(admit=False)['payload']['m6']['survey_browser']['hidden']['items']
            self.assertTrue(any(row['span_bytes'] == skipped_span for row in hidden))
            after_skip = engine.inspect()['source_survey']['coverage']
            self.assertEqual(after_skip['skipped_unassessed_bytes'], skipped_span[1]-skipped_span[0])
            self.assertEqual(after_skip['exposed_bytes'], len('skip this region'.encode()))

            hidden_ref = next(row['region_ref'] for row in hidden if row['span_bytes'] == skipped_span)
            engine.step(lambda p: choose(p, 'reopen_source_region', region_ref=hidden_ref))
            reopened = engine.prepare(admit=False)['payload']['m6']['survey_browser']['map']['items']
            reopened_row = next(row for row in reopened if row['span_bytes'] == skipped_span)
            engine.step(lambda p: choose(p, 'read_survey_region', region_ref=reopened_row['region_ref']))
            admitted = engine.prepare()

            self.assertTrue(any(row['text'] == 'keep this region' for row in admitted['payload']['excerpts']))
            engine.reply(admitted['request_id'], choose(admitted, 'read_survey_region', region_ref=reopened_row['region_ref']))
            engine.execute_pending()
            after_read = engine.inspect()['source_survey']['coverage']
            self.assertEqual(after_read['assessed_bytes'], 0)
            self.assertEqual(after_read['unassessed_bytes'], after_skip['unassessed_bytes'])
            self.assertEqual(after_read['skipped_unassessed_bytes'], after_skip['skipped_unassessed_bytes'])
            self.assertEqual(after_read['exposed_bytes'], len('skip this region'.encode()) + skipped_span[1]-skipped_span[0])
            self.assertEqual(len(engine.context()['survey']['skipped']), 1)

    def test_raw_region_read_preserves_original_case_bytes_and_map_offsets(self):
        path = Path('data/task1_train_files_2026/cases/021095.txt')
        if not path.exists():
            self.skipTest('Original pilot source 021095.txt is unavailable')
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        paragraphs = [
            {'handle': '5', 'span_bytes': [3005, 3584]},
            {'handle': '18', 'span_bytes': [7580, 8574]},
        ]
        with TemporaryDirectory() as directory:
            engine, tools = self.make_engine(directory, text=raw.decode('utf-8'), paragraphs=paragraphs)
            self.assertEqual(tools.a.source_hash, digest)
            preview = engine.prepare(admit=False)
            target = next(row for row in preview['payload']['m6']['survey_browser']['map']['items']
                          if row['span_bytes'] == [7580, 8574])
            engine.step(lambda p: choose(p, 'read_survey_region', region_ref=target['region_ref']))
            opened = engine.prepare()
            expected = raw[7580:8574].decode('utf-8')
            row = next(row for row in opened['payload']['excerpts'] if row['span_bytes'] == [7580, 8574])
            self.assertEqual(row['text'], expected)
            self.assertEqual(row['case_id'], 'A')
            self.assertEqual(engine.context()['survey']['policy'], 'model_controlled_v1')

            engine.reply(opened['request_id'], choose(opened, 'read_survey_region', region_ref=target['region_ref']))
            engine.execute_pending()
            delivered = engine._runtime.delivered[('A', digest)]
            self.assertEqual(delivered, [[3005, 3584], [7580, 8574]])
            status = engine.inspect()['source_survey']
            self.assertEqual(status['coverage']['unassessed_spans'], [[3005, 3584], [7580, 8574]])
            self.assertEqual(status['coverage']['assessed_bytes'], 0)

    def test_original_paragraph_three_can_be_skipped_before_its_raw_interval_is_delivered(self):
        path = Path('data/task1_train_files_2026/cases/021095.txt')
        if not path.exists():
            self.skipTest('Original pilot source 021095.txt is unavailable')
        raw = path.read_bytes()
        marker = raw.index(b'[3]')
        next_marker = raw.index(b'[4]', marker)
        start = raw.rfind(b'\n', 0, marker) + 1
        end = raw.rfind(b'\n', marker, next_marker)
        region = [start, end]
        paragraphs = [
            {'handle': 'before-3', 'span_bytes': [0, start]},
            {'handle': '3', 'span_bytes': region},
        ]
        with TemporaryDirectory() as directory:
            engine, _tools = self.make_engine(directory, text=raw.decode('utf-8'), paragraphs=paragraphs)
            preview = engine.prepare(admit=False)
            self.assertTrue(any(row['span_bytes'] == region and row['paragraph_handle'] == '3'
                                for row in preview['payload']['m6']['survey_browser']['map']['items']))
            target = next(row for row in preview['payload']['m6']['survey_browser']['map']['items']
                          if row['span_bytes'] == region)
            engine.step(lambda p: choose(p, 'skip_source_region', region_ref=target['region_ref'],
                                          reason='Skip paragraph 3 while prioritizing the preceding source.'))

            delivered = engine._runtime.delivered[('A', sha256(raw).hexdigest())]
            self.assertFalse(any(left < region[1] and region[0] < right for left, right in delivered))
            self.assertEqual(engine.context()['survey']['skipped'][-1]['spans'], [region])
            hidden = engine.prepare(admit=False)['payload']['m6']['survey_browser']['hidden']['items']
            self.assertTrue(any(row['span_bytes'] == region for row in hidden))
            self.assertEqual(engine.context().get('source_gate', {}), {})


if __name__ == '__main__':
    unittest.main()
