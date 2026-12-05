"""Exact new manifest: actual frozen source, real Delta, synthetic RPC only."""
import json,socket
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_query_replay_generation import FakeProvider,part
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.deployments.modal_cm4_runtime.restart_service import _run_query_generations

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    package=Path(read_json(OUT/'prepared.json')['package'])
    mp=package/'bundle/manifest.json';manifest=read_json(mp);source=part()
    with TemporaryDirectory(prefix='query-replay-cpfix-',dir=ROOT/'cache')as d:
        temp=Path(d);work=temp/'work';work.mkdir();mutable=temp/'m3';mutable.mkdir()
        with(patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')),
             patch.object(socket.socket,'connect_ex',side_effect=AssertionError('No network/provider')),
             patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan)):
            plan=core.prepare(ROOT,manifest,temp/'planning',source)
            provider=FakeProvider(plan)
            write_once(work/'cloud-spec.json',core.make_spec(ROOT,mp,work,source,authorized=False))
            write_once(work/'query-replay-ready.json',{'status':'LOCAL_SYNTHETIC_PROBE'})
            binding={'bundle_sha256':digest(mp),'run_id':read_json(package/'plan.json')['target_run_id']}
            cp=DeltaCheckpoints(temp/'state',{'work':work,'m3_runtime':mutable},lambda:None,binding)
            error=_run_query_generations(core,ROOT,manifest,work,source,cp,mutable,
                method=provider,resolve=provider.resolve,wait=provider.wait)
            assert error is None and len(provider.calls)==21
            restored=temp/'restored';restored.mkdir();rm=temp/'restored-m3';rm.mkdir()
            replay=DeltaCheckpoints(temp/'state',{'work':restored,'m3_runtime':rm},lambda:None,binding)
            replay.restore()
            error=_run_query_generations(core,ROOT,manifest,restored,source,replay,rm,
                method=provider,resolve=provider.resolve,wait=provider.wait)
            assert error is None and len(provider.calls)==21
            spec=core.make_spec(ROOT,mp,restored,source,authorized=False)
            result=worker.execute(spec,ROOT,restored,lambda _:None,manifest=manifest,
                mode='prepare',max_new_controller_calls=1059,allow_materialization=False)
        assert result['status']=='PASS_QUERY_REPLAY_ACTUAL_PREFIX'
        assert result['usage']['requests']==29 and result['cache']['ready_items']==0
        assert result['query_generation']['physical_requests']==21
        assert not list((restored/'effects').glob('*/attempt.json'))
        result.update(exact_manifest_sha256=digest(mp),bundle_id=binding['bundle_sha256'][:24],
            synthetic_generation_calls=21,paid_provider_calls=0,network_calls=0,
            real_delta_checkpoint=True,restored_generation_complete=True,resend_count=0,
            generation_packet_input_tokens=[i['generation_spec']['input_tokens']for i in plan['items']],
            fixture='Actual source117/choices54; synthetic21 receipts; real Delta restore and worker; no quality claim')
    (OUT/'package-preflight.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k]for k in ('status','bundle_id','input_tokens','synthetic_generation_calls','paid_provider_calls')},indent=2))


if __name__=='__main__':main()
