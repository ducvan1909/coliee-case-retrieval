"""Capture scoped local regression output and exact source binding."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.engine import code_binding

modules = [
    'pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet',
    'pipeline_v2.experiments.context_manager_v2.tests.test_passage_review',
    'pipeline_v2.experiments.context_manager_v2.tests.test_payload_planning',
    'pipeline_v2.experiments.context_manager_v2.tests.test_runtime_snapshot',
    'pipeline_v2.experiments.context_manager_v2.tests.test_model_view',
    'pipeline_v2.experiments.context_manager_v2.tests.test_prompt_profiles',
    'pipeline_v2.experiments.context_manager_v2.tests.test_progress_guard_performance',
    'pipeline_v2.experiments.cm4_review_replay.tests.test_review_replay',
]
before = code_binding()
with (OUT / 'validation.log').open('w', encoding='utf-8') as stream:
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
after = code_binding()
summary = {'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
    'skipped': len(result.skipped), 'passed': result.wasSuccessful() and before == after,
    'code_binding_stable': before == after, 'code_binding': after,
    'test_modules': modules, 'provider_calls': 0,
    'limits': 'Scoped local correctness with scripted integration. Exact-token host benchmark is separate; no model semantic or F1 validation.'}
(OUT / 'validation.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
print(json.dumps({k: v for k, v in summary.items() if k not in ('code_binding', 'test_modules')}))
sys.exit(not summary['passed'])
