"""Fresh local preparation after the default transport loader correction; no inference."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent


def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def hashes(directory):
    return {str(p.relative_to(directory)): sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob('*') if p.is_file()}


def main():
    from pipeline_v2.agent_harness.contracts import HarnessError
    from pipeline_v2.experiments.cm4_citation_probe import core
    from pipeline_v2.experiments.cm4_review_replay.live import load_prepared as load_native
    old_dir = ROOT / 'cache/cm4-citation-p0-preflight-20261126'
    old_hashes = hashes(old_dir)
    old_plan = core.read(old_dir / 'plan.json')
    assert not list(old_dir.glob('requests/*/admission.json'))
    assert not list(old_dir.glob('requests/*/result.json'))
    try:
        core.load_prepared(old_dir)
    except HarnessError as exc:
        assert 'code changed' in str(exc)
    else:
        raise AssertionError('Old namespace must reject the changed runner binding')

    fresh = ROOT / 'cache/cm4-citation-p0-loaderfix-20261126'
    plan = core.prepare(ROOT, fresh, controller_function_id=old_plan['controller_function_id'])
    core.load_prepared(fresh)
    summary = core.summarize(fresh)
    assert summary['finished_attempts'] == 0 and summary['unresolved_admissions'] == []
    assert not list(fresh.glob('requests/*/admission.json'))
    assert not list(fresh.glob('requests/*/result.json'))
    assert plan['jobs'] == old_plan['jobs'], 'Loader-only fix must not change frozen requests or their order'
    assert plan['input_files'] == old_plan['input_files']
    for job in plan['jobs']:
        for name in ('payload.json', 'schema.json', 'spec.json'):
            relative = Path('requests') / job['job_id'] / name
            assert (fresh / relative).read_bytes() == (old_dir / relative).read_bytes()
    assert hashes(old_dir) == old_hashes, 'Historical namespace was modified'
    native_plan, _ = load_native(ROOT / 'cache/cm4-citation-review-021095-preflight-20261126')
    assert native_plan['decision_contract'] == 'citation_v1'
    save('old_namespace_hashes.json', old_hashes)
    save('preflight_validation.json', {
        'status': 'PASS', 'new_provider_calls': 0,
        'old_namespace': str(old_dir.relative_to(ROOT)), 'old_namespace_unchanged': True,
        'old_admissions': 0, 'old_results': 0, 'old_namespace_rejects_new_code': True,
        'new_namespace': str(fresh.relative_to(ROOT)), 'new_admissions': 0, 'new_results': 0,
        'completed_decisions': plan['completed_decisions'], 'initial_submissions': len(plan['jobs']),
        'all_74_requests_payload_schema_spec_bytes_equal_old': True,
        'historical_input_files_equal_old': True,
        'controller_function_id': plan['controller_function_id'],
        'new_plan_sha256': sha256((fresh / 'plan.json').read_bytes()).hexdigest(),
        'code_binding': plan['code_binding'], 'native_prepared_binding': 'PASS_unchanged',
        'actual_model': 'not_run', 'deployment_metadata': 'AG reported matched before this loader-only fix; no new network lookup by Codex'})
    print(json.dumps({'status': 'PASS', 'run_dir': str(fresh.relative_to(ROOT)),
                      'planned_initial_submissions': len(plan['jobs']), 'new_provider_calls': 0}))


if __name__ == '__main__':
    main()
