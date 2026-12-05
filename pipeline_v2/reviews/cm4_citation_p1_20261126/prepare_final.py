"""Freeze P1 and verify full-cohort source/prompt/reference invariants without submission."""
from copy import deepcopy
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
    (OUT/name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def hashes(directory):
    return {str(p.relative_to(directory)):sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob('*') if p.is_file()}


def main():
    from jsonschema import Draft202012Validator
    from pipeline_v2.experiments.cm4_citation_p1 import core
    from pipeline_v2.experiments.context_manager_v2.engine import code_binding
    from pipeline_v2.experiments.cm4_review_replay.live import load_prepared as load_native
    reference = ROOT/'cache/cm4-citation-p0-v2-20261126'
    v1 = ROOT/'cache/cm4-citation-p0-loaderfix-20261126'
    old_hashes = {str(d.relative_to(ROOT)):hashes(d) for d in (reference,v1)}
    previous_v2_hashes = read(ROOT/'pipeline_v2/reviews/cm4_citation_v2_results_20261126/completed_namespace_hashes.json')
    assert hashes(reference) == previous_v2_hashes
    original_runtime = read(ROOT/'pipeline_v2/reviews/cm4_citation_contract_20261126/final_code_binding.json')
    assert original_runtime == code_binding(), 'Native production changed'
    load_native(ROOT/'cache/cm4-citation-review-021095-preflight-20261126')
    destination = ROOT/'cache/cm4-citation-p1-context-20261126'
    plan = core.prepare(ROOT,destination,reference_run=reference)
    core.load_prepared(destination)
    summary = core.summarize(destination)
    assert not plan['context_unfit'] and len(plan['jobs']) == 37
    assert summary['finished_attempts'] == 0 and not summary['unresolved_admissions']
    assert not list(destination.glob('requests/*/admission.json'))
    prior = {j['job_id']:j for j in read(reference/'plan.json')['jobs']}
    counts, previews, added, pointers, unfulfilled = [], {}, 0, 0, []
    for job in plan['jobs']:
        old = prior[job['reference_job_id']]
        old_folder = reference/'requests'/old['job_id']
        folder = destination/'requests'/job['job_id']
        left, right = read(old_folder/'payload.json'),read(folder/'payload.json')
        original_n = len(left['excerpts'])
        assert right['excerpts'][:original_n] == left['excerpts']
        assert right['current_payload_source_refs'][:len(left['current_payload_source_refs'])] == left['current_payload_source_refs']
        for role,refs in left['m6']['identity_check']['roles'].items():
            assert right['m6']['identity_check']['roles'][role][:len(refs)] == refs
        for row in right['excerpts']:
            raw = (ROOT/'data/task1_train_files_2026/cases'/row['case_id']).read_bytes()
            assert raw[slice(*row['span_bytes'])].decode('utf-8') == row['text']
        normalized = deepcopy(right)
        for key in ('excerpts','current_payload_source_refs'):
            normalized[key] = left[key]
        normalized['m6']['identity_check']['roles'] = left['m6']['identity_check']['roles']
        for key in ('a_refs','identity_refs','b_refs'):
            normalized['available_tools'][0]['parameters']['properties'][key] = left['available_tools'][0]['parameters']['properties'][key]
        assert normalized == left, 'Non-evidence payload field changed'
        schema, old_schema = read(folder/'schema.json'),read(old_folder/'schema.json')
        Draft202012Validator.check_schema(schema)
        normalized_schema = deepcopy(schema)
        for key in ('a_refs','identity_refs','b_refs'):
            normalized_schema['anyOf'][0]['properties']['args']['properties'][key] = old_schema['anyOf'][0]['properties']['args']['properties'][key]
        assert normalized_schema == old_schema
        spec, old_spec = read(folder/'spec.json'), read(old_folder/'spec.json')
        assert spec['instructions'] == old_spec['instructions']
        assert spec['output_token_cap'] == old_spec['output_token_cap'] == 1024
        manifest = read(folder/'evidence.json')
        assert manifest['coverage_status'] == 'offline_plan_not_historical_or_model_receipt'
        added += len(right['excerpts'])-original_n
        pointers += len(manifest['literal_pointers'])
        unfulfilled += [{'case_id':job['case_id'],**item} for item in manifest['unfulfilled']]
        counts.append({'case_id':job['case_id'],'old_input_tokens':old['input_tokens'],
                       'new_input_tokens':job['input_tokens'],'input_delta':job['input_tokens']-old['input_tokens'],
                       'original_excerpts':original_n,'added_excerpts':len(right['excerpts'])-original_n,
                       'role_counts':{k:len(v) for k,v in right['m6']['identity_check']['roles'].items()},
                       'output_sample_max':max(x['tokens'] for x in job['output_samples'])})
        if job['case_id'] in ('Q19_011064','Q52_038636','Q56_024069','Q39_008851'):
            previews[job['case_id']] = {'payload':right,'evidence_manifest':manifest,
                                       'limits':'Supplementary offline plan, not historical model exposure or semantic truth.'}
    for name, value in old_hashes.items():
        assert hashes(ROOT/name) == value, 'Historical namespace mutated'
    assert original_runtime == code_binding()
    output_samples = [s['tokens'] for j in plan['jobs'] for s in j['output_samples']]
    save('historical_namespace_hashes.json',old_hashes)
    save('case_preflight.json',counts)
    save('source_previews.json',previews)
    save('preflight_validation.json',{
        'status':'LOCAL_PASS_ACTUAL_MODEL_PENDING','run_dir':str(destination.relative_to(ROOT)),
        'jobs':37,'admissions':0,'results':0,'new_provider_calls':0,
        'policy_id':plan['policy_id'],'added_excerpt_rows':added,'literal_pointers':pointers,
        'unfulfilled':unfulfilled,'input_min':min(r['new_input_tokens'] for r in counts),
        'input_max':max(r['new_input_tokens'] for r in counts),
        'planned_input_tokens':sum(r['new_input_tokens'] for r in counts),
        'old_v2_input_tokens':sum(r['old_input_tokens'] for r in counts),
        'input_delta':sum(r['input_delta'] for r in counts),
        'all_ref_output_sample_min':min(output_samples),'all_ref_output_sample_max':max(output_samples),
        'context_unfit':plan['context_unfit'],'reference_files':len(plan['reference_files']),
        'raw_source_files':len(plan['raw_sources']),'historical_namespaces_unchanged':True,
        'original_rows_and_roles_preserved':37,'non_evidence_payload_and_schema_structure_preserved':37,
        'literal_prompt_and_caps_equal_v2':37,'native_runtime_binding_unchanged':True,
        'native_prepared_binding':'PASS_but_execution_held',
        'plan_sha256':sha256((destination/'plan.json').read_bytes()).hexdigest(),
        'code_binding':core.source_binding(),'semantic_acceptance':'not_run',
        'limits':'P1 evidence ablation only; context expansion may still omit relevant material; no canonical edges or native readiness certification.'})
    print(json.dumps({'status':'PASS','run_dir':str(destination.relative_to(ROOT)),
                      'planned_input_tokens':sum(r['new_input_tokens'] for r in counts),
                      'jobs':37,'context_unfit':[],'new_provider_calls':0}))


if __name__=='__main__':
    main()
