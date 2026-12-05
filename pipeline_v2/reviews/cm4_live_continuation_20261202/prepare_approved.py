"""Create/reuse the approved live package locally; never deploy or infer."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare,live_checkpoint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_service


def persist(path,value):
    if path.exists():
        if read_json(path)!=value:raise AssertionError('Prior approved input differs: '+str(path))
    else:write_once(path,value)


def main():
    home=ROOT/'cache/lc412';contract=read_json(home/'source-contract.json')
    # Top-level placeholder is replaced by prepare; the source manifest and
    # nested approval/caps remain byte-for-byte pinned to the original source.
    template=home/'approved-launch-template.json'
    persist(template,live_checkpoint_service.launch(live_checkpoint.SOURCE_BUNDLE,contract))
    request=home/'prepare-request.json'
    persist(request,{'version':handoff_prepare.REQUEST_VERSION,'stage':live_checkpoint_service.STAGE,
        'run_id':live_checkpoint.TARGET,'launch_template':str(template)})
    result=handoff_prepare.prepare(ROOT,request)
    plan=result['plan']
    summary={k:plan[k]for k in('package','bundle_id','manifest_sha256','stage','target_run_id',
        'provider_request_caps','upload_bytes','archive_upload_bytes')}
    persist(home/('prepared-'+plan['bundle_id']+'.json'),summary)
    print(json.dumps({**summary,'reused':result['reused'],'provider_calls':0},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
