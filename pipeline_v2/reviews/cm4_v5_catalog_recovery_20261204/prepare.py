"""Local-only source audit then seal one continuation package; no Modal calls."""
import json
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import catalog_recovery as core
from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest
from pipeline_v2.deployments.modal_cm4_runtime import catalog_recovery_service as service

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
SOURCE_MANIFEST=ROOT/'cache/cm4-prepared/aaaa19f21739d97f77e3511c-0e894fff2ea9/bundle/manifest.json'


def main():
    proof=core.inspect_source(ROOT,OUT/'restored/work',OUT/'restored/m3_runtime',SOURCE_MANIFEST)
    contract=proof['contract']
    if fingerprint(contract)!=service.SOURCE_CONTRACT_SHA:raise ValueError('Pin reviewed source contract before preparing')
    (OUT/'source-contract.json').write_text(json.dumps(contract,indent=2)+'\n',encoding='utf-8')
    request=handoff_prepare._default_request()
    request.update(stage=service.STAGE,run_id=service.RUN,
                   launch_template=service.launch(handoff_prepare.DEFAULT_BASE_SHA,contract))
    requestpath=ROOT/'cache/cm4-v5-catalog-recovery-request-v1.json'
    if requestpath.exists():
        if read_json(requestpath)!=request:raise ValueError('Existing recovery request changed')
    else:requestpath.write_text(json.dumps(request,indent=2)+'\n',encoding='utf-8')
    result=handoff_prepare.prepare(ROOT,requestpath)
    (OUT/'prepared.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'package':result['package'],'bundle_id':result['plan']['bundle_id'],
                     'provider_calls':0,'remaining':contract['remaining']},indent=2))


if __name__=='__main__':main()
