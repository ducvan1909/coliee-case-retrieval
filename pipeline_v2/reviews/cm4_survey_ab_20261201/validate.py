"""Scoped offline acceptance for the final A/B code, retaining prior evidence."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
import json
import socket
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
HERE = Path(__file__).resolve().parent
from pipeline_v2.reviews.cm4_survey_priority_20261201 import validate as prior

MODULES = prior.MODULES + [
    'pipeline_v2.experiments.cm4_modal_runtime.tests.test_fresh_case',
    'pipeline_v2.experiments.cm4_modal_runtime.tests.test_survey_ab',
    'pipeline_v2.reviews.cm4_survey_ab_20261201.test_run']
FILES = prior.FILES + [
    'pipeline_v2/experiments/cm4_modal_runtime/fresh_case.py',
    'pipeline_v2/experiments/cm4_modal_runtime/survey_ab.py',
    'pipeline_v2/experiments/cm4_modal_runtime/survey_audit.py',
    'pipeline_v2/deployments/modal_cm4_runtime/fresh_case_service.py',
    'pipeline_v2/experiments/cm4_modal_runtime/tests/test_survey_ab.py',
    'pipeline_v2/reviews/cm4_survey_ab_20261201/run.py',
    'pipeline_v2/reviews/cm4_survey_ab_20261201/test_run.py']


def main():
    blocked = []
    def prohibit(*args, **kwargs):
        blocked.append('network_connect_attempt')
        raise AssertionError('Offline validation prohibits network connections')
    start = perf_counter()
    with (HERE/'validation.log').open('w', encoding='utf-8') as log, ExitStack() as stack:
        stack.enter_context(patch.object(socket.socket, 'connect', prohibit))
        stack.enter_context(patch.object(socket.socket, 'connect_ex', prohibit))
        result = unittest.TextTestRunner(stream=log, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromNames(MODULES))
    value = {'status': 'PASS' if result.wasSuccessful() else 'FAIL', 'tests_run': result.testsRun,
        'failures': len(result.failures), 'errors': len(result.errors),
        'skipped': [{'test': str(t), 'reason': r} for t, r in result.skipped],
        'elapsed_seconds': perf_counter()-start, 'network_connections_prohibited': True,
        'blocked_connect_attempts': len(blocked), 'new_inference_or_deploy_calls': 0,
        'independent_final_reviewer_available': False, 'semantic_quality_evaluated': False,
        'source_hashes': {name: sha256((ROOT/name).read_bytes()).hexdigest() for name in FILES}}
    (HERE/'validation.json').write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in value.items() if k not in ('source_hashes', 'skipped')}))
    return 0 if result.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
