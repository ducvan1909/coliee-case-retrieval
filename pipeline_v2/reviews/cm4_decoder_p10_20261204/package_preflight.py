"""Use the exact sealed fresh manifest with the real worker, no provider."""
import json,socket
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pipeline_v2.experiments.cm4_modal_runtime import fresh_case,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest
from pipeline_v2.experiments.cm4_modal_runtime.native import validate_native_spec
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    package=Path(read_json(OUT/'prepared.json')['package'])
    mp=package/'bundle/manifest.json';manifest=read_json(mp)
    with TemporaryDirectory(prefix='p10-exact-',dir=ROOT/'cache')as directory:
        work=Path(directory)/'work';work.mkdir()
        spec=fresh_case.make_spec(ROOT,mp,work,authorized=False)
        validate_native_spec(spec,manifest,ROOT,work,allow_execution=False)
        with (patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')),
              patch.object(socket.socket,'connect_ex',side_effect=AssertionError('No network/provider')),
              patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan)):
            result=worker.execute(spec,ROOT,work,lambda _:None,manifest=manifest,mode='prepare',
                max_new_controller_calls=1109,allow_materialization=False)
        assert result['status']=='PASS_CLOUD_FRESH_CASE_PREFLIGHT'
        assert result['provider_calls']==0 and result['controller_baseline']['requests']==0
        assert result['cache']['ready_items']==0 and not result['old_cache_live_consumer_enabled']
        assert result['runtime_profile']['source_query_contract']=='cm4-source-bound-v5'
        assert 0<result['prepared_input_tokens']<=8500
        assert not list((work/'effects').glob('*/attempt.json'))
        result.update(exact_manifest_sha256=digest(mp),bundle_id=read_json(package/'plan.json')['bundle_id'],
                      network_calls=0,provider_effects=0,sparse_fixture='frozen accepted plan; actual worker/Engine/tokenizer')
    (OUT/'package-preflight.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':result['status'],'bundle_id':result['bundle_id'],
        'prepared_input_tokens':result['prepared_input_tokens'],'provider_calls':0},indent=2))


if __name__=='__main__':main()
