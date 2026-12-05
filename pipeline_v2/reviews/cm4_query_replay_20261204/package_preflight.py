"""Exact replay package with scripted generation and real worker; no model RPC."""
import json,socket
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_query_replay_generation import FakeProvider,part
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    package=Path(read_json(OUT/'prepared.json')['package'])
    mp=package/'bundle/manifest.json';manifest=read_json(mp);source=part()
    with TemporaryDirectory(prefix='query-replay-exact-',dir=ROOT/'cache')as d:
        work=Path(d)/'work';work.mkdir()
        with(patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')),
             patch.object(socket.socket,'connect_ex',side_effect=AssertionError('No network/provider')),
             patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan)):
            plan=core.prepare(ROOT,manifest,work,source)
            provider=FakeProvider(plan)
            core.run_generations(ROOT,manifest,work,source,lambda _:None,
                method=provider,resolve=provider.resolve,wait=provider.wait)
            spec=core.make_spec(ROOT,mp,work,source,authorized=False)
            result=worker.execute(spec,ROOT,work,lambda _:None,manifest=manifest,
                mode='prepare',max_new_controller_calls=1059,allow_materialization=False)
        assert result['status']=='PASS_QUERY_REPLAY_ACTUAL_PREFIX'
        assert result['usage']['requests']==29 and result['cache']['ready_items']==0
        assert result['query_generation']['physical_requests']==21 and len(provider.calls)==21
        assert not list((work/'effects').glob('*/attempt.json'))
        result.update(exact_manifest_sha256=digest(mp),bundle_id=read_json(package/'plan.json')['bundle_id'],
            synthetic_generation_calls=21,paid_provider_calls=0,network_calls=0,
            generation_packet_input_tokens=[i['generation_spec']['input_tokens']for i in plan['items']],
            fixture='Actual source117/choices54, synthetic21rawqueryreceipts; realworker/Engine/tokenizer; no qualityclaim')
    (OUT/'package-preflight.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k]for k in ('status','bundle_id','input_tokens','synthetic_generation_calls','paid_provider_calls')},indent=2))


if __name__=='__main__':main()
