"""Offline gates against the final sealed campaign; never uses a Modal client."""
from copy import deepcopy
from hashlib import sha256
import io,json
from pathlib import Path
import time,unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,verified_source_digest
from pipeline_v2.experiments.cm4_modal_runtime.campaign import load
from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
from pipeline_v2.experiments.cm4_modal_runtime.tests import test_relocated_bindings as relocated


def main():
    root=Path(__file__).resolve().parents[3];out=Path(__file__).resolve().parent
    prep=read_json(out/'prepared-campaign.json');campaign=load(prep['campaign'],root)
    frozen=read_json(out/'frozen-code.json')['code']
    plans=[inspect_package(root/p['package'],root=root,require_worktree=True)for p in campaign['packages']]
    assert len({p['manifest_sha256']for p in plans})==1
    assert plans[0]['provider_request_caps']=={'controller':0,'embedding':45,'reranker':24}
    assert plans[0]['effective_helper_allowance']['embedding']=={'max_requests':45,'max_input_tokens':522669}
    assert plans[1]['provider_request_caps']=={'controller':1109,'embedding':46,'reranker':24}
    manifest=read_json(root/campaign['packages'][0]['package']/'bundle/manifest.json')
    for name,h in frozen.items():
        assert manifest['code'][name]==h
        assert sha256((root/name).read_bytes()).hexdigest()==h
    for name,h in manifest['code'].items():assert verified_source_digest(root,name,h,manifest)==h
    protected=read_json(out/'protected-execution-before.json')
    for name,h in protected.items():assert sha256((root/name).read_bytes()).hexdigest()==h
    names=[
        'pipeline_v2.experiments.cm4_modal_runtime.tests.test_relocated_bindings.RelocatedBindingsTests',
        'pipeline_v2.experiments.cm4_modal_runtime.tests.test_provider_target.ProviderTargetTests',
        'pipeline_v2.experiments.cm4_modal_runtime.tests.test_provider_target.PreparedCheckpointTargetTests.test_checkpoint_target_is_persisted_and_old_plan_rejected',
    ]
    log=io.StringIO();start=time.perf_counter()
    with patch.object(relocated,'current_manifest',side_effect=lambda:deepcopy(manifest)):
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(names))
    (out/'exact-package-tests.log').write_text(log.getvalue(),encoding='utf-8')
    proof={'status':'PASS'if result.wasSuccessful()else'FAIL','campaign':prep['campaign'],
           'manifest_sha256':plans[0]['manifest_sha256'],'bundle_id':plans[0]['bundle_id'],
           'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
           'skips':len(result.skipped),'elapsed_seconds':time.perf_counter()-start,
           'active_code_pins':len(frozen),'all_code_and_compatibility_pins':len(manifest['code']),
           'protected_execution_files_unchanged':len(protected),'plans':plans,'provider_calls':0,
           'network_calls':0,'actual_linux_execution':False}
    (out/'exact-package-proof.json').write_text(json.dumps(proof,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in proof.items()if k!='plans'}),flush=True)
    print(log.getvalue()[-1800:])
    return not result.wasSuccessful()


if __name__=='__main__':raise SystemExit(main())
