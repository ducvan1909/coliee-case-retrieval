"""Prepare fixed-survey query replay locally; never deploy or execute models."""
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare,query_replay as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.deployments.modal_cm4_runtime import query_replay_retry_service as service

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
SOURCE=ROOT/'pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204'


def main():
    contract=read_json(SOURCE/'source-contract.json')
    part={'contract':contract,'source_work':str(SOURCE/'restored/work'),
          'source_manifest_path':str(ROOT/'cache/cm4-prepared/aaaa19f21739d97f77e3511c-0e894fff2ea9/bundle/manifest.json')}
    proof=core.inspect_source(ROOT,part['source_work'],part['source_manifest_path'],contract)
    request=handoff_prepare._default_request()
    request.update(stage=service.STAGE,run_id=service.RUN,launch_template=service.launch(handoff_prepare.DEFAULT_BASE_SHA,contract,read_json(OUT/'predecessor-proof.json')))
    path=ROOT/'cache/cm4-query-replay-checkpoint-retry-request-v1.json'
    if path.exists():
        if read_json(path)!=request:raise ValueError('Existing replay request changed; preserve it')
    else:path.write_text(json.dumps(request,indent=2)+'\n',encoding='utf-8')
    result=handoff_prepare.prepare(ROOT,path)
    (OUT/'prepared.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    (OUT/'source-part.json').write_text(json.dumps(part,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'package':result['package'],'bundle_id':result['plan']['bundle_id'],
        'caps':result['plan']['provider_request_caps'],'provider_calls':0},indent=2))


if __name__=='__main__':main()
