"""Keep local validation failures visible, including blocked native dependencies."""
from hashlib import sha256
import ast
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def command(name, args):
    result = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True,
                            text=True, encoding='utf-8', errors='replace')
    output = result.stdout + result.stderr
    (OUT / (name + '.txt')).write_text(output, encoding='utf-8')
    blocked = 'An Application Control policy has blocked this file' in output
    receipt = {'name': name, 'command': [sys.executable, *args],
               'exit_code': result.returncode,
               'status': 'environment_blocked' if blocked else ('passed' if result.returncode == 0 else 'failed'),
               'log': name + '.txt'}
    print(json.dumps(receipt), flush=True)
    return receipt


if __name__ == '__main__':
    production = ROOT / 'pipeline_v2/experiments/context_manager_v2'
    names = ('engine.py', 'model_view.py', 'catalog_descriptor.py', 'survey_policy.py',
             'prompt_profiles.py', 'survey_budget.py')
    before = {name: sha256((production / name).read_bytes()).hexdigest() for name in names}
    for name in names:
        ast.parse((production / name).read_text(encoding='utf-8'), filename=name)
    checks = [command('stdlib_acceptance', [
        'pipeline_v2/experiments/context_manager_v2/tests/test_survey_budget_stdlib.py'])]
    checks.append(command('projection_unit', ['-m', 'unittest',
        'pipeline_v2.experiments.context_manager_v2.tests.test_survey_budget_projection.SurveyBudgetPureTests']))
    checks.append(command('integrated_tests', ['-m', 'unittest',
        'pipeline_v2.experiments.context_manager_v2.tests.test_survey_budget_projection.SurveyBudgetIntegrationTests',
        'pipeline_v2.experiments.context_manager_v2.tests.test_context_request_runtime',
        'pipeline_v2.experiments.context_manager_v2.tests.test_host_stall_fixes',
        'pipeline_v2.experiments.context_manager_v2.tests.test_model_controlled_survey',
        'pipeline_v2.experiments.context_manager_v2.tests.test_prompt_profiles',
        'pipeline_v2.experiments.context_manager_v2.tests.test_catalog_descriptor']))
    checks.append(command('prefix_measurements', [str(OUT / 'measure_prefixes.py')]))
    after = {name: sha256((production / name).read_bytes()).hexdigest() for name in names}
    report = {'production_sha256': after, 'production_unchanged_during_checks': before == after,
              'syntax_files': list(names), 'syntax_status': 'passed', 'checks': checks,
              'provider_requests': 0, 'limitations': 'Standalone pure-Python tests do not replace integrated '
                  'host/schema/tokenizer/admission/resume tests or semantic model validation.'}
    (OUT / 'validation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    raise SystemExit(0 if before == after and all(row['status'] == 'passed' for row in checks) else 1)
