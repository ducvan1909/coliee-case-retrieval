"""Regression checks against the actual frozen new-run input; no provider calls."""
import copy
import math
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from pipeline_v2.experiments.cm4_reranker_compare import core

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / 'pipeline_v2/reviews/cm4_reranker_compare_20261206/input.json'
GOLD = {'009880.txt', '030760.txt', '036378.txt', '038147.txt'}


class FrozenReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = core.read(INPUT)

    def test_actual_input_reproduces_audited_baseline(self):
        requests = core.validate_input(self.payload)
        self.assertEqual(len(requests), 22)
        self.assertEqual(sum(len(r['documents']) for r in requests), 1643)
        coverage = set()
        for request in requests:
            order = sorted(range(len(request['baseline_scores'])), key=lambda i: (
                -request['baseline_scores'][i], request['passages'][i]['case_rank'],
                request['passages'][i]['hit_ref']))[:10]
            self.assertEqual([request['passages'][i]['hit_ref'] for i in order], request['baseline_top10'])
            coverage.update(request['passages'][i]['case_id'] for i in order)
        self.assertEqual(coverage & GOLD, {'030760.txt', '038147.txt'})

    def test_comparison_self_control_has_no_rank_changes(self):
        scores = {r['id']: r['baseline_scores'] for r in self.payload['requests']}
        report, packets = core.comparison(self.payload, scores, GOLD)
        self.assertEqual(report['gold_file_coverage']['baseline'], report['gold_file_coverage']['4b'])
        self.assertEqual(len(packets), 220)
        for row in report['queries']:
            self.assertEqual(row['top10']['baseline'], row['top10']['4b'])
        for packet in packets:
            self.assertNotIn('baseline_scores', packet)
            self.assertNotIn('gold', packet)
            self.assertNotIn('arm', packet)

    def test_incomplete_scores_cannot_be_complete_quality_result(self):
        scores = {r['id']: r['baseline_scores'] for r in self.payload['requests'][1:]}
        with self.assertRaises(ValueError):
            core.comparison(self.payload, scores, GOLD)

    def test_bad_scores_rejected(self):
        for values in ([math.nan], [math.inf], [True], [-0.1], [1.1], []):
            with self.subTest(values=values), self.assertRaises(ValueError):
                core.validate_scores(values, 1)

    def test_document_tamper_with_rebound_outer_hash_rejected(self):
        payload = copy.deepcopy(self.payload)
        payload['requests'][0]['documents'][0] += 'tampered'
        payload['binding'] = core.digest({k: v for k, v in payload.items() if k != 'binding'})
        with self.assertRaises(ValueError):
            core.validate_input(payload)

    def test_request_order_tamper_rejected(self):
        payload = copy.deepcopy(self.payload)
        request = payload['requests'][0]
        request['documents'][0], request['documents'][1] = request['documents'][1], request['documents'][0]
        payload['binding'] = core.digest({k: v for k, v in payload.items() if k != 'binding'})
        with self.assertRaises(ValueError):
            core.validate_input(payload)


class DeploymentImportTests(unittest.TestCase):
    def test_deploy_module_metadata_matches_packaged_layout(self):
        from modal.cli.import_refs import parse_import_ref, import_app_from_ref
        module = 'pipeline_v2.experiments.cm4_reranker_compare.modal_app'
        app = import_app_from_ref(parse_import_ref(module, use_module_mode=True))
        self.assertEqual(len(app.registered_functions), 3)
        self.assertEqual({f.info.module_name for f in app.registered_functions.values()}, {module})
        runbook = (INPUT.parent / 'AG_RUN.md').read_text(encoding='utf-8')
        self.assertIn('modal deploy -m ' + module, runbook)
        self.assertNotIn('modal deploy pipeline_v2/experiments/cm4_reranker_compare/modal_app.py', runbook)

    def test_narrow_image_layout_requires_full_module_import(self):
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory) / 'pipeline_v2/experiments/cm4_reranker_compare'
            package.mkdir(parents=True)
            for name in ('core.py', 'modal_app.py'):
                (package / name).write_bytes((ROOT / 'pipeline_v2/experiments/cm4_reranker_compare' / name).read_bytes())
            script = '''import sys,importlib
sys.path.insert(0,sys.argv[1])
try:
 importlib.import_module('modal_app')
except ModuleNotFoundError:
 pass
else:
 raise AssertionError('Bare module unexpectedly available')
m=importlib.import_module('pipeline_v2.experiments.cm4_reranker_compare.modal_app')
assert m.APP_NAME=='coliee-cm4-reranker-compare-4b-20261206'
print('PASS_NARROW_LAYOUT')
'''
            result = subprocess.run([sys.executable, '-I', '-B', '-c', script, directory],
                                    cwd=directory, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('PASS_NARROW_LAYOUT', result.stdout)


if __name__ == '__main__':
    unittest.main()
