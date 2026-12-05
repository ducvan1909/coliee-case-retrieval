"""Final exact-package actual Engine/index/tokenizer gate, zero network."""
from hashlib import sha256
import json
from pathlib import Path
import socket
import sys
from time import perf_counter
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))


def main():
    from pipeline_v2.experiments.cm4_modal_runtime import fresh_case,worker,runtime_profile
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest,verified_source_digest
    from pipeline_v2.experiments.cm4_modal_runtime.native import validate_native_spec
    from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
    out=Path(__file__).resolve().parent
    prepared=read_json(out/'prepared-campaign.json')
    campaign=read_json(prepared['campaign'])
    plans=[]
    for row in campaign['packages']:
        package=ROOT/row['package']
        plans.append(inspect_package(package,root=ROOT,require_worktree=True))
    assert [p['stage'] for p in plans]==['retrieval-compare','fresh-case']
    assert plans[0]['provider_request_caps']=={'controller':0,'embedding':46,'reranker':24}
    assert plans[1]['provider_request_caps']=={'controller':1109,'embedding':46,'reranker':24}
    fresh=ROOT/campaign['packages'][1]['package'];mp=fresh/'bundle/manifest.json';manifest=read_json(mp)
    started=perf_counter()
    existing=out/'actual-worker-manifest.json'
    if existing.exists():
        receipt=read_json(existing)
        assert receipt['manifest_sha256']==digest(mp)
        assert receipt['network_forbidden'] and receipt['provider_calls']==0
        work=Path(receipt['workdir']);result=receipt['result']
        worker_seconds=receipt['elapsed_seconds']
    else:
        work=out/'actual-package-worker';work.mkdir()
        spec=fresh_case.make_spec(ROOT,mp,work,authorized=False)
        validate_native_spec(spec,manifest,ROOT,work)
        with patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden')), \
                patch.object(socket.socket,'connect_ex',side_effect=AssertionError('Network forbidden')):
            result=worker.execute(spec,ROOT,work,lambda reason:None,mode='prepare',manifest=manifest)
        worker_seconds=perf_counter()-started
    assert result['status']=='PASS_CLOUD_FRESH_CASE_PREFLIGHT' and result['provider_calls']==0
    assert result['runtime_profile']==runtime_profile.descriptor()
    helper=read_json(work/'helper-allowance.json')
    for component in ('embedding','reranker'):
        assert helper[component]=={**runtime_profile.ALLOWANCE[component],
                                   'max_logical_items':runtime_profile.ALLOWANCE[component]['max_requests']}
    assert all(verified_source_digest(ROOT,n,h,manifest)==h for n,h in manifest['code'].items())
    old=read_json(ROOT/'pipeline_v2/reviews/cm4_allowance_20261203/protected-before.json')
    protected={n:v for n,v in old.items() if n.startswith('cache/')}
    assert all((ROOT/n).stat().st_size==v['bytes'] and digest(ROOT/n)==v['sha256'] for n,v in protected.items())
    proof={'status':'PASS_EXACT_COMPLETION_PACKAGES_AND_ACTUAL_FRESH_WORKER',
           'campaign':prepared['campaign'],'plans':plans,'actual_worker':result,
           'helper_limits':helper,'production_and_compat_code_pins':len(manifest['code']),
           'actual_worker_elapsed_seconds':worker_seconds,
           'actual_worker_manifest_sha256':digest(mp),
           'protected_sealed_files':len(protected),'elapsed_seconds':perf_counter()-started,
           'provider_calls':0,'network_forbidden':True,'remote_calls':0}
    write_once(out/'actual-package-preflight.json',proof)
    print(json.dumps({k:proof[k] for k in ('status','campaign','production_and_compat_code_pins',
                      'protected_sealed_files','elapsed_seconds','provider_calls')},indent=2))


if __name__=='__main__':main()
