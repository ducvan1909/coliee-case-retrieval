"""Engine and runner integration using synthetic data and deterministic replies."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness import RunIdentity
from pipeline_v2.agent_harness.contracts import HarnessError, ModelReply, WorkflowPaused
from pipeline_v2.agent_harness.selection import select_supported_cases, selector_fingerprint
from pipeline_v2.experiments.context_manager_v2 import source_gate, survey_policy
from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import OPTION, enforce_isolation, validate_option
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.cm4_modal_runtime.retrieval_policy import verify_accepted_queries
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests.test_engine import count as count_tokens
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as passage_review_fixtures
from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import HybridBinding, PassageTools
from pipeline_v2.tests.test_m6_adaptive import source
from pipeline_v2.m6 import AdaptiveConfig


ROOT = Path(__file__).resolve().parents[4]


class _Journal:
    def admissions(self):
        return []


class _Cache:
    journal = _Journal()

    def usage(self):
        return {}


class CompactSurveyRuntimeTests(unittest.TestCase):
    def make_engine(self, directory, *, compact_survey=OPTION, text_override=None):
        text = text_override or ('The court applied Smith and later followed Brown. Another source sentence.\n'
                'The court referred to Baker and applied it.\n')
        tools = PassageTools()
        tools.a = source('A', text)
        cursor = 0
        paragraphs = []
        for index, part in enumerate(text.splitlines(), 1):
            if part:
                end = cursor + len(part.encode('utf-8'))
                paragraphs.append({'handle': f'p{index}', 'span_bytes': [cursor, end]})
            cursor += len(part.encode('utf-8')) + 1
        tools.query_paragraphs = tuple(paragraphs)
        tools.hybrid = HybridBinding(tools)
        rows = {'A': tools.a, 'B_A': tools.b, 'B_B': tools.c}
        identity = RunIdentity('compact-survey-test', 'A', tools.a.source_hash,
                               'synthetic-candidate-set', 'fixture-index', 'fixture-profile',
                               'offline-model', 'fixture-prompt', 'fixture-tools', 'fixture-tokenizer')
        engine = Engine(
            directory, identity=identity, tools=tools, count_tokens=count_tokens,
            raw_reader=lambda case_id: rows[case_id].text.encode('utf-8'),
            config=AdaptiveConfig(channel='hybrid'), hybrid_search=tools.hybrid, gate_enabled=True,
            dual_search=DualSearch(lambda _query, docs: [float(len(docs) - index) for index, _ in enumerate(docs)]),
            selector=select_supported_cases, selector_fingerprint=selector_fingerprint(),
            survey_completion_policy=survey_policy.POLICY,
            source_query_contract=source_gate.QUERY_CONTRACT,
            query_source_context_policy='writer_source_v1',
            compact_survey=compact_survey,
        )
        # CM4's runner sets this from the sealed plan before prepare().
        engine.survey_first = compact_survey is not None
        return engine, tools

    @staticmethod
    def reply_all_negative(engine, prepared):
        ids = prepared['manifest']['compact_batch']['primary_unit_ids']
        payload = {'st': 'complete', 'needs': [], 'ns': ids, 'mc': [], 'cont': None}
        engine.reply(prepared['request_id'], action=json.dumps(payload),
                     transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
        engine.execute_pending()

    @staticmethod
    def reply_with_need(engine, prepared):
        ids = prepared['manifest']['compact_batch']['primary_unit_ids']
        payload = {'st': 'complete',
                   'needs': [{'refs': [ids[0]], 'anc': None, 'attr': 'court',
                              'rc': 'authority_reference', 'ok': True,
                              'rq': 'Smith authority rule and Brown application'}],
                   'ns': ids[1:], 'mc': [], 'cont': None}
        engine.reply(prepared['request_id'], action=json.dumps(payload),
                     transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
        engine.execute_pending()

    def test_exact_config_is_pinned_and_invalid_config_fails_before_request_admission(self):
        self.assertEqual(validate_option(OPTION), OPTION)
        bad = dict(OPTION, max_output_tokens=2048)
        with self.assertRaises(HarnessError):
            validate_option(bad)

        with TemporaryDirectory(prefix='compact-survey-pin-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            with self.assertRaises(HarnessError):
                self.make_engine(directory, compact_survey=bad)
            engine, _ = self.make_engine(directory)
            self.assertEqual(engine.harness.config['cm23']['compact_survey'], OPTION)
            preview = engine.prepare(admit=False)
            self.assertEqual(preview['status'], 'ready')
            self.assertEqual(engine.state().usage()['requests'], 0)

    def test_fake_reply_flows_through_existing_admission_receipt_action_and_resume(self):
        with TemporaryDirectory(prefix='compact-survey-ledger-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            self.assertIn('compact_batch', engine._manifest(engine.state().in_flight))
            self.reply_all_negative(engine, opened)
            state = engine.state()
            self.assertIsNone(state.in_flight)
            self.assertIsNone(state.pending_action)
            self.assertEqual(state.usage()['requests'], 1)
            self.assertEqual(engine.context()['survey']['phase'], 'retrieval')

            # Recreate the Engine over the same ledger and verify the E1 pins/state restore.
            resumed, _ = self.make_engine(directory)
            self.assertEqual(resumed.context()['compact_survey']['status'], 'complete')
            self.assertEqual(resumed.harness.config['cm23']['compact_survey'], OPTION)
            downstream = resumed.prepare(admit=False)
            action_names = {branch['properties']['action']['const']
                            for branch in downstream['manifest']['schema']['anyOf']}
            self.assertNotIn('compact_survey_batch', action_names)

    def test_positive_need_becomes_a_verified_v5_permit_and_uses_inherited_search_fixture(self):
        with TemporaryDirectory(prefix='compact-survey-full-fixture-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, tools = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            self.reply_with_need(engine, opened)

            context = engine.context()
            gate = context['source_gate']
            permits = [row for row in gate.values() if row['status'] == 'approved']
            self.assertEqual(len(permits), 1)
            permit = permits[0]
            self.assertEqual(permit['source_query_contract'], source_gate.QUERY_CONTRACT)
            self.assertEqual(permit['decision'], 'search_needed')
            self.assertEqual(permit['provenance_kind'], 'model_e1_compact')
            self.assertEqual(permit['decision_revision'], 1)
            self.assertEqual(permit['requested_args']['retrieval_query'], 'Smith authority rule and Brown application')
            self.assertEqual(permit['proposition']['span_bytes'], [0, len('The court applied Smith and later followed Brown. '.encode('utf-8'))])
            verified = verify_accepted_queries(context, engine.events())
            self.assertTrue(verified)

            retrieval = engine.prepare(admit=False)
            names = {branch['properties']['action']['const']
                     for branch in retrieval['manifest']['schema']['anyOf']}
            self.assertIn('search_cases_by_issue', names)
            engine.step(lambda prepared: choose(prepared, 'search_cases_by_issue'))
            self.assertIn('Smith authority rule and Brown application', tools.hybrid.queries)
            after_search = engine.prepare(admit=False)
            candidates = after_search['payload']['m6']['cm_page']['candidates']
            self.assertEqual([row['case_id'] for row in candidates], ['B_A', 'B_B'])

            # Exercise the inherited candidate review and final prediction using
            # the same frozen retrieval fixture. This is a protocol fixture only.
            engine.identity_check_enabled = True
            review = passage_review_fixtures.PassageReviewTests()
            opened, _cards = review.survey_then_open(engine, 'B_A')
            fields = review.identity_check_fields(opened)
            roles = {key: [value['items']['enum'][0]] for key, value in fields.items()}
            engine.step({'action': 'request_identity_check', 'args': roles})
            args = {'identity_relation': 'same_decision',
                    'reason': 'The scripted candidate fixture expresses the same rule.',
                    'bridge': 'The source and candidate fixture provide matching context.',
                    'a_refs': roles['a_refs'], 'b_refs': roles['b_rule_refs'],
                    'identity_refs': roles['b_identity_refs']}
            engine.step({'action': 'conclude_candidate', 'args': args})

            opened_b, _cards = review.survey_then_open(engine, 'B_B')
            fields_b = review.identity_check_fields(opened_b)
            roles_b = {key: [value['items']['enum'][0]] for key, value in fields_b.items()}
            engine.step({'action': 'request_identity_check', 'args': roles_b})
            engine.step({'action': 'conclude_candidate', 'args': {
                'identity_relation': 'insufficient_evidence',
                'reason': 'The synthetic candidate lacks matching identity evidence.',
                'bridge': 'The available candidate context does not establish the same authority.',
                'a_refs': roles_b['a_refs'], 'b_refs': roles_b['b_rule_refs'],
                'identity_refs': roles_b['b_identity_refs'],
            }})

            query_summary = engine.prepare(admit=False)
            self.assertIn('conclude_search_query', [tool['name'] for tool in query_summary['payload']['available_tools']])
            engine.step(lambda prepared: choose(prepared, 'conclude_search_query', outcome='resolved',
                                                 reason='Both candidate cases have explicit conclusions.'))
            finish = engine.prepare(admit=False)
            self.assertIn('finish_case_review', [tool['name'] for tool in finish['payload']['available_tools']])
            engine.step(lambda prepared: choose(prepared, 'finish_case_review', reason='complete_policy'))
            self.assertEqual(engine.state().final['prediction'], ['B_A'])
            self.assertEqual(engine.state().final['stop_reason'], 'complete')
            self.assertEqual(len(engine.context()['source_gate']), 3)

    def test_same_permit_e1_and_legacy_survey_have_equal_downstream_result(self):
        """Pair E1 with a naturally produced legacy v5 permit on the same source span."""
        results = []
        for use_e1 in (True, False):
            with self.subTest(use_e1=use_e1), TemporaryDirectory(prefix='compact-survey-paired-') as name:
                directory = Path(name) / 'cases' / '0001-A'
                directory.mkdir(parents=True)
                engine, tools = self.make_engine(directory, compact_survey=OPTION if use_e1 else None)
                engine.survey_first = True
                if use_e1:
                    opened = engine.prepare(admit=True)
                    self.reply_with_need(engine, opened)
                else:
                    prepared = engine.prepare(admit=False)
                    engine.step(lambda p: choose(
                        p, 'assess_source_need', paragraph_ref='p1', proposition_ref='p1.s1',
                        signal_ref='p1.s1', decision='search_needed', attribution='court',
                        reason_code='authority_reference', reason='The query case applies Smith and follows Brown.',
                        context_complete=True, sufficient_for_search=True,
                        retrieval_query='Smith authority rule and Brown application'))
                    # Cover the remaining two source sentence spans explicitly under
                    # the legacy survey, then close it through its public action.
                    for _ in range(3):
                        pending = engine.prepare(admit=False)
                        available = {item['name'] for item in pending['payload']['available_tools']}
                        if 'complete_source_survey' in available:
                            break
                        segment_map = pending['payload']['m6'].get('source_gate_segments', {})
                        remaining = [ref for ref in segment_map if ref != 'p1.s1']
                        self.assertTrue(remaining, pending['payload']['m6'].keys())
                        engine.step(lambda p, ref=remaining[0]: choose(
                            p, 'assess_source_need', proposition_ref=ref, decision='no_search_needed',
                            attribution='court', reason_code='facts',
                            reason='This source span contains no additional authority need.',
                            context_complete=True, sufficient_for_search=True))
                    pending = engine.prepare(admit=False)
                    self.assertIn('complete_source_survey', {item['name'] for item in pending['payload']['available_tools']})
                    engine.step(lambda p: choose(p, 'complete_source_survey', reason='All source spans were assessed.'))

                context = engine.context()
                permits = [row for row in context['source_gate'].values() if row.get('status') == 'approved']
                self.assertEqual(len(permits), 1)
                permit = permits[0]
                self.assertEqual(permit['source_query_contract'], source_gate.QUERY_CONTRACT)
                self.assertEqual(permit['source_hash'], tools.a.source_hash)
                self.assertEqual(permit['proposition']['span_bytes'], [0, 50])
                self.assertEqual(permit['requested_args']['retrieval_query'], 'Smith authority rule and Brown application')
                self.assertTrue(verify_accepted_queries(context, engine.events()))

                retrieval = engine.prepare(admit=False)
                self.assertIn('search_cases_by_issue', [tool['name'] for tool in retrieval['payload']['available_tools']])
                engine.step(lambda p: choose(p, 'search_cases_by_issue'))
                candidates = engine.prepare(admit=False)['payload']['m6']['cm_page']['candidates']
                order = [row['case_id'] for row in candidates]
                self.assertEqual(order, ['B_A', 'B_B'])
                engine.identity_check_enabled = True
                review = passage_review_fixtures.PassageReviewTests()
                for case_id, relation, reason, bridge in (
                    ('B_A', 'same_decision', 'The scripted candidate expresses the same rule.',
                     'The source and candidate fixture provide matching context.'),
                    ('B_B', 'insufficient_evidence', 'The synthetic candidate lacks matching identity evidence.',
                     'The available candidate context does not establish the same authority.'),
                ):
                    opened, _cards = review.survey_then_open(engine, case_id)
                    fields = review.identity_check_fields(opened)
                    roles = {key: [value['items']['enum'][0]] for key, value in fields.items()}
                    engine.step({'action': 'request_identity_check', 'args': roles})
                    engine.step({'action': 'conclude_candidate', 'args': {
                        'identity_relation': relation, 'reason': reason, 'bridge': bridge,
                        'a_refs': roles['a_refs'], 'b_refs': roles['b_rule_refs'],
                        'identity_refs': roles['b_identity_refs'],
                    }})
                engine.step(lambda p: choose(p, 'conclude_search_query', outcome='resolved',
                                             reason='Both candidate cases have explicit conclusions.'))
                engine.step(lambda p: choose(p, 'finish_case_review', reason='complete_policy'))
                self.assertEqual(engine.state().final['prediction'], ['B_A'])
                conclusions = next(iter(engine.context()['candidate_conclusions'].values()))
                decisions = {case_id: row['decision'] for case_id, row in conclusions.items()}
                self.assertEqual(decisions, {'B_A': 'select', 'B_B': 'not_select'})
                results.append((order, decisions, engine.state().final['prediction']))
        self.assertEqual(results[0], results[1])

    def test_same_unit_continuation_survives_engine_restart_and_closes_exact_spans(self):
        with TemporaryDirectory(prefix='compact-survey-continuation-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            first = engine.prepare(admit=True)
            ids = first['manifest']['compact_batch']['primary_unit_ids']
            payload = {'st': 'continuation_required',
                       'needs': [{'refs': ['S001'], 'anc': 'The court applied Smith', 'attr': 'court',
                                  'rc': 'authority_reference', 'ok': True, 'rq': 'Smith authority partial proposition'}],
                       'ns': ['S002', 'S003'], 'mc': [],
                       'cont': {'next_id': 'S001', 'pending_ids': ['S001'], 'same_unit': True}}
            engine.reply(first['request_id'], action=json.dumps(payload),
                         transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            engine.execute_pending()
            partial = engine.context()['compact_survey']
            self.assertEqual(partial['pending_unit_ids'], ['S001'])
            self.assertEqual(partial['queue'][0]['primary_unit_ids'], ['S001'])
            self.assertFalse(any(left < 50 and right > 0 for left, right in partial['settled_spans']))

            # Reopen the append-only run; the next admission must remain on the
            # same E1 controller and use the queued same-unit continuation.
            resumed, _ = self.make_engine(directory)
            second = resumed.prepare(admit=True)
            self.assertEqual(second['manifest']['compact_batch']['primary_unit_ids'], ['S001'])
            second_payload = {'st': 'complete',
                              'needs': [{'refs': ['S001'], 'anc': 'The court applied Smith and later followed Brown.',
                                         'attr': 'court', 'rc': 'authority_reference', 'ok': True,
                                         'rq': 'Smith and Brown authority source'}],
                              'ns': [], 'mc': [], 'cont': None}
            resumed.reply(second['request_id'], action=json.dumps(second_payload),
                          transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            resumed.execute_pending()
            final_state = resumed.context()['compact_survey']
            self.assertEqual(final_state['status'], 'complete')
            self.assertEqual(final_state['pending_unit_ids'], [])
            self.assertEqual(len(final_state['accepted_needs']), 2)
            self.assertEqual(resumed.context()['survey']['phase'], 'retrieval')
            self.assertEqual(resumed.state().usage()['requests'], 2)

    def test_unknown_receipt_pauses_and_does_not_admit_a_second_request(self):
        with TemporaryDirectory(prefix='compact-survey-unknown-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            with self.assertRaises(WorkflowPaused):
                engine.reply(opened['request_id'], status='unknown',
                             transport_metadata={'backend': 'offline_fixture', 'submission_attempted': True,
                                                 'call_id': 'fixture-unknown-1'})
            self.assertEqual(engine.state().usage()['requests'], 1)
            self.assertTrue(engine.state().last_receipt['status'] == 'unknown')
            with self.assertRaises(HarnessError):
                engine.prepare(admit=True)
            self.assertEqual(engine.state().usage()['requests'], 1)

    def test_restart_with_admitted_unresolved_request_never_resends(self):
        with TemporaryDirectory(prefix='compact-survey-admission-restart-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            self.assertEqual(engine.state().usage()['requests'], 1)
            resumed, _ = self.make_engine(directory)
            result = resumed.prepare(admit=True)
            self.assertEqual(result['status'], 'blocked_unknown')
            self.assertEqual(resumed.state().usage()['requests'], 1)
            self.assertTrue(resumed.state().final)
            self.assertEqual(resumed.state().final['stop_detail'], 'interrupted_request_unknown')

    def test_restart_after_received_action_matches_uninterrupted_commit(self):
        contexts = []
        for resume_after_receive in (False, True):
            with self.subTest(resume_after_receive=resume_after_receive), TemporaryDirectory(
                    prefix='compact-survey-receipt-restart-') as name:
                directory = Path(name) / 'cases' / '0001-A'
                directory.mkdir(parents=True)
                engine, _ = self.make_engine(directory)
                opened = engine.prepare(admit=True)
                ids = opened['manifest']['compact_batch']['primary_unit_ids']
                answer = {'st': 'complete', 'needs': [], 'ns': ids, 'mc': [], 'cont': None}
                engine.reply(opened['request_id'], action=answer,
                    telemetry=ModelReply(action=answer, input_tokens=opened['input_tokens'],
                                          output_tokens=17, latency_ms=11.0),
                    transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
                self.assertIsNotNone(engine.state().pending_action)
                if resume_after_receive:
                    engine, _ = self.make_engine(directory)
                    self.assertIsNotNone(engine.state().pending_action)
                engine.execute_pending()
                contexts.append(engine.context())
        for field in ('compact_survey', 'source_gate', 'survey', 'mode'):
            self.assertEqual(contexts[0].get(field), contexts[1].get(field))
        self.assertEqual(contexts[0]['survey']['phase'], 'retrieval')

    def test_source_drift_after_provider_response_records_usage_and_blocks_without_acceptance(self):
        with TemporaryDirectory(prefix='compact-survey-receive-drift-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            ids = opened['manifest']['compact_batch']['primary_unit_ids']
            payload = {'st': 'complete', 'needs': [{'refs': [ids[0]], 'anc': None, 'attr': 'court',
                       'rc': 'authority_reference', 'ok': True, 'rq': 'Smith authority source'}],
                       'ns': ids[1:], 'mc': [], 'cont': None}
            engine.store.raw_reader = lambda _case_id: b'wrong query case bytes'
            with self.assertRaises(WorkflowPaused):
                engine.reply(opened['request_id'], action=payload,
                    telemetry=ModelReply(action=payload, input_tokens=839, output_tokens=37, latency_ms=41.0),
                    transport_metadata={'backend': 'offline_fixture', 'submission_attempted': True,
                                        'call_id': 'fixture-drift-received'})
            state = engine.state()
            self.assertEqual(state.usage()['requests'], 1)
            self.assertEqual(state.usage()['reported_input_tokens'], 839)
            self.assertEqual(state.usage()['reported_output_tokens'], 37)
            self.assertIsNone(state.in_flight)
            self.assertIsNone(state.pending_action)
            self.assertEqual(engine.context()['compact_survey']['status'], 'blocked')
            self.assertEqual(engine.context()['compact_survey']['accepted_needs'], [])
            self.assertEqual(engine.context().get('source_gate', {}), {})
            self.assertEqual(state.last_receipt['schema_validation'], 'rejected')

    def test_source_drift_between_receipt_and_commit_is_a_durable_local_failure(self):
        with TemporaryDirectory(prefix='compact-survey-commit-drift-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            ids = opened['manifest']['compact_batch']['primary_unit_ids']
            payload = {'st': 'complete', 'needs': [{'refs': [ids[0]], 'anc': None, 'attr': 'court',
                       'rc': 'authority_reference', 'ok': True, 'rq': 'Smith authority source'}],
                       'ns': ids[1:], 'mc': [], 'cont': None}
            engine.reply(opened['request_id'], action=payload,
                telemetry=ModelReply(action=payload, input_tokens=839, output_tokens=37, latency_ms=41.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': True,
                                    'call_id': 'fixture-drift-commit'})
            self.assertIsNotNone(engine.state().pending_action)
            engine.store.raw_reader = lambda _case_id: b'changed query case bytes'
            with self.assertRaises(WorkflowPaused):
                engine.execute_pending()
            state = engine.state()
            self.assertEqual(state.usage()['requests'], 1)
            self.assertEqual(state.usage()['reported_input_tokens'], 839)
            self.assertEqual(state.usage()['reported_output_tokens'], 37)
            self.assertIsNone(state.in_flight)
            self.assertIsNone(state.pending_action)
            self.assertIsNone(state.active_action)
            self.assertEqual(engine.context()['compact_survey']['status'], 'blocked')
            self.assertEqual(engine.context()['compact_survey']['accepted_needs'], [])
            self.assertEqual(engine.context().get('source_gate', {}), {})
            actions = [row for row in engine.events() if row.get('kind') == 'action_result']
            self.assertTrue(actions)
            self.assertEqual(actions[-1]['status'], 'error')

    def test_repair_then_split_preserves_lineage_and_primary_batch_numbering(self):
        text = ''.join(f'The court considered synthetic authority topic {i} and stated a distinct rule.\n'
                       for i in range(1, 41))
        with TemporaryDirectory(prefix='compact-survey-split-accounting-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory, text_override=text)
            current = engine.prepare(admit=True)
            root = current['manifest']['compact_batch']['batch_id']
            self.assertEqual(root, 'B001')
            for _ in range(2):
                engine.reply(current['request_id'], action='{',
                    telemetry=ModelReply(action='{', input_tokens=current['input_tokens'],
                                          output_tokens=1, latency_ms=5.0),
                    transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
                current = engine.prepare(admit=True)
            split_trigger = current
            self.assertEqual(split_trigger['manifest']['compact_batch']['request_kind'], 'repair')
            engine.reply(split_trigger['request_id'], action='{',
                telemetry=ModelReply(action='{', input_tokens=split_trigger['input_tokens'],
                                      output_tokens=1, latency_ms=5.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})

            for _ in range(2):
                child = engine.prepare(admit=True)
                desc = child['manifest']['compact_batch']
                self.assertEqual(desc['request_kind'], 'split_child')
                self.assertEqual(desc['origin_batch_id'], root)
                self.assertEqual(desc['parent_request_id'], split_trigger['request_id'])
                ids = desc['primary_unit_ids']
                answer = {'st': 'complete', 'needs': [], 'ns': ids, 'mc': [], 'cont': None}
                engine.reply(child['request_id'], action=answer,
                    telemetry=ModelReply(action=answer, input_tokens=child['input_tokens'],
                                          output_tokens=20, latency_ms=5.0),
                    transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
                engine.execute_pending()

            ordinary = engine.prepare(admit=True)['manifest']['compact_batch']
            self.assertEqual(ordinary['request_kind'], 'primary')
            self.assertEqual(ordinary['batch_id'], 'B002')
            compact = engine.context()['compact_survey']
            self.assertEqual(compact['split_events'], 1)
            self.assertEqual(compact['split_children'], 2)

    def test_isolation_requires_experimental_worktree_and_prefixed_run(self):
        self.assertTrue(ROOT.name == 'coliee-case-retrieval')
        directory = ROOT / 'cache' / 'cm4-runs' / 'compact-survey-isolation' / 'cases' / '0001-A'
        self.assertEqual(enforce_isolation(ROOT, directory), directory.resolve())
        with TemporaryDirectory(prefix='outside-compact-survey-') as outside:
            with self.assertRaises(HarnessError):
                enforce_isolation(ROOT, Path(outside))

    def test_survey_only_stops_at_closed_gate_before_helper_admission(self):
        from pipeline_v2.experiments.cm4_local_runtime.runner import LocalRunControl, survey_scope_boundary
        with TemporaryDirectory(prefix='compact-survey-only-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            self.reply_all_negative(engine, opened)
            with self.assertRaises(LocalRunControl) as caught:
                survey_scope_boundary(engine, _Cache(), directory, {'acceptance_scope': 'survey_only_v1'})
            self.assertEqual(caught.exception.status, 'PAUSED')
            self.assertEqual(caught.exception.detail, 'acceptance_scope_reached')
            report = json.loads((directory / 'SURVEY_ACCEPTANCE.json').read_text(encoding='utf-8'))
            self.assertEqual(report['helper_admissions'], 0)
            self.assertTrue(report['scope_complete'])
            self.assertFalse(report['workflow_complete'])

    def test_anchor_coverage_mismatch_repairs_into_exclusive_multi_unit_null_anchor(self):
        with TemporaryDirectory(prefix='compact-survey-anchor-repair-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            ids = opened['manifest']['compact_batch']['primary_unit_ids']
            self.assertGreaterEqual(len(ids), 3)
            # First reply supplies a 1-sentence anchor for a 2-sentence need -> repairable anchor_coverage_mismatch.
            bad = {'st': 'complete',
                   'needs': [{'refs': [ids[0], ids[1]], 'anc': 'The court applied Smith',
                              'attr': 'court', 'rc': 'authority_reference', 'ok': True,
                              'rq': 'Smith authority rule and Brown application'}],
                   'ns': ids[2:], 'mc': [], 'cont': None}
            engine.reply(opened['request_id'], action=bad,
                telemetry=ModelReply(action=bad, input_tokens=opened['input_tokens'],
                                     output_tokens=40, latency_ms=10.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            repaired_req = engine.prepare(admit=True)
            self.assertEqual(repaired_req['manifest']['compact_batch']['request_kind'], 'repair')
            self.assertIn('set anc=null', repaired_req['payload']['compact_survey'])
            fixed = {'st': 'complete',
                     'needs': [{'refs': [ids[0], ids[1]], 'anc': None,
                                'attr': 'court', 'rc': 'authority_reference', 'ok': True,
                                'rq': 'Smith authority rule and Brown application'}],
                     'ns': ids[2:], 'mc': [], 'cont': None}
            engine.reply(repaired_req['request_id'], action=fixed,
                telemetry=ModelReply(action=fixed, input_tokens=repaired_req['input_tokens'],
                                     output_tokens=32, latency_ms=10.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            engine.execute_pending()
            ctx = engine.context()
            self.assertEqual(ctx['survey']['phase'], 'retrieval')
            self.assertEqual(len(ctx['compact_survey']['accepted_needs']), 1)
            self.assertEqual(ctx['compact_survey']['accepted_needs'][0]['source_refs'], [ids[0], ids[1]])

    def test_first_attempt_pass_succeeds_when_initial_catalog_has_no_batch_excerpts(self):
        with TemporaryDirectory(prefix='compact-survey-empty-catalog-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            # Simulate real large-case runtime where initial_result does not pre-populate
            # batch sentence excerpts in state.catalog before request_result is written.
            orig_state = engine._state
            def state_with_empty_catalog(*args, **kwargs):
                st = orig_state(*args, **kwargs)
                if st.in_flight is not None and not st.receipts:
                    st.catalog.clear()
                return st
            engine._state = state_with_empty_catalog
            ids = opened['manifest']['compact_batch']['primary_unit_ids']
            payload = {'st': 'complete', 'needs': [], 'ns': ids, 'mc': [], 'cont': None}
            engine.reply(opened['request_id'], action=json.dumps(payload),
                         transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            engine._state = orig_state
            engine.execute_pending()
            self.assertEqual(engine.context()['survey']['phase'], 'retrieval')
            self.assertEqual(engine.state().usage()['requests'], 1)
            self.assertEqual(engine.state().last_receipt['schema_validation'], 'passed')

    def test_anchor_not_found_quote_typo_triggers_repair_instead_of_fatal_pause(self):
        with TemporaryDirectory(prefix='compact-survey-anchor-typo-repair-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            ids = opened['manifest']['compact_batch']['primary_unit_ids']
            typo = {'st': 'complete',
                    'needs': [{'refs': [ids[0]], 'anc': "The court applied 'Smith'",
                               'attr': 'court', 'rc': 'authority_reference', 'ok': True,
                               'rq': 'Smith authority rule'}],
                    'ns': ids[1:], 'mc': [], 'cont': None}
            engine.reply(opened['request_id'], action=typo,
                telemetry=ModelReply(action=typo, input_tokens=opened['input_tokens'],
                                     output_tokens=30, latency_ms=10.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            repaired_req = engine.prepare(admit=True)
            self.assertEqual(repaired_req['manifest']['compact_batch']['request_kind'], 'repair')
            self.assertIn('copy exact verbatim characters', repaired_req['payload']['compact_survey'])
            fixed = {'st': 'complete',
                     'needs': [{'refs': [ids[0]], 'anc': None,
                                'attr': 'court', 'rc': 'authority_reference', 'ok': True,
                                'rq': 'Smith authority rule'}],
                     'ns': ids[1:], 'mc': [], 'cont': None}
            engine.reply(repaired_req['request_id'], action=fixed,
                telemetry=ModelReply(action=fixed, input_tokens=repaired_req['input_tokens'],
                                     output_tokens=28, latency_ms=10.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            engine.execute_pending()
            self.assertEqual(engine.context()['survey']['phase'], 'retrieval')
            self.assertEqual(len(engine.context()['compact_survey']['accepted_needs']), 1)

    def test_in_response_contradictory_coverage_repairs_while_prior_response_contradiction_stays_fatal(self):
        with TemporaryDirectory(prefix='compact-survey-contra-repair-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            ids = opened['manifest']['compact_batch']['primary_unit_ids']
            # In-response contradiction: same units in both ns and cont.pending_ids -> repairable.
            bad = {'st': 'continuation_required', 'needs': [], 'ns': ids, 'mc': [],
                   'cont': {'next_id': ids[0], 'pending_ids': ids, 'same_unit': True}}
            engine.reply(opened['request_id'], action=bad,
                telemetry=ModelReply(action=bad, input_tokens=opened['input_tokens'],
                                     output_tokens=30, latency_ms=10.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            repaired_req = engine.prepare(admit=True)
            self.assertEqual(repaired_req['manifest']['compact_batch']['request_kind'], 'repair')
            fixed = {'st': 'complete', 'needs': [], 'ns': ids, 'mc': [], 'cont': None}
            engine.reply(repaired_req['request_id'], action=fixed,
                telemetry=ModelReply(action=fixed, input_tokens=repaired_req['input_tokens'],
                                     output_tokens=20, latency_ms=10.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            engine.execute_pending()
            self.assertEqual(engine.context()['survey']['phase'], 'retrieval')

    def test_partial_anchor_on_completed_sentence_settles_unit_and_preserves_verbatim_proposition(self):
        with TemporaryDirectory(prefix='compact-survey-partial-settle-') as name:
            directory = Path(name) / 'cases' / '0001-A'
            directory.mkdir(parents=True)
            engine, _ = self.make_engine(directory)
            opened = engine.prepare(admit=True)
            ids = opened['manifest']['compact_batch']['primary_unit_ids']
            # Two anchored needs on S001 leaving ' and ' unquoted between them, with st='complete'.
            reply = {'st': 'complete',
                     'needs': [
                         {'refs': [ids[0]], 'anc': 'The court applied Smith',
                          'attr': 'court', 'rc': 'authority_reference', 'ok': True,
                          'rq': 'Smith authority rule'},
                         {'refs': [ids[0]], 'anc': 'later followed Brown',
                          'attr': 'court', 'rc': 'authority_reference', 'ok': True,
                          'rq': 'Brown authority rule'},
                     ],
                     'ns': ids[1:], 'mc': [], 'cont': None}
            engine.reply(opened['request_id'], action=reply,
                telemetry=ModelReply(action=reply, input_tokens=opened['input_tokens'],
                                     output_tokens=48, latency_ms=10.0),
                transport_metadata={'backend': 'offline_fixture', 'submission_attempted': False})
            engine.execute_pending()
            ctx = engine.context()
            self.assertEqual(ctx['survey']['phase'], 'retrieval')
            self.assertIn(ids[0], ctx['compact_survey']['completed_unit_ids'])
            props = sorted(row['proposition']['text'] for row in ctx['source_gate'].values()
                           if row.get('proposed_decision') == 'search_needed')
            self.assertEqual(props, ['The court applied Smith', 'later followed Brown'])

    def test_planner_skip_unit_ids_never_requeues_already_completed_units(self):
        from pipeline_v2.experiments.context_manager_v2.compact_survey.planner import PlannerConfig, plan_batches
        from pipeline_v2.experiments.context_manager_v2.compact_survey.source_repr import prepare_source
        from pipeline_v2.experiments.context_manager_v2.compact_survey.tokenizer_runtime import RuntimeTokenizer
        raw = b'Sentence one. Sentence two. Sentence three.\n'
        prepared = prepare_source(raw, {'paragraphs': [{'handle': 'p1', 'span_bytes': [0, len(raw) - 1]}]}, 'hole.txt')
        tok = RuntimeTokenizer(lambda data: max(1, (len(data) + 3) // 4))
        plan = plan_batches(prepared, tok, PlannerConfig(), skip_unit_ids={'S002'})
        self.assertEqual(plan.status, 'PLANNED')
        self.assertEqual(plan.batches[0].primary_unit_ids, ['S001', 'S003'])


if __name__ == '__main__':
    unittest.main()
