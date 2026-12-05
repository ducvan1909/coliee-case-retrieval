"""Prepare only unsubmitted P1 requests and prove immutable parent preservation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
OUT=Path(__file__).resolve().parent


def read(path):return json.loads(path.read_bytes())
def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def hashes(directory):
    return {str(p.relative_to(directory)):sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob('*') if p.is_file()}


def main():
    from pipeline_v2.experiments.cm4_citation_p1 import core
    from pipeline_v2.experiments.context_manager_v2.engine import code_binding
    parent=ROOT/'cache/cm4-citation-p1-context-20261126'
    original=read(OUT/'parent_namespace_hashes.json')
    assert hashes(parent)==original
    current_runtime=code_binding()
    assert current_runtime==read(ROOT/'pipeline_v2/reviews/cm4_citation_contract_20261126/final_code_binding.json')
    old_plan=core._load_prepared(parent,allow_code_drift=True)
    old_summary=core.summarize(parent,allow_code_drift=True)
    done_ids={r['job_id'] for r in old_summary['results']}
    destination=ROOT/'cache/cm4-citation-p1-continue-dedup-20261126'
    plan=core.prepare_continuation(ROOT,destination,parent_run=parent)
    core.load_prepared(destination)
    summary=core.summarize(destination)
    assert len(plan['jobs'])==27 and not(done_ids & {j['job_id'] for j in plan['jobs']})
    assert summary['finished_attempts']==0 and not summary['unresolved_admissions']
    assert plan['decision_policy']==core.DEDUP_POLICY
    assert plan['parent_summary']['status_counts']=={'success':9,'invalid':1,'failure':0,'unknown':0}
    for job in plan['jobs']:
        for name in ('payload.json','schema.json','spec.json','evidence.json'):
            assert (destination/'requests'/job['job_id']/name).read_bytes()==(parent/'requests'/job['job_id']/name).read_bytes()
        assert not(parent/'requests'/job['job_id']/'admission.json').exists()
    recovery=read(destination/'parent_recovery.json')['records']
    assert len(recovery)==1 and recovery[0]['case_id']=='Q19_059569'
    assert recovery[0]['normalization']['removed_count']==1
    assert recovery[0]['normalized_action']['args']['b_refs']==['ra9f8e9516a']
    assert recovery[0]['canonical_edges_written']==0
    assert hashes(parent)==original,'Original invalid/receipts were changed'
    assert code_binding()==current_runtime
    # Check comparators for the same ref-set policy without accepting/relabeling them.
    comparators={}
    for name in ('cm4-citation-p0-loaderfix-20261126','cm4-citation-p0-v2-20261126'):
        directory=ROOT/'cache'/name
        p=core.probe._load_prepared(directory,allow_code_drift=True)
        s=core.probe.summarize(directory,allow_code_drift=True)
        assert s['all_success']
        by_job={j['job_id']:j for j in p['jobs']}
        duplicate_records=0
        for result in s['results']:
            raw=json.loads(result['raw_reply'])
            duplicate_records+=any(len(raw['args'][role])!=len(set(raw['args'][role]))
                                   for role in ('a_refs','identity_refs','b_refs'))
        comparators[name]={'records':len(s['results']),'records_with_duplicate_refs':duplicate_records}
    save('preflight_validation.json',{
        'status':'LOCAL_PASS_MODEL_CONTINUATION_PENDING','run_dir':str(destination.relative_to(ROOT)),
        'decision_policy':plan['decision_policy'],'parent_attempts':10,'parent_strict_success':9,
        'parent_original_invalid':1,'offline_format_recovered':1,'new_initial_submissions':27,
        'new_admissions':0,'new_results':0,'new_provider_calls':0,
        'new_job_ids_disjoint_from_parent_admitted':True,'all_4_frozen_files_byte_equal_parent':27,
        'parent_entire_namespace_unchanged':True,'native_code_binding_unchanged':True,
        'parent_input_tokens':old_summary['reported_input_tokens'],
        'parent_output_tokens':old_summary['reported_output_tokens'],
        'parent_provider_latency_ms':old_summary['provider_latency_ms'],
        'remaining_planned_input_tokens':sum(j['input_tokens'] for j in plan['jobs']),
        'first_remaining_case':plan['jobs'][0]['case_id'],'comparator_ref_audit':comparators,
        'parent_files_pinned':len(plan['parent_files']),'source_binding':core.source_binding(),
        'plan_sha256':sha256((destination/'plan.json').read_bytes()).hexdigest(),
        'limits':'Parent is still 9 strict success / 1 invalid. Offline recovery is formatting only, not a new model call, semantic correction or canonical edge.'})
    print(json.dumps({'status':'PASS','run_dir':str(destination.relative_to(ROOT)),
                      'new_initial_submissions':27,'offline_format_recovered':1,'new_provider_calls':0}))


if __name__=='__main__':main()
