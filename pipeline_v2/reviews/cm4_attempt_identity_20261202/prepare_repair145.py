"""Prepare the SDK fix package locally, reusing the existing data archive."""
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime import paid_adoption as core,handoff_prepare
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once


def main():
    home=ROOT/'cache/repair145';home.mkdir(exist_ok=True)
    contract=read_json(ROOT/'cache/adopt142/adoption-contract.json')
    repair=read_json(ROOT/'cache/r145/repair.json')
    launch=core.launch(core.EXECUTION_MANIFEST,contract,repair=repair)
    request={'version':handoff_prepare.REQUEST_VERSION,'stage':'paid-run-adopt',
        'run_id':core.RUN,'launch_template':str(home/'template.json')}
    for name,value in(('template.json',launch),('request.json',request)):
        if(home/name).exists():assert read_json(home/name)==value
        else:write_once(home/name,value)
    result=handoff_prepare.prepare(ROOT,home/'request.json');plan=result['plan']
    summary={k:plan[k]for k in('package','bundle_id','manifest_sha256','provider_request_caps',
        'upload_bytes','archive_upload_bytes')}
    summary['source_tip']=repair['source_tip']
    target=home/'prepared.json'
    if target.exists():assert read_json(target)==summary
    else:write_once(target,summary)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
