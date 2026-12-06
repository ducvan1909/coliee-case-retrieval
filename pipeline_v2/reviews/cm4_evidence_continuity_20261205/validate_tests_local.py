"""Run scoped offline regressions and retain complete local test output."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('suite', choices=('cm4', 'configured', 'runtime'))
    suite = parser.parse_args().suite
    args = (["discover", "-s", "pipeline_v2/experiments/context_manager_v2/tests", "-t", ".",
             "-p", "test_*.py", "-q"] if suite == 'cm4' else [
        'pipeline_v2.tests.test_evidence_continuity_configured',
        'pipeline_v2.tests.test_configuration_integration',
        'pipeline_v2.tests.test_configuration_deployment',
        'pipeline_v2.tests.test_configured_operator',
        'pipeline_v2.tests.test_configured_cloud_gate',
        'pipeline_v2.tests.test_configured_preprovider_recovery',
        'pipeline_v2.tests.test_shared_context_configured', '-q'])
    if suite == 'runtime':
        args = [
        'pipeline_v2.experiments.cm4_modal_runtime.tests.test_runtime_profile',
        'pipeline_v2.experiments.cm4_modal_runtime.tests.test_runtime',
        'pipeline_v2.experiments.cm4_modal_runtime.tests.test_worker_restart',
        'pipeline_v2.experiments.cm4_modal_runtime.tests.test_worker_restart_edges',
        'pipeline_v2.experiments.cm4_modal_runtime.tests.test_source_closure', '-q']
    command = [sys.executable, '-B', '-m', 'unittest', *args]
    log_path = OUT / ('TEST_' + suite.upper() + '_FINAL.log')
    if log_path.exists():
        raise RuntimeError('Keep previous test evidence; choose a new output before rerunning')
    started = perf_counter()
    with log_path.open('w', encoding='utf-8') as handle:
        result = subprocess.run(command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT)
    print(json.dumps({'suite': suite, 'exit_code': result.returncode,
                      'elapsed_seconds': perf_counter() - started, 'log': str(log_path)}))
    print('\n'.join(log_path.read_text(encoding='utf-8').splitlines()[-14:]))
    raise SystemExit(result.returncode)


if __name__ == '__main__':
    main()
