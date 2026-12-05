"""Prepare 37 new prompt-only requests, preserving the completed comparator bytes."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    from pipeline_v2.experiments.cm4_citation_probe import core
    from pipeline_v2.experiments.context_manager_v2.engine import code_binding
    from pipeline_v2.experiments.cm4_review_replay.live import load_prepared as load_native
    old = ROOT / 'cache/cm4-citation-p0-loaderfix-20261126'
    previous_hashes = read(OUT / 'v1_namespace_hashes.json')
    assert previous_hashes == {str(p.relative_to(old)): sha256(p.read_bytes()).hexdigest()
                               for p in old.rglob('*') if p.is_file()}
    runtime_before = read(ROOT / 'pipeline_v2/reviews/cm4_citation_contract_20261126/final_code_binding.json')
    assert code_binding() == runtime_before, 'Native runtime changed; this must remain a P0-only experiment'
    native_plan, _ = load_native(ROOT / 'cache/cm4-citation-review-021095-preflight-20261126')
    assert native_plan['decision_contract'] == 'citation_v1'
    fresh = ROOT / 'cache/cm4-citation-p0-v2-20261126'
    plan = core.prepare(ROOT, fresh, citation_prompt='citation_v2', reference_run=old)
    core.load_prepared(fresh)
    summary = core.summarize(fresh)
    assert summary['finished_attempts'] == 0 and not summary['unresolved_admissions']
    assert not list(fresh.glob('requests/*/admission.json'))
    assert {j['arm'] for j in plan['jobs']} == {'citation_v2'} and len(plan['jobs']) == 37
    prior = {j['job_id']: j for j in read(old / 'plan.json')['jobs']}
    for job in plan['jobs']:
        before = prior[job['reference_job_id']]
        assert before['case_id'] == job['case_id'] and before['arm'] == 'citation_v1'
        assert job['schema_sha256'] == before['schema_sha256'] and job['output_cap'] == before['output_cap']
        left = core.read(old / 'requests' / before['job_id'] / 'payload.json')
        right = core.read(fresh / 'requests' / job['job_id'] / 'payload.json')
        right['m6']['identity_check'].pop('citation_prompt_version')
        right['available_tools'][0]['description'] = left['available_tools'][0]['description']
        if 'last_action_feedback' in left:
            right['last_action_feedback']['guidance'] = left['last_action_feedback']['guidance']
        assert left == right, 'A non-prompt payload field changed'
    assert previous_hashes == {str(p.relative_to(old)): sha256(p.read_bytes()).hexdigest()
                               for p in old.rglob('*') if p.is_file()}
    assert code_binding() == runtime_before
    counts = read(fresh / 'preflight.json')
    save('preflight_validation.json', {
        'status': 'LOCAL_PASS_ACTUAL_MODEL_PENDING', 'run_dir': str(fresh.relative_to(ROOT)),
        'new_provider_calls': 0, 'admissions': 0, 'results': 0, 'initial_submissions': 37,
        'prompt_version': 'citation_v2', 'decision_contract': 'citation_v1',
        'reference_completed_calls': 74, 'reference_files_pinned': len(plan['reference_files']),
        'reference_namespace_unchanged': True, 'native_code_binding_unchanged': True,
        'native_prepared_binding': 'PASS_but_execution_held',
        'schema_and_all_nonprompt_payload_fields_equal_reference': 37,
        'input_min': counts['input_min'], 'input_max': counts['input_max'],
        'planned_input_tokens': sum(j['input_tokens'] for j in plan['jobs']),
        'sample_output_max': max(r['sample_output_tokens'] for r in counts['sample_output_counts']),
        'controller_function_id': plan['controller_function_id'],
        'new_plan_sha256': sha256((fresh / 'plan.json').read_bytes()).hexdigest(),
        'code_binding': core.source_binding(), 'semantic_acceptance': 'not_run',
        'limits': 'Pinned-tokenizer fit and offline invariants only; new generations and semantic review are AG work.'})
    print(json.dumps({'status': 'PASS', 'run_dir': str(fresh.relative_to(ROOT)),
                      'new_calls_planned': 37, 'input_min': counts['input_min'], 'input_max': counts['input_max'],
                      'new_provider_calls': 0}))


if __name__ == '__main__':
    main()
