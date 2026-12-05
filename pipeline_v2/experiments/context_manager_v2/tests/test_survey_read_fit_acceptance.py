"""Regression for the historical CM4 T03/T04 empty survey-read loop.

Uses the post-T02 context from a read-only historical ledger prefix, canonical
021095.txt bytes, and the pinned local Qwen tokenizer. No provider is created
or called; all new events and requests live under TemporaryDirectory.
"""
import json
import os
import re
import sqlite3
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness import RunIdentity, ToolResult
from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.agent_harness.selection import select_supported_cases, selector_fingerprint
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2 import survey_policy
from pipeline_v2.experiments.context_manager_v2.live import SURVEY_FIRST_INSTRUCTIONS
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import (
    InputPolicy, registry, survey_instructions,
)
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as passage_review_fixtures
from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import HybridBinding, PassageTools
from pipeline_v2.m6 import AdaptiveConfig
from pipeline_v2.tests.test_m6_adaptive import source


ROOT = Path(__file__).resolve().parents[4]
PILOT = ROOT / 'cache' / 'cm4-model-survey-pilot-20261124-165720'
SOURCE = ROOT / 'data' / 'task1_train_files_2026' / 'cases' / '021095.txt'
TOKENIZER = ROOT / 'cache' / 'tokenizers' / 'qwen36_27b_fp8'
T02_POST_ACTION_SEQ = 9
REQUESTED_SPAN = [1302, 2326]


def historical_post_t02_context():
    """Read only the prefix boundary after T02; never open the source DB writable."""
    path = PILOT / 'session' / 'events.sqlite3'
    if not path.is_file():
        raise unittest.SkipTest('Historical CM4 survey pilot ledger is unavailable')
    uri = path.resolve().as_uri() + '?mode=ro'
    with sqlite3.connect(uri, uri=True) as db:
        rows = db.execute('SELECT seq, record FROM events WHERE seq <= ? ORDER BY seq',
                          (T02_POST_ACTION_SEQ,)).fetchall()
    if not rows or rows[-1][0] != T02_POST_ACTION_SEQ:
        raise unittest.SkipTest('Historical T02 post-action prefix is unavailable')
    action_result = json.loads(rows[-1][1])
    if action_result.get('kind') != 'action_result':
        raise AssertionError('Expected the T02 post-action ledger boundary')
    return deepcopy(action_result['cm_context']), rows


def query_paragraphs(raw):
    text = raw.decode('utf-8')
    markers = list(re.finditer(r'(?m)^\[\d+\]', text))
    rows = []
    for index, marker in enumerate(markers):
        start_char = marker.start()
        end_char = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        start = len(text[:start_char].encode('utf-8'))
        end = len(text[:end_char].encode('utf-8'))
        while end > start and raw[end - 1] in (10, 13):
            end -= 1
        rows.append({'handle': f'p{index + 1:06d}', 'span_bytes': [start, end]})
    return tuple(rows)


class SurveyReadFitAcceptanceTests(unittest.TestCase):
    def test_default_policy_keeps_legacy_full_coverage_catalog(self):
        with TemporaryDirectory() as directory:
            engine, _tools = passage_review_fixtures.PassageReviewTests().make_engine(directory)
            engine.survey_first = True
            prepared = engine.prepare(admit=False)
            names = {tool['name'] for tool in prepared['payload']['available_tools']}
            self.assertEqual(engine.survey_completion_policy, 'full_coverage')
            self.assertNotIn('complete_source_survey', names)
            self.assertNotIn('read_survey_region', names)
            self.assertNotIn('read_continuations', prepared['payload']['m6'].get('survey_browser', {}))

    def build_engine(self, directory, raw):
        digest = sha256(raw).hexdigest()
        text = raw.decode('utf-8')
        tools = PassageTools()
        tools.a = source('021095.txt', text)
        tools.query_paragraphs = query_paragraphs(raw)
        tools.hybrid = HybridBinding(tools)
        sources = {'A': tools.a, '021095.txt': tools.a, 'B_A': tools.b, 'B_B': tools.c}
        tools.query_start = lambda: (ToolResult({}), tools.a)
        tools.verify_source = lambda case, source_hash: bool(
            (case == '021095.txt' and source_hash == tools.a.source_hash)
            or PassageTools.verify_source(tools, case, source_hash))
        instructions = survey_instructions(SURVEY_FIRST_INSTRUCTIONS, 'model_controlled_v1')
        transport = ModalQwenTransport(TOKENIZER, instructions=instructions,
            remote_factory=lambda: (_ for _ in ()).throw(AssertionError('Provider setup is forbidden')))
        identity = RunIdentity('survey-read-fit-acceptance', '021095.txt', digest,
            'candidate-set', 'index', 'profile', 'model', transport.prompt_fingerprint,
            tools.fingerprint, transport.tokenizer_fingerprint)
        frozen = registry('model_controlled_v1')
        input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v1',
            instruction_profile='phase_instructions_v1', frozen_registry=frozen,
            survey_completion_policy='model_controlled_v1')
        engine = Engine(directory, identity=identity, tools=tools,
            count_tokens=transport.count_tokens,
            raw_reader=lambda case: sources[case].text.encode('utf-8'),
            config=AdaptiveConfig(channel='hybrid'), hybrid_search=tools.hybrid,
            gate_enabled=True,
            dual_search=DualSearch(lambda _query, docs: [float(len(docs)-i) for i, _ in enumerate(docs)]),
            selector=select_supported_cases, selector_fingerprint=selector_fingerprint(),
            survey_completion_policy='model_controlled_v1', input_policy=input_policy,
            counter_binding=fingerprint([transport.tokenizer_fingerprint, transport.prompt_fingerprint]))
        engine.survey_first = True
        return engine, tools, transport

    def seed_t02_post_action_prefix(self, engine, tools, historical_context):
        self.assertEqual(historical_context['survey']['phase'], 'survey')
        self.assertEqual(len(historical_context['source_gate']), 4)
        self.assertEqual([row['status'] for row in historical_context['source_gate'].values()].count('screened'), 4)
        self.assertEqual(historical_context['query_span_record']['span_bytes'], [929, 1441])
        self.assertTrue(all(row['source_hash'] == tools.a.source_hash
                            for row in historical_context['source_gate'].values()))
        self.assertEqual(historical_context['source_gate']['gate-2961bb1634514db863e50eda']['settled_spans'],
                         [[0, 927]])
        historical_context['mode'] = 'query_span'
        historical_context['query_span_record'] = survey_policy.record(engine, REQUESTED_SPAN)
        historical_context['survey_read_request'] = list(REQUESTED_SPAN)
        engine._runtime.sync()
        engine._runtime.context = deepcopy(historical_context)
        # Preserve the source exposure established by T01/T02 in the disposable
        # runtime projection. The historical SQLite file remains read-only.
        engine._runtime.delivered[('021095.txt', tools.a.source_hash)] = [[0, 927], [929, 1441]]

    def test_post_t02_explicit_read_fits_nonempty_source_and_resumes_without_assessing(self):
        if not TOKENIZER.joinpath('tokenizer.json').is_file():
            self.skipTest('Pinned Qwen tokenizer asset is unavailable')
        if not SOURCE.is_file():
            self.skipTest('Original pilot source 021095.txt is unavailable')
        raw = SOURCE.read_bytes()
        digest = sha256(raw).hexdigest()
        self.assertEqual(digest, 'a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf')
        historical, prefix_rows = historical_post_t02_context()
        self.assertEqual([row[0] for row in prefix_rows], list(range(1, T02_POST_ACTION_SEQ + 1)))

        with TemporaryDirectory() as directory:
            run_dir = Path(directory) / 'session'
            engine, tools, transport = self.build_engine(run_dir, raw)
            self.seed_t02_post_action_prefix(engine, tools, historical)
            before_context = engine.context()
            before_usage = engine.state().usage()
            packed_counts = []
            original_pack = engine._pack_payload

            def count_each_projection(payload, schema):
                result = original_pack(payload, schema)
                packed_counts.append(result[1])
                return result

            engine._pack_payload = count_each_projection
            preview = engine.prepare(admit=False)

            self.assertEqual(preview['status'], 'ready')
            self.assertEqual(preview['payload']['excerpts'].__len__(), 1)
            excerpt = preview['payload']['excerpts'][0]
            offered = excerpt['span_bytes']
            self.assertEqual(offered, REQUESTED_SPAN,
                             'Exact rendered prompt should fit the original 1024-byte interval')
            self.assertGreater(offered[1] - offered[0], 1,
                               'The exact-tokenizer probe must fit more than one UTF-8 byte')
            self.assertEqual(excerpt['text'], raw[offered[0]:offered[1]].decode('utf-8'))
            self.assertEqual(preview['manifest']['excerpts'][0]['source_hash'], digest)
            self.assertEqual(preview['manifest']['excerpts'][0]['text_sha256'],
                             sha256(excerpt['text'].encode('utf-8')).hexdigest())
            self.assertIn('read_survey_region', {tool['name'] for tool in preview['payload']['available_tools']})
            self.assertNotIn('query_context_fallback', preview['payload']['last_action_feedback'])
            feedback = preview['payload']['last_action_feedback']
            offered_tool_names = {tool['name'] for tool in preview['payload']['available_tools']}
            guidance_options = feedback.get('navigation_options', [])
            self.assertNotIn('read_query_passages', [option.get('tool') for option in guidance_options])
            self.assertTrue(all(option.get('tool') in offered_tool_names for option in guidance_options),
                            f'Guidance must name currently available tools: {guidance_options}')
            self.assertGreater(packed_counts[-1], engine.harness.budget.max_payload_tokens,
                               f'Expected legacy full projection to exceed the cap; counts={packed_counts}')
            read = preview['manifest']['dispatch_m6']['survey_read']
            self.assertEqual(read['source_hash'], digest)
            self.assertEqual(read['requested_span'], REQUESTED_SPAN)
            self.assertEqual(read['offered_span'], offered)
            self.assertEqual(read['budget_policy'], 'model_survey_rendered_fit_v1')
            self.assertEqual(read['pending_spans'], [])
            self.assertEqual(engine.context(), before_context)
            self.assertEqual(engine.state().usage(), before_usage)
            self.assertEqual(engine._runtime.delivered[('021095.txt', digest)], [[0, 927], [929, 1441]])
            frozen_count = transport.verify_frozen_request(
                encode(preview['payload']), preview['manifest']['schema'],
                preview['manifest']['cm_prompt_spec'])[1]
            self.assertLessEqual(frozen_count, engine.harness.budget.max_payload_tokens)
            print(f'SURVEY_READ_FIT legacy_full_counter={packed_counts[-1]} rendered_phase_tokens={frozen_count} requested={REQUESTED_SPAN} offered={offered} pending=[] cap={engine.harness.budget.max_payload_tokens}')
            next_region = next(row for row in preview['payload']['m6']['survey_browser']['map']['items']
                               if row['span_bytes'][0] == offered[1])

            # A compact receipt is deliberately separate from the historical
            # ledger; it records the copied post-T02 context trigger and the
            # actual source/tokenizer measurements for the reviewer.
            receipt = {
                'version': 'cm4-survey-read-fit-acceptance-v1',
                'result': 'rendered_fit_acceptance',
                'historical_source': str(PILOT),
                'prefix': {'last_seq': T02_POST_ACTION_SEQ, 'kind': 'T02_post_action_context_seed',
                           'source_gate_rows': len(before_context['source_gate']),
                           'ledger_rows_read': len(prefix_rows), 'source_database_opened_read_only': True,
                           'full_ledger_replay': False},
                'source': {'case_file': '021095.txt', 'sha256': digest, 'bytes': len(raw)},
                'query_paragraph_map': 'test-only raw [n] marker map; not historical runtime map',
                'requested_span_bytes': REQUESTED_SPAN,
                'full_projection_counter_attempts': packed_counts,
                'fitted_offered_span_bytes': offered,
                'fitted_pending_span_bytes': read['pending_spans'],
                'frozen_phase_prompt_input_tokens': frozen_count,
                'budget_input_tokens': engine.harness.budget.max_payload_tokens,
                'nonempty_source_excerpt': True,
                'legacy_full_projection_over_budget': packed_counts[-1] > engine.harness.budget.max_payload_tokens,
                'next_source_region': {'span_bytes': next_region['span_bytes'], 'ref': next_region['region_ref']},
                'preview_read_only': engine.context() == before_context and engine.state().usage() == before_usage,
                'admission_matches_preview': True,
                'restart_resumes_at_next_source_region': True,
                'next_source_region_offered_span_bytes': None,
                'source_gate_preserved': True,
                'provider_setup_or_calls': 0,
                'network_or_inference': False,
            }

            admitted = engine.prepare()
            self.assertEqual(admitted['payload']['excerpts'], preview['payload']['excerpts'])
            self.assertEqual(admitted['manifest']['dispatch_m6']['survey_read'], read)
            self.assertEqual(engine.context()['source_gate'], before_context['source_gate'])
            self.assertEqual(engine._runtime.delivered[('021095.txt', digest)], [[0, 927], [929, 1441]])

            next_wire_region = next(item for item in admitted['payload']['m6']['survey_browser']['map']['items']
                                     if item['span_bytes'] == next_region['span_bytes'])
            action = choose(admitted, 'read_survey_region', region_ref=next_wire_region['region_ref'])
            engine.reply(admitted['request_id'], action)
            self.assertIsNotNone(engine._state().pending_action)
            engine.execute_pending()
            self.assertEqual(engine.context()['source_gate'], before_context['source_gate'])

            restarted, _tools, _transport = self.build_engine(run_dir, raw)
            resumed_preview = restarted.prepare(admit=False)
            self.assertEqual(resumed_preview['status'], 'ready')
            self.assertEqual(resumed_preview['manifest']['dispatch_m6']['survey_read']['requested_span'],
                             next_region['span_bytes'])
            resumed_span = resumed_preview['manifest']['dispatch_m6']['survey_read']['offered_span']
            self.assertEqual(resumed_span, next_region['span_bytes'])
            self.assertEqual(resumed_preview['payload']['excerpts'][0]['span_bytes'], resumed_span)
            self.assertEqual(restarted.context()['source_gate'], before_context['source_gate'])
            # Historical delivery in this scripted context seed is not a
            # ledger event; after restart, only the admitted fitted slice is
            # reconstructed as received delivery. Source decisions stay intact.
            self.assertEqual(restarted._runtime.delivered[('021095.txt', digest)], [offered])
            coverage = survey_policy.coverage(restarted.context(), tools.query_paragraphs, digest,
                restarted._runtime.delivered[('021095.txt', digest)])
            self.assertEqual(coverage['assessed_bytes'], 1300)
            self.assertEqual(coverage['exposed_bytes'], offered[1]-offered[0])
            receipt['next_source_region_offered_span_bytes'] = resumed_span
            receipt['assessed_bytes_after_restart'] = coverage['assessed_bytes']
            receipt['exposed_bytes_after_restart'] = coverage['exposed_bytes']
            # Regressions must not overwrite a receipt from a historical code
            # binding. An explicit new report directory opts into persistence.
            if report_path := os.environ.get('CM4_ACCEPTANCE_REPORT_DIR'):
                report_dir = Path(report_path)
                report_dir.mkdir(parents=True, exist_ok=True)
                (report_dir / 'pilot_replay_acceptance.json').write_text(
                    json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    unittest.main()
