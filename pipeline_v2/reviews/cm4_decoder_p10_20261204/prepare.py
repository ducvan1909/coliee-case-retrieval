"""Prepare the new decoder/one-way fresh package locally; no remote calls."""
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    request=handoff_prepare.consolidated_request(ROOT)
    result=handoff_prepare.prepare(ROOT,request)
    (OUT/'prepared.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    plan=result['plan']
    print(json.dumps({'package':result['package'],'bundle_id':plan['bundle_id'],
        'request_caps':plan['provider_request_caps'],'provider_calls':0},indent=2))


if __name__=='__main__':main()
