"""Run final local regressions and retain exact command/output receipts."""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.live import binding

SHARED = [f'pipeline_v2.tests.{name}' for name in (
    'test_m4_harness', 'test_m4_modal_qwen', 'test_m6_adaptive', 'test_m6_hybrid',
    'test_m6_live', 'test_m6_reply_diagnostics', 'test_m6_query_navigation',
    'test_m6_paragraph_anchor', 'test_runtime_timing')]
SHARED += [f'pipeline_v2.experiments.uncapped_probe.tests.{name}' for name in (
    'test_cm4_evaluator', 'test_survey_evaluator')]

if __name__ == '__main__':
    frozen = binding()
    checks = []
    suites = [('cm4', ['discover', '-s', 'pipeline_v2/experiments/context_manager_v2/tests', '-p', 'test_*.py']),
              ('shared_evaluator', SHARED)]
    for name, args in suites:
        command = [sys.executable, '-m', 'unittest', *args]
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
        output = result.stdout + result.stderr
        (OUT / f'{name}_final.txt').write_text(output, encoding='utf-8')
        match = re.search(r'Ran (\d+) tests in ([\d.]+)s', output)
        checks.append({'suite': name, 'command': command, 'exit_code': result.returncode,
                       'tests': int(match[1]) if match else None,
                       'seconds': float(match[2]) if match else None})
        print(json.dumps(checks[-1]), flush=True)
    assert frozen == binding(), 'Production changed during verification'
    report = {'base_commit': '9f75d5a78fcb9d2d55a877f5f492379fd33bb63d',
              'code_binding': frozen, 'checks': checks,
              'total_tests': sum(row['tests'] or 0 for row in checks),
              'all_passed': all(row['exit_code'] == 0 for row in checks),
              'provider_requests': 0,
              'limitations': 'Local scripted checks, not semantic model or end-to-end speed measurement.'}
    (OUT / 'validation_final.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    sys.exit(0 if report['all_passed'] else 1)
