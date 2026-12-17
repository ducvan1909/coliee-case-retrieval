"""Independent R2.7c.1 B2 compatibility and fault tests (mock only)."""
import copy
import json
import subprocess
import sys
import time
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from pipeline_v2.experiments.cm4_controlled_rerank.contracts import (
    costs,
    logical_id,
    read,
    text_hash,
    validate,
)
from pipeline_v2.experiments.cm4_controlled_rerank.engine import execute, signature, status

ROOT = Path(__file__).resolve().parents[4]
FIXTURE = ROOT / 'pipeline_v2/reviews/cm4_quality_r2_7c/fixtures'


class B2CompatibilityFaultTests(unittest.TestCase):
    def bundle(self):
        return read(FIXTURE / 'bundle.json')

    def one_scope_three_arms(self):
        source = self.bundle()
        baseline = copy.deepcopy(source['arms'][0])
        proposition = copy.deepcopy(source['arms'][1])
        proposition['variant'] = 'PROPOSITION'
        context = copy.deepcopy(proposition)
        context['variant'] = 'CONTEXT'
        context['query'] = baseline['query']
        context['query_sha256'] = baseline['query_sha256']
        return {
            **source,
            'context_enabled': True,
            'reuse_identical': True,
            'arms': [baseline, proposition, context],
            'budget': {
                **source['budget'],
                'requests': 2,
                'pairs': 24,
                'batches': 4,
                'tokens': 6144,
                'attempts': 3,
                'retries': 0,
                'inflight': 1,
            },
        }

    def test_enabled_context_requires_all_three_arms_before_execution(self):
        bundle = self.one_scope_three_arms()
        bundle['arms'].pop()
        with self.assertRaises(ValueError):
            validate(bundle)

    def test_context_disabled_keeps_existing_two_arm_measurements_valid(self):
        bundle = self.bundle()
        bundle['context_enabled'] = False
        validate(bundle)
        self.assertEqual({arm['variant'] for arm in bundle['arms']}, {'BASELINE', 'PROPOSITION'})

    def test_three_arm_identical_context_is_one_success_then_one_alias(self):
        bundle = self.one_scope_three_arms()
        with tempfile.TemporaryDirectory() as temporary:
            result = execute(bundle, Path(temporary) / 'measurement')
        self.assertEqual(len(result['attempts']), 2)
        self.assertEqual(result['cache_hits'], 1)
        self.assertEqual(result['logical_comparisons'], 3)
        self.assertEqual(result['reserved']['requests'], 2)
        self.assertEqual(result['reserved']['pairs'], 24)
        self.assertEqual(result['reserved']['batches'], 4)
        self.assertEqual(result['reserved']['tokens'], 6144)
        self.assertEqual(result['reserved']['attempts'], 2)
        self.assertEqual(result['reserved']['retries'], 0)
        self.assertEqual(result['inflight'], 0)

    def test_forecast_matches_51_scopes_153_logical_124_physical_29_aliases(self):
        bundle = self.bundle()
        base = copy.deepcopy(bundle['arms'][0])
        proposition = copy.deepcopy(bundle['arms'][1])
        proposition['variant'] = 'PROPOSITION'
        arms = []
        for index in range(51):
            scope = f'forecast_{index:02d}'
            b = copy.deepcopy(base)
            p = copy.deepcopy(proposition)
            for arm in (b, p):
                arm['run_id'] = 'MOCK_B2'
                arm['query_case_id'] = scope + '.txt'
                arm['search_query_id'] = scope
                arm['need_id'] = 'need_' + scope
                arm['cohort'] = 'MOCK_COMPLETE'
                arm['cohort_censored'] = False
            p['query'] = b['query'] + ' proposition'
            p['query_sha256'] = text_hash(p['query'])
            c = copy.deepcopy(p)
            c['variant'] = 'CONTEXT'
            if index < 29:
                c['query'] = p['query']
                c['query_sha256'] = p['query_sha256']
            else:
                c['query'] = p['query'] + ' context'
                c['query_sha256'] = text_hash(c['query'])
            arms.extend((b, p, c))
        bundle.update(context_enabled=True, reuse_identical=True, arms=arms)
        validate(bundle)
        self.assertEqual(len(arms), 153)
        physical = {signature(arm, bundle) for arm in arms}
        self.assertEqual(len(physical), 124)
        self.assertEqual(len(arms) - len(physical), 29)
        self.assertEqual(Counter(arm['variant'] for arm in arms), {
            'BASELINE': 51, 'PROPOSITION': 51, 'CONTEXT': 51,
        })
        physical_arms = {}
        for arm in arms:
            physical_arms.setdefault(signature(arm, bundle), arm)
        self.assertEqual(sum(costs(a)['requests'] for a in physical_arms.values()), 124)
        self.assertEqual(sum(costs(a)['pairs'] for a in physical_arms.values()), 124 * len(base['documents']))
        self.assertEqual(sum(costs(a)['batches'] for a in physical_arms.values()),
                         124 * costs(base)['batches'])
        self.assertEqual(sum(costs(a)['tokens'] for a in physical_arms.values()),
                         124 * costs(base)['tokens'])

    def test_unknown_before_alias_never_creates_alias_or_resends(self):
        bundle = self.one_scope_three_arms()
        bundle['mock_plan'] = {'BASELINE': {'fault': 'timeout_after_send'}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'measurement'
            with self.assertRaises(TimeoutError):
                execute(bundle, root)
            self.assertEqual(status(bundle, root)['inflight'], 1)
            with self.assertRaises(ValueError):
                execute(bundle, root)
            after = status(bundle, root)
            self.assertEqual(len(after['attempts']), 1)
            self.assertEqual(after['cache_hits'], 0)
            self.assertEqual(after['submitted'], 1)

    def test_crash_after_receipt_before_alias_collects_once_then_resumes_alias(self):
        bundle = self.one_scope_three_arms()
        bundle['mock_plan'] = {'PROPOSITION': {'fault': 'crash_after_receipt'}}
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'measurement'
            bundle_path = Path(temporary) / 'bundle.json'
            bundle_path.write_text(json.dumps(bundle), encoding='utf-8')
            command = [
                sys.executable, '-B', '-m',
                'pipeline_v2.experiments.cm4_controlled_rerank',
                'execute', '--bundle', str(bundle_path), '--run-dir', str(root),
            ]
            child = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            self.assertEqual(child.returncode, 93, child.stdout + child.stderr)
            pending = status(bundle, root)
            self.assertEqual(pending['inflight'], 1)
            self.assertEqual(len(pending['attempts']), 2)
            collected = __import__(
                'pipeline_v2.experiments.cm4_controlled_rerank.engine',
                fromlist=['collect'],
            ).collect(bundle, root)
            self.assertEqual(collected['inflight'], 0)
            resumed = execute(bundle, root)
            self.assertEqual(resumed['cache_hits'], 1)
            self.assertEqual(len(resumed['attempts']), 2)
            self.assertEqual(resumed['reserved']['requests'], 2)
            self.assertEqual(resumed['reserved']['attempts'], 2)

    def test_corrupt_success_receipt_blocks_alias_and_resume(self):
        bundle = self.one_scope_three_arms()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'measurement'
            bundle_path = Path(temporary) / 'bundle.json'
            bundle_path.write_text(json.dumps(bundle), encoding='utf-8')
            patch_script = f"""import os
from pathlib import Path
from pipeline_v2.experiments.cm4_controlled_rerank import engine
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read
original = engine.accept
def wrapped(db, root, row, arm, bundle, result):
    original(db, root, row, arm, bundle, result)
    if arm['variant'] == 'PROPOSITION':
        os._exit(94)
engine.accept = wrapped
engine.execute(read({str(bundle_path)!r}), Path({str(root)!r}))
"""
            child = subprocess.run(
                [sys.executable, '-B', '-c', patch_script],
                cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(child.returncode, 94, child.stdout + child.stderr)
            before = status(bundle, root)
            self.assertEqual(before['cache_hits'], 0)
            prop = next(
                arm for arm in bundle['arms'] if arm['variant'] == 'PROPOSITION'
            )
            from pipeline_v2.experiments.cm4_controlled_rerank.contracts import logical_id
            prop_logical = logical_id(prop, bundle['scorer'])
            prop_row = next(row for row in before['attempts'] if row['logical'] == prop_logical)
            receipt = root / 'attempts' / prop_row['id'] / 'raw_receipt.json'
            receipt.write_text('{}', encoding='utf-8')
            with self.assertRaises(ValueError):
                execute(bundle, root)
            with self.assertRaises(ValueError):
                status(bundle, root)

    def test_version_drift_rejected_after_success(self):
        from unittest.mock import patch
        from pipeline_v2.experiments.cm4_controlled_rerank import engine
        bundle = self.one_scope_three_arms()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'measurement'
            execute(bundle, root)
            with patch.object(engine, 'VERSION', engine.VERSION + '-changed'):
                with self.assertRaisesRegex(ValueError, 'drift'):
                    status(bundle, root)

    def test_two_process_lock_with_reuse_enabled_counts_alias_once(self):
        bundle = self.one_scope_three_arms()
        bundle['mock_plan'] = {
            'BASELINE': {'delay_seconds': 0.2},
            'PROPOSITION': {'delay_seconds': 0.2},
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / 'measurement'
            bundle_path = Path(temporary) / 'bundle.json'
            bundle_path.write_text(json.dumps(bundle), encoding='utf-8')
            command = [
                sys.executable, '-B', '-m',
                'pipeline_v2.experiments.cm4_controlled_rerank',
                'execute', '--bundle', str(bundle_path), '--run-dir', str(root),
            ]
            first = subprocess.Popen(
                command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True,
            )
            deadline = time.monotonic() + 5
            while not list((root / 'attempts').glob('*/intent.json')) and time.monotonic() < deadline:
                time.sleep(0.01)
            second = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
            stdout, stderr = first.communicate(timeout=15)
            self.assertEqual(first.returncode, 0, stdout + stderr)
            self.assertEqual(second.returncode, 2, second.stdout + second.stderr)
            final = status(bundle, root)
            self.assertEqual(len(final['attempts']), 2)
            self.assertEqual(final['cache_hits'], 1)
            self.assertEqual(final['reserved']['requests'], 2)
            self.assertEqual(final['reserved']['attempts'], 2)
            self.assertEqual(final['reserved']['retries'], 0)

    def test_b2_budget_schema_keeps_no_retries_one_inflight_and_null_cost(self):
        budget = self.one_scope_three_arms()['budget']
        self.assertEqual(budget['retries'], 0)
        self.assertEqual(budget['inflight'], 1)
        self.assertIsNone(budget['cost_usd'])
        self.assertEqual(
            set(budget['unsupported_ack']),
            {'cost_usd', 'gpu_seconds', 'startup_seconds', 'queue_seconds', 'idle_seconds', 'deadline_seconds'},
        )


if __name__ == '__main__':
    unittest.main()
