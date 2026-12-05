"""Prepare one verified pre-execution retry locally, with no dispatch."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare
from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_retry_service as service

HOME=ROOT/'cache/lc412-retry'
OLD=ROOT/'cache/cm4-prepared/a2c06ca12d4870c03e123e63-652d3e13ec68'


def persist(path,value):
    if path.exists():
        if read_json(path)!=value:raise AssertionError('Immutable local retry input differs: '+str(path))
    else:write_once(path,value)


def main():
    old=read_json(OLD/'launch.json');snapshot=read_json(HOME/'predecessor-snapshot.json')
    attestation=service.build_attestation(snapshot,old)
    persist(HOME/'predecessor-attestation.json',attestation)
    template=service.launch(service.OLD_MANIFEST,old['source_contract'],attestation)
    persist(HOME/'approved-launch-template.json',template)
    request={'version':handoff_prepare.REQUEST_VERSION,'stage':service.STAGE,
        'run_id':old['target_run_id'],'launch_template':str(HOME/'approved-launch-template.json')}
    persist(HOME/'prepare-request.json',request)
    result=handoff_prepare.prepare(ROOT,HOME/'prepare-request.json')
    plan=result['plan']
    summary={k:plan[k]for k in ('package','bundle_id','manifest_sha256','stage','target_run_id',
        'provider_request_caps','upload_bytes','archive_upload_bytes')}
    persist(HOME/('prepared-'+plan['bundle_id']+'.json'),summary)
    print(json.dumps({**summary,'reused':result['reused'],'new_provider_calls':0},indent=2))


if __name__=='__main__':main()
