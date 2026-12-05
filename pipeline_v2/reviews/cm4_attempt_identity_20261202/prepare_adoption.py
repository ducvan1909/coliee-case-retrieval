"""Seal the verified paid-run adoption control package, locally only."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime import paid_adoption as core,handoff_prepare
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.deployments.modal_cm4_runtime import paid_adoption_service as service

HOME=ROOT/'cache/r142';PREPARED=ROOT/'cache/adopt142'


def persist(path,value):
    if path.exists():
        if read_json(path)!=value:raise AssertionError('Prior immutable adoption input differs: '+str(path))
    else:write_once(path,value)


def main():
    contract=core.build_contract(read_json(HOME/'adoption-snapshot.json'),read_json(HOME/'source-config.json'))
    persist(PREPARED/'adoption-contract.json',contract)
    template=service.launch(core.EXECUTION_MANIFEST,contract)
    persist(PREPARED/'approved-launch-template.json',template)
    request={'version':handoff_prepare.REQUEST_VERSION,'stage':service.STAGE,'run_id':core.RUN,
        'launch_template':str(PREPARED/'approved-launch-template.json')}
    persist(PREPARED/'prepare-request.json',request)
    result=handoff_prepare.prepare(ROOT,PREPARED/'prepare-request.json');plan=result['plan']
    summary={k:plan[k]for k in('package','bundle_id','manifest_sha256','stage','target_run_id',
        'provider_request_caps','upload_bytes','archive_upload_bytes')}
    persist(PREPARED/('prepared-'+plan['bundle_id']+'.json'),summary)
    print(json.dumps({**summary,'reused':result['reused'],'new_provider_calls':0},indent=2))


if __name__=='__main__':main()
