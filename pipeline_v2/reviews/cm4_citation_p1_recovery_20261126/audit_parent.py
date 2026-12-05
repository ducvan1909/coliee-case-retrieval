"""Capture the strict P1 failure before any new continuation policy is used."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent


def main():
    from jsonschema import Draft202012Validator
    from pipeline_v2.experiments.cm4_citation_p1 import core
    directory = ROOT/'cache/cm4-citation-p1-context-20261126'
    plan = core._load_prepared(directory,allow_code_drift=True)
    summary = core.summarize(directory,allow_code_drift=True)
    assert summary['finished_attempts']==10 and summary['status_counts']=={
        'success':9,'invalid':1,'failure':0,'unknown':0}
    assert not summary['unresolved_admissions']
    jobs = {j['job_id']:j for j in plan['jobs']}
    raw_rows = []
    for result in summary['results']:
        job = jobs[result['job_id']]
        core.probe._verify_completed_receipt(result,job,plan['controller_pin'])
        raw = json.loads(result['raw_reply'])
        Draft202012Validator(core.read(directory/'requests'/job['job_id']/'schema.json')).validate(raw)
        duplicates = {field:[r for i,r in enumerate(raw['args'][field]) if r in raw['args'][field][:i]]
                      for field in ('a_refs','identity_refs','b_refs')}
        raw_rows.append({'case_id':job['case_id'],'status':result['status'],'action':raw,
                         'duplicate_refs':{k:v for k,v in duplicates.items() if v},
                         'call_id':result['receipt']['call_id'],
                         'result_sha256':sha256((directory/'requests'/job['job_id']/'result.json').read_bytes()).hexdigest()})
    invalid = next(row for row in raw_rows if row['status']=='invalid')
    assert invalid['case_id']=='Q19_059569' and invalid['duplicate_refs']=={'b_refs':['ra9f8e9516a']}
    hashes = {str(p.relative_to(directory)):sha256(p.read_bytes()).hexdigest()
              for p in directory.rglob('*') if p.is_file()}
    out = {'checkpoint':'strict_parent_stopped_10_of_37','summary':{k:v for k,v in summary.items() if k!='results'},
           'raw_decisions':raw_rows,'unsubmitted_cases':27,'new_provider_calls':0,
           'limits':'Raw duplicate-only failure is still protocol invalid under its original policy, not a semantic verdict.'}
    (OUT/'parent_audit.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (OUT/'parent_namespace_hashes.json').write_text(json.dumps(hashes,indent=2)+'\n',encoding='utf-8')
    print('PASS: strict parent 9 success / 1 duplicate-only invalid, 27 unsubmitted, no new calls')


if __name__=='__main__':
    main()
