"""Run only local P3 tests and inspect sealed drafts; preserve pending P2 execution."""
from hashlib import sha256
import io
import json
from pathlib import Path
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_citation_p3 import core, runner
from pipeline_v2.experiments.cm4_citation_p2 import live as p2_live
from .prepare_draft import ROOT, OUT, RUN, read, save


def main():
    binding = core.code_binding()
    stream = io.StringIO()
    modules = ['test_core', 'test_runner', 'test_evaluator', 'test_cli', 'test_baseline']
    suite = unittest.defaultTestLoader.loadTestsFromNames([
        'pipeline_v2.experiments.cm4_citation_p3.tests.' + name for name in modules])
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    (OUT / 'local_tests.log').write_text(stream.getvalue(), encoding='utf-8')
    assert result.wasSuccessful() and result.testsRun == 31
    assert core.code_binding() == binding
    manifest = core.load_manifest(RUN)
    rows_before = runner.records(RUN, manifest)
    try:
        runner.run(RUN)
    except HarnessError as exc:
        blocked = str(exc)
        assert 'P3 BLOCKED' in blocked
    else:
        raise AssertionError('Real P3 run must remain blocked')
    assert runner.records(RUN, manifest) == rows_before
    assert not (RUN / 'jobs').exists(), 'Blocked run must not admit jobs'
    p2 = ROOT / 'cache/cm4-citation-p2-phase-context-20261127'
    p2_plan, _ = p2_live.load_prepared(p2)
    assert p2_plan['code_binding'] == p2_live.binding()
    expected_plan_hash = read(ROOT / 'pipeline_v2/reviews/cm4_citation_p2_followup_20261127/preflight_validation.json')['plan_sha256']
    assert sha256((p2 / 'plan.json').read_bytes()).hexdigest() == expected_plan_hash
    value = {'status': 'PASS_PREPARATION_ONLY', 'tests': result.testsRun,
             'failures': len(result.failures), 'errors': len(result.errors), 'skipped': len(result.skipped),
             'code_binding_stable': True, 'code_binding': binding,
             'run_dir': str(RUN.relative_to(ROOT)), 'queries': len(manifest['query_ids']),
             'jobs': len(rows_before), 'jobs_admitted': 0,
             'all_jobs_planned': all(r['status'] == 'planned' for r in rows_before),
             'solver_snapshot_files': len(manifest['solver_snapshot']),
             'baseline_origin': manifest['baseline_snapshot_ref']['origin_manifest'],
             'real_run_fail_closed': blocked, 'new_provider_calls': 0,
             'p2_code_binding_and_immutable_plan_unchanged': True,
             'p2_run_ledger': 'Not written by this preparation; AG may independently append run results.',
             'runtime_adapter_ready': False, 'gold_answers_opened': False,
             'semantic_acceptance': 'not_assessed', 'cohort_budget_baseline_approved': False}
    save('local_validation.json', value)
    print(json.dumps({k: value[k] for k in ('status', 'tests', 'queries', 'jobs', 'jobs_admitted', 'new_provider_calls')}))


if __name__ == '__main__': main()
