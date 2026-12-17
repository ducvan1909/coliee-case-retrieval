"""Independent Q2.3c checks using only the fixed Q2.3b synthetic Engine fixture."""
import json
from copy import deepcopy
from hashlib import sha256
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from pipeline_v2.agent_harness.contracts import fingerprint

from pipeline_v2.experiments.cm4_local_runtime import plan
from pipeline_v2.experiments.cm4_local_runtime import runner as local_runner
from pipeline_v2.experiments.cm4_local_runtime import train_run
from pipeline_v2 import run as named_run_cli
from pipeline_v2.experiments.cm4_modal_runtime.compact_profile_telemetry import collect, read_snapshot
from pipeline_v2.experiments.context_manager_v2 import case_profile_projection as projection
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as _passage_review
from pipeline_v2.experiments.context_manager_v2.tests import test_compact_profile_integration as _q23b_fixture
from pipeline_v2.reviews.cm4_quality_q2_3b.engine_fixture import make_engine, open_review, FixtureTools
from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import provider_body
from pipeline_v2.agent_harness import ToolResult, ModelReply


class CompactProfileOperationalTests(unittest.TestCase):
    def test_named_run_cli_passes_only_selected_entry_config_to_factory(self):
        config_path = 'fixture/openrouter-local-case-profile.json'
        with patch('pipeline_v2.experiments.cm4_local_runtime.train_run.train',
                   return_value={'status': 'DRY_RUN', 'provider_calls': 0}) as train:
            with redirect_stdout(StringIO()):
                status = named_run_cli.main(['train', '--query', '000001.txt', '--name', 'fixture',
                    '--config', config_path, '--root', str(Path.cwd())])
        self.assertEqual(status, 0)
        self.assertEqual(train.call_args.kwargs['config'], config_path)
        self.assertNotIn('compact_case_profile', train.call_args.kwargs)

    def test_inspect_rejects_plan_policy_tampering_against_entry_before_resume(self):
        root = Path.cwd().resolve()
        entry = plan._entry(root, plan.FULL_CASE_ENTRY)
        entry['compact_case_profile'] = {'version': projection.VERSION, 'mode': 'CORE'}
        plan_value = {
            'version': plan.FULL_CASE_VERSION, 'root': str(root), 'entry_path': plan.FULL_CASE_ENTRY,
            'acceptance_scope': 'full_case_v1', 'entry': deepcopy(entry),
            'options': {'survey_integrity_policy': deepcopy(entry['survey_integrity_policy']),
                        'compact_case_profile': {'version': projection.VERSION, 'mode': 'CORE_WITH_JUDGES'}},
            'manifest': {'files': {}}, 'configuration': {}, 'helper_bindings': {},
            'local_provider_wait': plan.LOCAL_PROVIDER_WAIT,
        }
        with patch('pipeline_v2.experiments.cm4_local_runtime.plan.storage.read', return_value=plan_value), \
             patch('pipeline_v2.experiments.cm4_local_runtime.plan._entry', return_value=entry), \
             patch('pipeline_v2.experiments.cm4_local_runtime.plan.helper_bindings',
                   side_effect=AssertionError('must reject before helper validation')):
            with self.assertRaisesRegex(ValueError, 'entry/options mismatch'):
                plan.inspect(root, root / 'fixture' / 'PLAN.json')

    def test_named_run_case_identity_rejects_changed_profile_mode(self):
        original_entry = {'compact_case_profile': {'version': projection.VERSION, 'mode': 'CORE'}}
        changed_entry = {'compact_case_profile': {'version': projection.VERSION, 'mode': 'CORE_WITH_JUDGES'}}
        row = {'query_id': '000001.txt', 'source_sha256': 'source-hash', 'run_relative': 'cases/0001/'}
        manifest = {'entry': original_entry, 'helper_bindings': {}, 'cases': [row]}
        saved_plan = {'query_id': row['query_id'], 'source_sha256': row['source_sha256'],
                      'entry': changed_entry, 'acceptance_scope': 'full_case_v1',
                      'helper_bindings': {}, 'fresh': True, 'inherited_state': False, 'history_source': None}
        with self.assertRaisesRegex(ValueError, 'Case plan differs'):
            train_run._check_plan_identity(saved_plan, manifest, row)

    def test_direct_engine_factory_rejects_unsupported_profile_before_helper_setup(self):
        invalid_plan = {
            'options': {'compact_case_profile': {'version': projection.VERSION, 'mode': 'CORE'}},
            'entry': {'compact_case_profile': {'version': projection.VERSION, 'mode': 'OFF'}},
        }
        with patch('pipeline_v2.experiments.cm4_modal_runtime.configured.verify_helper_models',
                   side_effect=AssertionError('helper setup must not be reached')):
            with self.assertRaisesRegex(ValueError, 'entry/options mismatch'):
                with local_runner.runtime(Path.cwd(), Path.cwd() / 'fixture', invalid_plan):
                    self.fail('invalid profile policy unexpectedly entered runtime')

    def _exercise_actual_local_runtime_factory_mode(self):
        from contextlib import ExitStack
        from pipeline_v2.experiments.context_manager_v2.tests.test_compact_profile_integration import fixture_transport
        with TemporaryDirectory() as temp:
            root = Path(temp)
            directory = root / 'named' / 'cases' / '0001-case'
            directory.mkdir(parents=True)
            tools = FixtureTools()
            source_root = root / 'data/task1_train_files_2026/cases'
            source_root.mkdir(parents=True)
            for case_id, row in tools.rows.items():
                (source_root / case_id).write_bytes(row.text.encode('utf-8'))
            files = {f'data/task1_train_files_2026/cases/{case}':
                     {'sha256': row.source_hash, 'bytes': len(row.text.encode('utf-8'))}
                     for case, row in tools.rows.items()}
            snapshot = {'full_manifest_sha256': 'full-snapshot', 'sparse_manifest_sha256': 'sparse-snapshot',
                        'embedding_fingerprint': 'embed-fingerprint', 'collection': 'fixture-collection'}
            mode = getattr(self, '_factory_mode', 'CORE')
            option = None if mode == 'MISSING' else {'version': projection.VERSION, 'mode': mode}
            entry = {'qdrant_url': 'http://127.0.0.1:6333'}
            options = {'survey_completion_policy': 'full_coverage',
                'catalog_profile': 'full', 'instruction_profile': 'full',
                'source_query_contract': 'cm4-source-bound-v2', 'loop_guard_mode': 'stop',
                'retrieval_policy': None}
            if option is not None:
                entry['compact_case_profile'] = option
                options['compact_case_profile'] = option
            local_plan = {
                'query_id': tools.a.case_id, 'source_sha256': tools.a.source_hash, 'entry': entry,
                'options': options,
                'settings': {'byte_budget': 2400, 'map_limit': 10,
                    'query_navigation': {'mode': 'hierarchical', 'max_children': 6, 'leaf_bytes': 1024,
                                         'map_max_tokens': 2400, 'snippet_chars': 96},
                    'budget': {'max_requests': None, 'max_actions': None, 'max_input_tokens': None,
                               'max_total_tokens': None, 'max_payload_tokens': 9000, 'max_output_tokens': 1024,
                               'max_retries': 0},
                    'embedding_budget': {'max_requests': None, 'max_input_tokens': None},
                    'adaptive_config': {'channel': 'hybrid', 'search_limit': 50, 'read_limit': 3,
                                        'no_progress_actions': None, 'max_reviews': 1, 'audit_untriggered': 1}},
                'configuration': {'policy': {'pool_limit': 50, 'review_limit': 1}, 'resources': {}},
                'effective_controller': {}, 'manifest': {'files': files,
                    'profile': {'embedding': {'query_instruction': 'Find passages relevant to the legal query.',
                                              'max_tokens': 512}},
                    'retrieval': {'expected_snapshot': snapshot}},
                'execution_target': {}, 'helper_bindings': {}, 'helpers_bound': True,
            }

            class Lexical:
                binding = {'manifest.json': snapshot['full_manifest_sha256']}
                index_binding = {'manifest.json': snapshot['sparse_manifest_sha256']}
                manifest = {'embedding_fingerprint': snapshot['embedding_fingerprint'],
                            'collection': snapshot['collection'],
                            'profile': {'embedding': {'query_instruction': 'Find passages relevant to the legal query.',
                                                      'max_tokens': 512}}}
                def close(self): pass

            class Sources:
                def close(self): pass
                def search_case(self, *args, **kwargs): return {'hits': []}

            class Hybrid:
                fingerprint = 'q23c-local-runtime-fixture-hybrid-v1'
                def __init__(self, *args, **kwargs): pass
                def close(self): pass
                def remaining(self): return {'requests': 10, 'input_tokens': 100000}
                def usage(self): return {}

            class Cache:
                def __init__(self, *args, **kwargs): self.installs=[]
                def install(self, *, resuming): self.installs.append(resuming)
                def close(self): pass
                def _resources(self):
                    return SimpleNamespace(db=SimpleNamespace(session=SimpleNamespace(headers={}))), object()

            transport = fixture_transport.transport(root / 'provider-journal', 'E:/Git/coliee-case-retrieval')
            # Use the same mock tokenizer/formatter as Q2.3b; network factory is forbidden by the fixture.
            def open_runtime(stack):
                stack.enter_context(patch.object(local_runner, 'durable_api_transport', return_value=transport))
                stack.enter_context(patch('pipeline_v2.experiments.context_manager_v2.live.SparseSession', return_value=Lexical()))
                stack.enter_context(patch('pipeline_v2.experiments.context_manager_v2.live.SourceToolsSession', return_value=Sources()))
                stack.enter_context(patch('pipeline_v2.experiments.context_manager_v2.live.MapFirstQueryTools', return_value=tools))
                stack.enter_context(patch('pipeline_v2.experiments.context_manager_v2.live.HybridSearch', Hybrid))
                stack.enter_context(patch('pipeline_v2.experiments.cm4_modal_runtime.configured.verify_helper_models'))
                stack.enter_context(patch('pipeline_v2.experiments.cm4_modal_runtime.cache_bridge.CloudCacheManager', Cache))
                stack.enter_context(patch.object(local_runner, 'NoDirectRerank',
                    side_effect=lambda: (lambda query, documents: [1.0] * len(documents))))
                stack.enter_context(patch('pipeline_v2.experiments.cm4_modal_runtime.controller_budget.install_controller_budget'))
                def fixed_search(self, args):
                    row = self.b
                    lead = {'case_id': row.case_id, 'source_hash': row.source_hash, 'span_bytes': [2500, 2700],
                            'rank': 1, 'score': 1.0, 'open_ref': {'case_id': row.case_id,
                                'source_hash': row.source_hash, 'passage_ids': ['factory-fixture-rule']}}
                    return ToolResult({'hits': [{'case_id': row.case_id, 'score': 1.0,
                        'channels': {'passage_bm25': lead}}], 'query_case': self.a.case_id,
                        'query_sha256': sha256(args.get('text','').encode('utf-8')).hexdigest(),
                        'request_id': 'factory-fixed-mock', 'timings': {}, 'model_requests': 0,
                        'channels': {'case_bm25': [], 'passage_bm25': [], 'dense_passage': []}},
                        candidates=(row.case_id,))
                stack.enter_context(patch.object(FixtureTools, 'search_corpus', fixed_search))
                stack.enter_context(patch('pipeline_v2.experiments.cm4_local_runtime.schema_recovery.reviewed_bindings', return_value={}))
                return local_runner.runtime(root, directory, local_plan)

            with ExitStack() as patches:
                cm = open_runtime(patches)
                with cm as (engine, _, _, checkpoint):
                    expected_option = option if mode in ('CORE', 'CORE_WITH_JUDGES') else None
                    self.assertEqual(engine.compact_case_profile, expected_option)
                    # Keep the fixture's explicitly scripted Review sequence; no separate
                    # production campaign survey phase is being staged here.
                    engine.survey_first = False
                    original_reply = engine.reply
                    def scripted_reply(request_id, action=None, **kwargs):
                        admitted = engine.state().in_flight
                        if admitted and admitted['request_id'] == request_id:
                            kwargs['telemetry'] = ModelReply(action or '', admitted['admitted_input_tokens'],
                                admitted['output_token_cap'], 1.0)
                            kwargs.setdefault('transport_metadata', {'backend': 'fixed-offline-fixture'})
                        return original_reply(request_id, action, **kwargs)
                    engine.reply = scripted_reply
                    def fixed_dual(action, _execute_branch, _raw_reader):
                        row = tools.b
                        span = [2500, 2700]
                        hit = {'hit_ref': fingerprint([row.case_id, row.source_hash, span]),
                            'case_id': row.case_id, 'source_hash': row.source_hash, 'span_bytes': span,
                            'score': 1.0, 'case_rank': 1, 'rank': 1,
                            'open_ref': {'case_id': row.case_id, 'source_hash': row.source_hash,
                                         'passage_ids': ['factory-fixture-rule']},
                            'origins': [{'branch': 'fixture', 'channel': 'passage_bm25', 'rank': 1,
                                         'score': 1.0, 'open_ref': {'case_id': row.case_id,
                                         'source_hash': row.source_hash, 'passage_ids': ['factory-fixture-rule']}}]}
                        return ToolResult({'cm4_passage_review': True, 'hits': [hit],
                            'query_case': tools.a.case_id, 'm6_source_need': action['args']['_m6_need'],
                            'dual_retrieval': {'branches': [], 'case_union': [row.case_id],
                                'case_rrf': {row.case_id: 1.0 / 61}, 'rerank_pool': [row.case_id],
                                'missing_passage': [], 'scored_passages': [hit]}},
                            candidates=(row.case_id,))
                    engine.dual_search = fixed_dual
                    checkpoint('q23c_empty_telemetry')
                    telemetry_path = directory / 'COMPACT_PROFILE_TELEMETRY.json'
                    empty_telemetry = read_snapshot(telemetry_path)
                    self.assertEqual(empty_telemetry['admitted_requests'], 0)
                    from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
                    from pipeline_v2.experiments.context_manager_v2.cli import choose
                    engine.step(lambda p: screen(p, tools.proposition))
                    engine.step(lambda p: choose(p, 'search_cases_by_issue', issue=tools.proposition,
                                                  source_proposition=tools.proposition))
                    engine.survey_first = True
                    page = engine.prepare(admit=False)
                    if any(tool['name'] == 'show_context_page' for tool in page['payload']['available_tools']):
                        engine.step(lambda p: choose(p, 'show_context_page'))
                        page = engine.prepare(admit=False)
                    card = next(c for c in page['payload']['m6']['cm_page']['candidates']
                                if c['case_id'] == tools.b.case_id)
                    engine.step(choose(page, 'open_candidate_passages', candidate_ref=card['candidate_ref']))
                    prepared = engine.prepare(admit=True)
                    self.assertEqual(prepared['status'], 'ready')
                    if expected_option:
                        self.assertTrue(engine.last_case_profile_observation['included'])
                        self.assertIn('case_profile_hint', prepared['payload'])
                    else:
                        self.assertNotIn('case_profile_hint', prepared['payload'])
                    body, tokens = provider_body(prepared, engine.input_policy.transport)
                    self.assertEqual(tokens, prepared['input_tokens'])
                    if expected_option:
                        self.assertIn(prepared['payload']['case_profile_hint'], json.dumps(body, ensure_ascii=False))
                    checkpoint('q23c_nonempty_telemetry')
                    checkpoint('q23c_repeat_telemetry')
            telemetry_path = directory / 'COMPACT_PROFILE_TELEMETRY.json'
            telemetry = read_snapshot(telemetry_path)
            self.assertGreater(telemetry['admitted_requests'], 0)
            self.assertEqual(telemetry['included_requests'], 1 if mode in ('CORE', 'CORE_WITH_JUDGES') else 0)
            self.assertEqual(telemetry['admitted_requests'], engine.state().usage()['requests'])
            sealed_bytes = telemetry_path.read_bytes()
            corrupt = json.loads(sealed_bytes)
            corrupt['snapshot_sha256'] = ('0' if corrupt['snapshot_sha256'][0] != '0' else '1') + corrupt['snapshot_sha256'][1:]
            telemetry_path.write_text(json.dumps(corrupt), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                read_snapshot(telemetry_path)
            telemetry_path.write_bytes(sealed_bytes)

            with ExitStack() as patches:
                cm = open_runtime(patches)
                with cm as (restored, _, _, _):
                    expected_option = option if mode in ('CORE', 'CORE_WITH_JUDGES') else None
                    self.assertEqual(restored.compact_case_profile, expected_option)
                    self.assertEqual(restored.state().usage()['requests'], engine.state().usage()['requests'])

    def test_actual_local_runtime_factory_modes(self):
        for mode in ('MISSING', 'OFF', 'CORE', 'CORE_WITH_JUDGES'):
            with self.subTest(mode=mode):
                case = type(self)('_exercise_actual_local_runtime_factory_mode')
                case._factory_mode = mode
                result = unittest.TestResult()
                case.run(result)
                self.assertEqual(result.testsRun, 1)
                self.assertEqual(result.failures, [])
                self.assertEqual(result.errors, [])

    def test_four_historical_corpus_regressions_with_hash_verified_local_source_alias(self):
        main_cases = Path('E:/Git/coliee-case-retrieval/data/task1_train_files_2026/cases')
        expected = {
            '011064.txt': 'acc4dab89c16fb76a87fedcb4e62d2581a38f408bb96857ad1b025cfdeea5887',
            '070847.txt': '879def1bfa580dd62724a986d9594614b8d0b2709c05b16f923ad2654088af52',
            '021095.txt': 'a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf',
        }
        if any(not (main_cases / name).is_file() for name in expected):
            self.skipTest('Authorized corpus source unavailable; no source alias attempted')
        for name, digest in expected.items():
            raw = (main_cases / name).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(), digest, name)

        original_exists = Path.exists
        original_read_bytes = Path.read_bytes

        def aliased(path):
            relative = str(path).replace('\\', '/')
            prefix = 'data/task1_train_files_2026/cases/'
            if relative.startswith(prefix) and relative[len(prefix):] in expected:
                return main_cases / relative[len(prefix):]
            return path

        def exists(path):
            target = aliased(path)
            return original_exists(target)

        def read_bytes(path):
            target = aliased(path)
            return original_read_bytes(target)

        methods = (
            'test_aqua_gem_body_quote_is_not_offered_as_candidate_identity',
            'test_prothonotary_opening_is_offered_for_identity_check',
            'test_permit_only_dispatches_the_real_multiline_source_and_scoped_citation',
            'test_real_heading_cannot_search_and_negative_covers_only_the_selected_item',
        )
        result = unittest.TestResult()
        with patch.object(Path, 'exists', exists), patch.object(Path, 'read_bytes', read_bytes):
            for method in methods:
                _passage_review.PassageReviewTests(method).run(result)
        self.assertEqual(result.testsRun, 4)
        self.assertEqual(result.skipped, [])
        self.assertEqual(result.failures, [])
        self.assertEqual(len(result.errors), 1)
        errored_test, traceback = result.errors[0]
        self.assertEqual(errored_test._testMethodName, 'test_aqua_gem_body_quote_is_not_offered_as_candidate_identity')
        self.assertIn("KeyError: 'text'", traceback)

    def test_existing_config_selection_is_single_versioned_source_and_never_env_driven(self):
        self.assertIsNone(plan.profile_option({}))
        self.assertIsNone(plan.profile_option({'compact_case_profile': {
            'version': projection.VERSION, 'mode': 'OFF'}}))
        for mode in ('CORE', 'CORE_WITH_JUDGES'):
            option = {'compact_case_profile': {'version': projection.VERSION, 'mode': mode}}
            self.assertEqual(plan.profile_option(option), option['compact_case_profile'])
        for invalid in (
            {'version': projection.VERSION, 'mode': 'CORE', 'extra': 'ignored'},
            {'version': 'future-version', 'mode': 'CORE'},
            {'version': projection.VERSION, 'mode': 'ON'},
            {'version': projection.VERSION, 'mode': ['CORE']},
            'CORE', None,
        ):
            with self.subTest(invalid=invalid), self.assertRaises((ValueError, TypeError, Exception)):
                plan.profile_option({'compact_case_profile': invalid})

    def test_actual_engine_prepare_records_host_observation_without_payload_leak(self):
        with TemporaryDirectory() as directory:
            engine, tools, _ = make_engine(directory, mode='CORE_WITH_JUDGES')
            open_review(engine, tools)
            engine.input_policy = _q23b_fixture.CompactCaseProfileProjectionTests().local_policy(directory)
            baseline_telemetry = collect(engine)
            # First pass is inspection only; it must not create a durable admitted request.
            preview = engine.prepare(admit=False)
            repeated_preview = engine.prepare(admit=False)
            preview_telemetry = collect(engine)
            self.assertEqual(preview_telemetry['admitted_requests'], baseline_telemetry['admitted_requests'])
            self.assertEqual(preview['payload'], repeated_preview['payload'])
            self.assertIn('case_profile_hint', preview['payload'])

            admitted = engine.prepare(admit=True)
            observation = admitted['manifest']['compact_case_profile_observation']
            self.assertTrue(observation['eligible'])
            self.assertTrue(observation['included'])
            self.assertEqual(set(observation['fields']), {'neutral_citation', 'decision_date', 'judges'})
            self.assertGreaterEqual(observation['additional_input_tokens'], 0)
            self.assertIn('judges=', admitted['payload']['case_profile_hint'])
            # Candidate case's judge is already in visible excerpts; only query-case
            # observation is a legitimate addition for this fixture.
            self.assertIn('Justice Ana Ruiz', admitted['payload']['case_profile_hint'])
            self.assertNotIn('Justice Mira Chen', admitted['payload']['case_profile_hint'])
            provider, verified_tokens = provider_body(admitted, engine.input_policy.transport)
            provider_json = json.dumps(provider, ensure_ascii=False)
            self.assertEqual(verified_tokens, admitted['input_tokens'])
            self.assertIn('Justice Ana Ruiz', provider_json)
            self.assertNotIn('Justice Mira Chen', admitted['payload']['case_profile_hint'])
            wire = json.dumps(admitted['payload'], ensure_ascii=False)
            for telemetry_key in ('compact_case_profile_observation', 'additional_input_tokens', 'cpu_ms', 'wall_ms'):
                self.assertNotIn(telemetry_key, wire)

            tokenizer = engine.input_policy.transport.count_tokens
            with patch.object(engine.input_policy.transport, 'count_tokens', wraps=tokenizer) as count_tokens:
                summary = collect(engine)
                # Telemetry reads the recorded baseline/final counts; it adds no full-request tokenization.
                self.assertEqual(count_tokens.call_count, 0)
            self.assertEqual(summary['admitted_requests'], baseline_telemetry['admitted_requests'] + 1)
            self.assertEqual(summary['eligible_requests'], baseline_telemetry['eligible_requests'] + 1)
            self.assertEqual(summary['included_requests'], baseline_telemetry['included_requests'] + 1)
            self.assertEqual(summary['field_requests'], {
                'neutral_citation': baseline_telemetry['field_requests'].get('neutral_citation', 0) + 1,
                'decision_date': baseline_telemetry['field_requests'].get('decision_date', 0) + 1,
                'judges': baseline_telemetry['field_requests'].get('judges', 0) + 1})
            serialized_summary = json.dumps(summary, ensure_ascii=False)
            self.assertNotIn('Mira Chen', serialized_summary)
            self.assertNotIn('Neutral citation:', serialized_summary)
            self.assertNotIn('case_profile_hint', serialized_summary)

    def test_unsubmitted_physical_attempt_is_unknown_and_not_counted_as_sent(self):
        with TemporaryDirectory() as directory:
            engine, tools, _ = make_engine(directory, mode='CORE')
            open_review(engine, tools)
            engine.input_policy = _q23b_fixture.CompactCaseProfileProjectionTests().local_policy(directory)
            baseline = collect(engine)['admitted_requests']
            admitted = engine.prepare(admit=True)
            request_id = admitted['request_id']
            transport_dir = Path(directory) / 'transport'
            original = transport_dir / request_id
            retry = transport_dir / (request_id + '-retry1')
            original.mkdir(parents=True)
            retry.mkdir(parents=True)
            (original / 'attempt.json').write_text('{"secret":"PRIVATE-CREDENTIAL-CANARY"}', encoding='utf-8')
            (retry / 'attempt.json').write_text('{"payload":"PRIVATE-CASE-CONTENT-CANARY"}', encoding='utf-8')
            (original / 'response.json').write_text(
                '{"status_code":200,"body":"PRIVATE-RESPONSE-CANARY"}', encoding='utf-8')
            (retry / 'response.json').write_text(
                '{"status_code":200,"body":"PRIVATE-RETRY-CANARY"}', encoding='utf-8')

            class Transport:
                directory = transport_dir

            summary = collect(engine, Transport())
            self.assertEqual(summary['admitted_requests'], baseline + 1)
            self.assertEqual(summary['physical_attempt_records'], 2)
            self.assertEqual(summary['retry_attempt_records'], 1)
            self.assertEqual(summary['attempt_submission_unknown'], 2)
            row = next(r for r in summary['requests'] if r['request_id'] == request_id)
            self.assertEqual([a['submission'] for a in row['attempts']], ['UNKNOWN', 'UNKNOWN'])
            serialized = json.dumps(summary, ensure_ascii=False)
            self.assertNotIn('PRIVATE-CREDENTIAL-CANARY', serialized)
            self.assertNotIn('PRIVATE-CASE-CONTENT-CANARY', serialized)
            self.assertNotIn('PRIVATE-RESPONSE-CANARY', serialized)
            self.assertNotIn('PRIVATE-RETRY-CANARY', serialized)


if __name__ == '__main__':
    unittest.main()
