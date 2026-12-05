"""Prepare two local jobs on the first previously proposed query; never inference."""
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_citation_p3 import core
from pipeline_v2.experiments.cm4_citation_p3.execution import stage_runtime

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
ORIGIN=ROOT/'cache/cm4-citation-p3-infrastructure-draft-v2-20261127'
DRAFT=ROOT/'cache/cm4-citation-p3-budgetfix-draft-local-v2-20261127'
RUN=ROOT/'cache/cm4-citation-p3-budgetfix-local-v2-20261127'


def main():
    origin=core.load_manifest(ORIGIN,allow_infrastructure_drift=True)
    core.draft_manifest(ROOT,DRAFT,origin['query_ids'][:1],1,origin['seed'],origin['settings'],
        exposed_ids=origin['exposure']['explicit_denylist'],baseline_manifest=ORIGIN)
    m=stage_runtime(ROOT,DRAFT,RUN)
    old=core.load_manifest(ROOT/'cache/cm4-citation-p3-runtime-preflight-20261127',allow_infrastructure_drift=True)
    assert m['solver_snapshot']==old['solver_snapshot']
    assert m['baseline_snapshot_ref']['files']==old['baseline_snapshot_ref']['files']
    assert all(row['passed'] for row in m['preflight_summary'])
    assert not m['execution_ready'] and not any(m['runtime_config']['approvals'].values())
    result={'status':'PASS_LOCAL_ONLY','jobs':len(m['jobs']),'query_ids':m['query_ids'],
        'arm_solver_bytes_unchanged':True,'execution_ready':False,'new_provider_calls':0,
        'run_dir':str(RUN.relative_to(ROOT)),'code_binding':m['code_binding']}
    (OUT/'local_preparation_v2.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='code_binding'}))


if __name__=='__main__':main()
