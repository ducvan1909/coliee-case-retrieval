"""Independent selection and restart regression checks for the train CLI."""
from contextlib import nullcontext, ExitStack
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.context_manager_v2 import citation_contract
from pipeline_v2.experiments import evaluate_local_campaign
from pipeline_v2 import run as cli

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_local_runtime import train_run


class TrainRunTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        runtime_paths = ('pipeline_v2/run.py', 'pipeline_v2/experiments/cm4_local_runtime/train_run.py')
        executing_root = Path(train_run.__file__).resolve().parents[3]
        for name in runtime_paths:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((executing_root / name).read_bytes())
        closure = patch.object(train_run, 'source_closure', return_value=runtime_paths)
        closure.start()
        self.addCleanup(closure.stop)
        self.artifacts = self.root / 'pipeline_v2/artifacts/m0_20261105_v2'
        self.artifacts.mkdir(parents=True)
        self.corpus = self.root / 'data/task1_train_files_2026/cases'
        self.corpus.mkdir(parents=True)
        self.sources = []
        for qid in ('000002.txt', '000031.txt', '000028.txt', '000092.txt'):
            raw = ('Source text for ' + qid).encode()
            (self.corpus / qid).write_bytes(raw)
            self.sources.append({'case_id': qid,
                'path': 'data/task1_train_files_2026/cases/' + qid,
                'sha256': sha256(raw).hexdigest(), 'byte_length': len(raw)})
        self.inventory = {'schema_version': 'pipeline-v2-inventory-1', 'split': 'train', 'sources': self.sources}
        self.cohort = {'schema_version': 'pipeline-v2-cohort-1',
            'eligible_query_ids': ['000031.txt', '000092.txt'],
            'excluded_queries': [{'case_id': '000002.txt', 'reasons': ['historical_exposure']}],
            'discovery_queries': ['000031.txt'], 'holdout_queries': []}
        self.seal = {'files': {}}
        for name, value in (('inventory.json', self.inventory), ('cohort.json', self.cohort)):
            raw = json.dumps(value).encode()
            (self.artifacts / name).write_bytes(raw)
            self.seal['files'][name] = {'sha256': sha256(raw).hexdigest(), 'byte_length': len(raw)}
        (self.artifacts / 'seal.json').write_text(json.dumps(self.seal), encoding='utf-8')

    def test_excluded_query_remains_valid(self):
        selected = train_run.select_queries(self.root, query='000002')
        self.assertEqual(selected['query_ids'], ['000002.txt'])

    def test_candidate_corpus_is_not_query_population(self):
        with self.assertRaises((ValueError, HarnessError)):
            train_run.select_queries(self.root, query='000028')

    def test_all_includes_excluded_and_eligible_queries_only(self):
        selected = train_run.select_queries(self.root, all_queries=True)
        self.assertEqual(selected['query_ids'], ['000002.txt', '000031.txt', '000092.txt'])

    def test_normalizes_and_deduplicates_list(self):
        selected = train_run.select_queries(self.root, queries=['000031', '000002.txt', '000031.txt'])
        self.assertEqual(set(selected['query_ids']), {'000002.txt', '000031.txt'})
        self.assertEqual(len(selected['query_ids']), 2)

    def test_query_file_selection(self):
        path = self.root / 'queries.txt'
        path.write_text('000031\n000002.txt\n000031.txt\n', encoding='utf-8')
        selected = train_run.select_queries(self.root, query_file=path)
        self.assertEqual(set(selected['query_ids']), {'000002.txt', '000031.txt'})

    def test_invalid_query_paths_rejected(self):
        for value in ('../000002.txt', 'cases/000002.txt', 'C:/000002.txt', '', '00002', '000002.json'):
            with self.subTest(value=value), self.assertRaises((ValueError, HarnessError)):
                train_run.select_queries(self.root, query=value)

    def test_selection_modes_are_exclusive(self):
        with self.assertRaises((ValueError, HarnessError)):
            train_run.select_queries(self.root, query='000002', all_queries=True)

    def test_inventory_seal_drift_rejected(self):
        path = self.artifacts / 'inventory.json'
        path.write_bytes(path.read_bytes() + b' ')
        with self.assertRaises((ValueError, HarnessError)):
            train_run.select_queries(self.root, query='000002')

    def test_selected_source_drift_rejected(self):
        (self.corpus / '000002.txt').write_bytes(b'changed query case')
        with self.assertRaises((ValueError, HarnessError)):
            train_run.select_queries(self.root, query='000002')

    def test_run_path_rejects_escape(self):
        for value in ('../escaped', '../../outside', 'C:/outside'):
            with self.subTest(value=value), self.assertRaises((ValueError, HarnessError)):
                train_run.run_path(self.root, value)


    def make_run(self, *, name='sample', ids=('000002', '000031')):
        config = self.root / 'runtime.json'
        config.write_text('{"runtime":1}', encoding='utf-8')
        runtime = self.root / 'runtime.py'
        runtime.write_text('VERSION=1', encoding='utf-8')
        entry = {'configuration': 'profile.json', 'acceptance_scope': 'full_case_v1'}
        inputs = (entry, {'embedding': 'bound', 'reranker': 'bound'},
                  {'runtime.json': storage.digest(config)}, {'runtime.py': storage.digest(runtime)})
        selection = train_run.select_queries(self.root, queries=list(ids))
        with patch.object(train_run, '_runtime_inputs', return_value=inputs):
            manifest = train_run.create_run(self.root, name, selection, config='runtime.json')
        return manifest

    def fake_prepare(self, root, directory, query_id, *, config, bindings):
        manifest = train_run.read_run(directory.parent.parent)
        row = next(r for r in manifest['cases'] if r['query_id'] == query_id)
        plan = {'query_id': query_id, 'source_sha256': row['source_sha256'],
                'entry': manifest['entry'], 'helper_bindings': bindings,
                'acceptance_scope': 'full_case_v1', 'fresh': True, 'inherited_state': False}
        storage.write(directory / 'PLAN.json', plan)
        return plan

    def fake_execute(self, root, directory, *, mode, **kwargs):
        plan = storage.read(directory / 'PLAN.json')
        if mode == 'preflight':
            value = {'status': 'PASS_LOCAL_OPENROUTER_PREPARE',
                     'plan_sha256': fingerprint(plan), 'helpers_bound': True,
                     'acceptance_scope': 'full_case_v1'}
            storage.write(directory / 'PREFLIGHT.json', value)
            return value
        self.save_result(directory)
        return {'status': 'TERMINAL'}

    def save_result(self, directory, *, partial=False, incomplete=False):
        plan = storage.read(directory / 'PLAN.json')
        context = {'citation_edges': {}}
        citation = citation_contract.reduce(context)
        result = {'context': context, 'state': {**citation,
            'config': {'cm23': {'run_binding': {'local_plan': plan}}},
            'stop_reason': 'failure' if incomplete else 'partial' if partial else 'complete',
            'workflow_complete': not partial and not incomplete,
            'review_status': 'partial_deferred_searches' if partial else 'complete',
            'survey_scope': 'full', 'fallback': False,
            'semantic_review_status': 'resolved', 'pending_candidate_pair_count': 0,
            'unresolved_source_need_ids': ['need-deferred'] if partial else [],
            'usage': {'requests': 3, 'reported_input_tokens': 120, 'reported_output_tokens': 8}},
            'controller_api_cost': {'requests': 3, 'known_cost_usd': 0.002}}
        storage.write(directory / 'RESULT.json', result)
        return result

    def execution_mocks(self, *, execute=None):
        stack = ExitStack()
        stack.enter_context(patch.object(train_run.plans, 'prepare', side_effect=self.fake_prepare))
        stack.enter_context(patch.object(train_run.plans, 'inspect', side_effect=lambda root, p: storage.read(p / 'PLAN.json')))
        stack.enter_context(patch.object(train_run.runner, 'execute', side_effect=execute or self.fake_execute))
        stack.enter_context(patch.object(train_run, 'credentials', side_effect=lambda *a: nullcontext()))
        return stack

    def test_dryrun_creates_no_run_or_provider_call(self):
        with patch.object(train_run, '_runtime_inputs', return_value=(
                {'configuration': 'profile'}, {}, {}, {})), patch.object(train_run.runner, 'execute') as execute:
            value = train_run.train(self.root, name='dry', query='000002', dry_run=True)
        self.assertEqual(value['status'], 'DRY_RUN')
        self.assertEqual(value['provider_calls'], 0)
        self.assertEqual(value['modal_calls'], 0)
        self.assertFalse((self.root / train_run.RUNS / 'dry').exists())
        execute.assert_not_called()

    def test_interrupted_preparation_resumes_missing_case_only(self):
        manifest = self.make_run()
        directory = Path(manifest['directory'])
        def interrupt(root, path, *, mode, **kwargs):
            if mode == 'preflight' and path.name.endswith('000031'):
                raise RuntimeError('interrupted preflight')
            return self.fake_execute(root, path, mode=mode, **kwargs)
        with self.execution_mocks(execute=interrupt):
            with self.assertRaisesRegex(RuntimeError, 'interrupted preflight'):
                train_run.execute_run(self.root, 'sample')
        first_proof = (directory / manifest['cases'][0]['run_relative'] / 'PREFLIGHT.json').read_bytes()
        calls = []
        def collect(root, path, *, mode, **kwargs):
            calls.append((path.name, mode))
            return self.fake_execute(root, path, mode=mode, **kwargs)
        with self.execution_mocks(execute=collect):
            value = train_run.resume_run(self.root, 'sample')
        self.assertEqual(value['status'], 'COMPLETE')
        self.assertEqual(sum(mode == 'preflight' for _, mode in calls), 1)
        self.assertEqual(first_proof, (directory / manifest['cases'][0]['run_relative'] / 'PREFLIGHT.json').read_bytes())
        self.assertEqual(calls, [('0002-000031', 'preflight'), ('0002-000031', 'resume')])

    def test_complete_saved_results_skip_inference_on_resume(self):
        self.make_run()
        with self.execution_mocks():
            train_run.execute_run(self.root, 'sample')
        with self.execution_mocks() as mocks, patch.object(train_run.runner, 'execute') as execute:
            value = train_run.resume_run(self.root, 'sample')
        execute.assert_not_called()
        self.assertEqual(value['status'], 'COMPLETE')

    def test_partial_result_retains_counters_and_usage(self):
        self.make_run(ids=('000002',))
        def partial(root, path, *, mode, **kwargs):
            if mode == 'preflight':
                return self.fake_execute(root, path, mode=mode, **kwargs)
            self.save_result(path, partial=True)
            return {'status': 'TERMINAL'}
        with self.execution_mocks(execute=partial):
            value = train_run.execute_run(self.root, 'sample')
        self.assertEqual(value['status'], 'COMPLETE_WITH_PARTIAL')
        row = value['cases'][0]
        self.assertEqual(row['status'], 'ACCEPTED_PARTIAL')
        self.assertEqual(row['unresolved_source_need_count'], 1)
        self.assertEqual(row['logical_requests'], 3)
        self.assertEqual(row['known_cost_usd'], 0.002)

    def test_pause_marks_root_and_active_case(self):
        manifest = self.make_run()
        directory = Path(manifest['directory'])
        row = manifest['cases'][0]
        case_dir = directory / row['run_relative']
        case_dir.mkdir(parents=True)
        train_run.write_status(directory, 'RUNNING', query_id=row['query_id'], run_relative=row['run_relative'])
        value = train_run.pause_run(self.root, 'sample')
        self.assertTrue((directory / 'PAUSE').is_file())
        self.assertTrue((case_dir / 'PAUSE').is_file())
        self.assertEqual(value['active_query_id'], row['query_id'])

    def test_runtime_checkout_byte_mismatch_rejects_execution(self):
        self.make_run()
        (self.root / 'pipeline_v2/run.py').write_bytes(b'changed CLI')
        with self.execution_mocks(), patch.object(train_run.runner, 'execute') as execute, self.assertRaisesRegex(ValueError, 'checkout'):
            train_run.resume_run(self.root, 'sample')
        execute.assert_not_called()

    def test_duplicate_writer_lock_blocks_execution(self):
        manifest = self.make_run()
        with train_run.runner.writer_lock(manifest['directory']), self.execution_mocks(), self.assertRaisesRegex(RuntimeError, 'writer'):
            train_run.resume_run(self.root, 'sample')

    def test_source_and_config_drift_block_before_provider(self):
        for file in ('runtime.json', 'data/task1_train_files_2026/cases/000002.txt'):
            with self.subTest(file=file):
                name = 'drift-' + ('config' if file == 'runtime.json' else 'source')
                self.make_run(name=name)
                path = self.root / file
                original = path.read_bytes()
                path.write_bytes(b'changed')
                with self.execution_mocks(), patch.object(train_run.runner, 'execute') as execute, self.assertRaisesRegex(ValueError, 'drift'):
                    train_run.resume_run(self.root, name)
                execute.assert_not_called()
                path.write_bytes(original)

    def test_incomplete_terminal_stops_before_next_case(self):
        self.make_run()
        calls = []
        def incomplete(root, path, *, mode, **kwargs):
            if mode == 'preflight':
                return self.fake_execute(root, path, mode=mode, **kwargs)
            calls.append(path.name)
            self.save_result(path, incomplete=True)
            return {'status': 'TERMINAL'}
        with self.execution_mocks(execute=incomplete):
            value = train_run.execute_run(self.root, 'sample')
        self.assertEqual(value['status'], 'BLOCKED')
        self.assertEqual(calls, ['0001-000002'])
        self.assertEqual(value['cases'][0]['logical_requests'], 3)

    def test_paused_case_retains_cost_and_helper_receipts(self):
        self.make_run()
        cost = {'requests': 2, 'known_cost_usd': 0.001, 'unknown_cost_requests': 1}
        helpers = {'components': {'embedding': {'requests': 1}}}
        def pause(root, path, *, mode, **kwargs):
            if mode == 'preflight':
                return self.fake_execute(root, path, mode=mode, **kwargs)
            return {'status': 'WAITING_RECONCILIATION', 'detail': 'unknown request',
                    'controller_api_cost': cost, 'helpers': helpers}
        with self.execution_mocks(execute=pause):
            value = train_run.execute_run(self.root, 'sample')
        self.assertEqual(value['status'], 'PAUSED')
        self.assertEqual(value['active_case_cost'], cost)
        self.assertEqual(value['active_case_helpers'], helpers)
        self.assertEqual(value['case_status'], 'WAITING_RECONCILIATION')

    def test_exception_retains_active_usage_provenance_and_log(self):
        manifest = self.make_run()
        cost = {'requests': 1, 'unknown_cost_requests': 1}
        def fail(root, path, *, mode, **kwargs):
            if mode == 'preflight':
                return self.fake_execute(root, path, mode=mode, **kwargs)
            train_run.write_status(path, 'WAITING_RECONCILIATION', controller_api_cost=cost)
            raise RuntimeError('helper outcome unknown')
        with self.execution_mocks(execute=fail), self.assertRaisesRegex(RuntimeError, 'outcome unknown'):
            train_run.execute_run(self.root, 'sample')
        directory = Path(manifest['directory'])
        status = json.loads((directory / 'STATUS.json').read_bytes())
        self.assertEqual(status['status'], 'BLOCKED')
        self.assertEqual(status['query_id'], '000002.txt')
        self.assertEqual(status['run_relative'], 'cases/0001-000002')
        self.assertTrue((directory / status['log']).is_file())
        case_status = json.loads((directory / status['run_relative'] / 'STATUS.json').read_bytes())
        self.assertEqual(case_status['controller_api_cost'], cost)
        self.assertFalse((directory / 'cases/0002-000031/PLAN.json').exists())

    def test_cli_train_dryrun_delegates_without_inference(self):
        with patch.object(train_run, 'train', return_value={'status': 'DRY_RUN'}) as train, patch.object(train_run.runner, 'execute') as execute:
            code = cli.main(['train', '--root', str(self.root), '--query', '000002', '--name', 'dry', '--dry-run'])
        self.assertEqual(code, 0)
        self.assertTrue(train.call_args.kwargs['dry_run'])
        execute.assert_not_called()

    def test_evaluate_unprepared_preserves_variable_case_denominator(self):
        for ids in (('000002',), ('000002', '000031', '000092')):
            with self.subTest(ids=ids):
                manifest = self.make_run(name='eval' + str(len(ids)), ids=ids)
                labels = self.root / 'gold.json'
                labels.write_text(json.dumps({qid + '.txt': [] for qid in ids}), encoding='utf-8')
                value = evaluate_local_campaign.evaluate_run(manifest['directory'], labels)
                self.assertEqual(len(value['cases']), len(ids))
                self.assertTrue(all(row['status'] == 'NOT_STARTED' for row in value['cases']))
                self.assertEqual(value['scored_cases'], 0)
                self.assertIsNone(value['campaign_micro'])

    def test_evaluate_generic_complete_and_wrong_labels(self):
        for ids in (('000002',), ('000002', '000031', '000092')):
            with self.subTest(ids=ids):
                name = 'complete' + str(len(ids))
                manifest = self.make_run(name=name, ids=ids)
                with self.execution_mocks():
                    train_run.execute_run(self.root, name)
                labels = self.root / 'gold.json'
                labels.write_text(json.dumps({qid: ['000028.txt'] for qid in ids}), encoding='utf-8')
                value = evaluate_local_campaign.evaluate_run(manifest['directory'], labels)
                self.assertEqual(value['scored_cases'], len(ids))
                self.assertEqual(value['campaign_micro']['fn'], len(ids))
                labels.write_text(json.dumps({'123456.txt': []}), encoding='utf-8')
                value = evaluate_local_campaign.evaluate_run(manifest['directory'], labels)
                self.assertFalse(value['gold_available'])
                self.assertEqual(value['scored_cases'], 0)
                self.assertIsNone(value['campaign_micro'])

    def test_evaluate_sealed_wrong_query_plan_rejected(self):
        manifest = self.make_run(ids=('000002',))
        directory = Path(manifest['directory'])
        case_dir = directory / manifest['cases'][0]['run_relative']
        storage.write(case_dir / 'PLAN.json', {'query_id': '000031.txt', 'source_sha256': 'wrong'})
        with self.assertRaises(ValueError):
            evaluate_local_campaign.evaluate_run(directory, self.root / 'missing.json')

    def test_compact_survey_named_run_rejects_invalid_name_or_root_before_writing(self):
        selection = train_run.select_queries(self.root, query='000002')
        compact_entry = {
            'configuration': 'profile.json',
            'acceptance_scope': 'full_case_v1',
            'compact_survey': {'version': 'cm4-compact-survey-runtime-v1'},
        }
        inputs = (compact_entry, {'embedding': 'bound', 'reranker': 'bound'}, {}, {})
        with patch.object(train_run, '_runtime_inputs', return_value=inputs):
            # Wrong root (temp dir, not compact-survey worktree) fails before any directory/RUN.json write.
            with self.assertRaises(HarnessError):
                train_run.create_run(self.root, 'compact-survey-demo', selection, config='compact.json')
            self.assertFalse((self.root / train_run.RUNS / 'compact-survey-demo').exists())

            # Invalid prefix fails before writing even in dry_run or non-dry_run.
            with self.assertRaises(HarnessError):
                train_run.create_run(self.root, 'not-prefixed', selection, config='compact.json')
            self.assertFalse((self.root / train_run.RUNS / 'not-prefixed').exists())

            with self.assertRaises(HarnessError):
                train_run.create_run(self.root, 'not-prefixed', selection, config='compact.json', dry_run=True)
            self.assertFalse((self.root / train_run.RUNS / 'not-prefixed').exists())

            # Legacy recovery cannot be combined with compact survey.
            with self.assertRaisesRegex(ValueError, 'Compact survey cannot inherit'):
                train_run.create_run(self.root, 'compact-survey-rec', selection, config='compact.json',
                                     schema_recovery={'source': 'legacy'})
            self.assertFalse((self.root / train_run.RUNS / 'compact-survey-rec').exists())

    def test_compact_survey_auto_name_uses_compact_prefix_and_enforces_isolation(self):
        selection = train_run.select_queries(self.root, query='000002')
        compact_entry = {
            'configuration': 'profile.json',
            'acceptance_scope': 'full_case_v1',
            'compact_survey': {'version': 'cm4-compact-survey-runtime-v1'},
        }
        inputs = (compact_entry, {'embedding': 'bound', 'reranker': 'bound'}, {}, {})
        seen = {}
        def record_isolation(root, directory, *, run_name=None):
            seen['root'] = root
            seen['directory'] = directory
            seen['run_name'] = run_name
            return directory
        with patch.object(train_run, '_runtime_inputs', return_value=inputs), \
             patch('pipeline_v2.experiments.context_manager_v2.compact_survey.runtime.enforce_isolation',
                   side_effect=record_isolation):
            manifest = train_run.create_run(self.root, 'auto', selection, config='compact.json', dry_run=True)
        self.assertTrue(manifest['name'].startswith('compact-survey-'))
        self.assertEqual(seen['run_name'], manifest['name'])
        self.assertFalse((self.root / train_run.RUNS / manifest['name']).exists())

    def test_compact_survey_execute_rejects_unisolated_run_before_writer_lock(self):
        manifest = self.make_run(name='tampered-compact', ids=('000002',))
        directory = Path(manifest['directory'])
        manifest['entry'] = {
            'configuration': 'profile.json',
            'acceptance_scope': 'full_case_v1',
            'compact_survey': {'version': 'cm4-compact-survey-runtime-v1'},
        }
        (directory / 'RUN.json').unlink()
        (directory / 'RUN.json.sha256').unlink()
        storage.write(directory / 'RUN.json', manifest)
        lock_file = directory / 'local-writer.sqlite3'
        if lock_file.exists():
            lock_file.unlink()
        with self.assertRaises(HarnessError):
            train_run.execute_run(self.root, 'tampered-compact')
        self.assertFalse(lock_file.exists())


if __name__ == '__main__':
    unittest.main()
