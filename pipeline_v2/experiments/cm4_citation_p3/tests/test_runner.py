"""Durable P3 lifecycle tests use injected local functions only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_citation_p3 import core, runner


class LocalRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        cases = self.root / 'data/task1_train_files_2026/cases'
        cases.mkdir(parents=True)
        (cases / 'q1.txt').write_bytes(b'query one')
        (cases / 'q2.txt').write_bytes(b'query two')
        (self.root / 'pipeline_v2/native.py').parent.mkdir(parents=True)
        (self.root / 'pipeline_v2/native.py').write_text('# baseline source\n', encoding='utf-8')
        settings = {'model_pin': {'model': core.MODEL, 'revision': core.MODEL_REVISION,
                                  'vllm_version': core.VLLM_VERSION},
                    'retrieval_pin': {'profile': 'fixed-test'},
                    'budget_policy': {'requests_per_query': 4, 'tokens_per_query': 10000}}
        core.draft_manifest(self.root, self.root / 'run', ['q1', 'q2'], 2, 4, settings)
        self.run_dir = self.root / 'run'

    @staticmethod
    def result(job, *, status='complete', prediction=None, cost=None, coverage=None):
        return {'query_id': job['query_id'], 'arm': job['arm'], 'status': status,
                'prediction': [] if status == 'complete' and prediction is None else prediction,
                'cost': cost or {'input_tokens': 11, 'output_tokens': 3, 'latency_ms': 21.5},
                'coverage': coverage or {'expected': 1, 'finished': 1}}

    def test_real_run_gate_blocks_before_executor_or_admission(self):
        calls = []
        with self.assertRaisesRegex(HarnessError, 'P3 BLOCKED'):
            runner.run(self.run_dir, executor=lambda *args: calls.append(args), local_testing=False)
        self.assertFalse(calls)
        rows = runner.records(self.run_dir)
        self.assertTrue(all(r['status'] == 'planned' for r in rows))
        self.assertFalse(any((self.run_dir / 'jobs' / j['job_id'] / 'admission.json').exists()
                             for j in core.load_manifest(self.run_dir)['jobs']))

    def test_local_test_budget_and_resume_skip_completed_jobs(self):
        calls = []
        def execute(job, manifest):
            calls.append((job['query_id'], job['arm']))
            self.assertFalse({'gold_labels', 'expected_prediction'} & set(manifest))
            return self.result(job)
        first = runner.run(self.run_dir, executor=execute, local_testing=True, limit=1)
        self.assertEqual(len(calls), 1)
        self.assertEqual(first['accounting']['status_counts']['complete'], 1)
        self.assertEqual(first['accounting']['status_counts']['planned'], 3)
        second = runner.run(self.run_dir, executor=execute, local_testing=True, limit=1)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(set(calls)), 2)
        self.assertEqual(second['accounting']['status_counts']['complete'], 2)
        self.assertEqual(second['accounting']['known_cost'],
                         {'input_tokens': 22, 'output_tokens': 6, 'latency_ms': 43.0})
        self.assertTrue(all(r['execution_kind'] == 'local_test' for r in second['records']
                            if r['status'] == 'complete'))
        self.assertFalse(second['real_execution_ready'])

    def test_unknown_after_admission_is_sealed_counted_and_never_resent(self):
        calls = []
        def crash(job, manifest):
            calls.append(job['job_id'])
            raise TimeoutError('simulated unknown provider state; no model is called')
        with self.assertRaisesRegex(HarnessError, 'unknown work will not be resent'):
            runner.run(self.run_dir, executor=crash, local_testing=True, limit=1)
        rows = runner.records(self.run_dir)
        unknown = next(row for row in rows if row['status'] == 'unknown')
        self.assertIsNone(unknown['prediction'])
        self.assertEqual(unknown['cost'], {'input_tokens': None, 'output_tokens': None, 'latency_ms': None})
        costs = runner.accounting(rows)
        self.assertEqual(costs['unknown_cost_jobs'], {'input_tokens': 1, 'output_tokens': 1, 'latency_ms': 1})
        self.assertEqual(costs['not_submitted_jobs'], 3)
        with self.assertRaisesRegex(HarnessError, 'automatic resend forbidden'):
            runner.run(self.run_dir, executor=crash, local_testing=True)
        self.assertEqual(len(calls), 1)

    def test_partial_and_failure_records_keep_known_costs_and_stop_resume(self):
        for status in ('partial', 'failure'):
            with self.subTest(status=status), TemporaryDirectory() as temp:
                # Reuse sealed draft content by producing an independent small draft.
                source = Path(temp) / 'data/task1_train_files_2026/cases'
                source.mkdir(parents=True)
                (source / 'q1.txt').write_bytes(b'query one')
                (source / 'q2.txt').write_bytes(b'query two')
                (Path(temp) / 'pipeline_v2/native.py').parent.mkdir(parents=True)
                (Path(temp) / 'pipeline_v2/native.py').write_text('# baseline\n', encoding='utf-8')
                cfg = {'model_pin': {'model': core.MODEL, 'revision': core.MODEL_REVISION,
                                     'vllm_version': core.VLLM_VERSION},
                       'retrieval_pin': {}, 'budget_policy': {}}
                core.draft_manifest(temp, Path(temp) / 'r', ['q1'], 1, 1, cfg)
                known = {'input_tokens': 8, 'output_tokens': 2, 'latency_ms': 0.4}
                run = runner.run(Path(temp) / 'r', executor=lambda job, m: self.result(
                    job, status=status,
                    prediction=[next(c for c in m['candidate_universe'] if c != job['query_id'])]
                    if status == 'partial' else None, cost=known,
                    coverage={'finished': 1, 'expected': 2}), local_testing=True)
                row = run['records'][0]
                self.assertEqual(row['status'], status)
                self.assertEqual(row['cost'], known)
                self.assertEqual(row['prediction'], [next(c for c in ('q1.txt','q2.txt') if c != row['query_id'])]
                                 if status == 'partial' else None)
                self.assertEqual(run['accounting']['known_cost'], known)
                with self.assertRaisesRegex(HarnessError, 'automatic resend forbidden'):
                    runner.run(Path(temp) / 'r', executor=lambda *_: self.fail('must not resend'), local_testing=True)

    def test_invalid_predictions_and_costs_are_rejected_after_admission_without_retry(self):
        cases = [
            {'status': 'complete', 'prediction': None, 'cost': {'input_tokens': 1, 'output_tokens': 1, 'latency_ms': 0}},
            {'status': 'complete', 'prediction': ['q2.txt', 'q2.txt'], 'cost': {'input_tokens': 1, 'output_tokens': 1, 'latency_ms': 0}},
            {'status': 'partial', 'prediction': [], 'cost': {'input_tokens': -1, 'output_tokens': 1, 'latency_ms': 0}},
        ]
        for bad in cases:
            with self.subTest(bad=bad), TemporaryDirectory() as temp:
                source = Path(temp) / 'data/task1_train_files_2026/cases'
                source.mkdir(parents=True)
                (source / 'q1.txt').write_bytes(b'query')
                (Path(temp) / 'pipeline_v2/native.py').parent.mkdir(parents=True)
                (Path(temp) / 'pipeline_v2/native.py').write_text('# baseline\n', encoding='utf-8')
                cfg = {'model_pin': {'model': core.MODEL, 'revision': core.MODEL_REVISION,
                                     'vllm_version': core.VLLM_VERSION}, 'retrieval_pin': {}, 'budget_policy': {}}
                run_dir = Path(temp) / 'r'
                core.draft_manifest(temp, run_dir, ['q1'], 1, 1, cfg)
                def invalid(job, manifest):
                    return {'query_id': job['query_id'], 'arm': job['arm'], **bad,
                            'coverage': {}, 'execution_kind': 'local_test'}
                with self.assertRaisesRegex(HarnessError, 'unknown work will not be resent'):
                    runner.run(run_dir, executor=invalid, local_testing=True)
                self.assertEqual(runner.records(run_dir)[0]['status'], 'unknown')

    def test_cumulative_job_budget_stops_before_the_next_admission(self):
        run_dir = self.root / 'budget-run'
        settings = {'model_pin': {'model': core.MODEL, 'revision': core.MODEL_REVISION,
                                  'vllm_version': core.VLLM_VERSION},
                    'retrieval_pin': {'profile': 'fixed-test'},
                    'budget_policy': {'max_jobs': 1, 'max_input_tokens': 100}}
        core.draft_manifest(self.root, run_dir, ['q1', 'q2'], 2, 99, settings)
        calls = []
        with self.assertRaisesRegex(HarnessError, 'budget reached: max_jobs'):
            runner.run(run_dir, executor=lambda job, manifest: calls.append(job['job_id']) or self.result(job),
                       local_testing=True)
        rows = runner.records(run_dir)
        self.assertEqual(len(calls), 1)
        self.assertEqual(sum(r['status'] == 'complete' for r in rows), 1)
        self.assertEqual(sum(r['status'] == 'planned' for r in rows), 3)
        admitted = [j for j in core.load_manifest(run_dir)['jobs']
                    if (run_dir / 'jobs' / j['job_id'] / 'admission.json').exists()]
        self.assertEqual(len(admitted), 1)


if __name__ == '__main__': unittest.main()
