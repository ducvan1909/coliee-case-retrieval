"""Local exact-package gates, source previews and old-artifact preservation."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import campaign,fresh_case,runtime_profile
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest
from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
from pipeline_v2.experiments.cm4_modal_runtime import query_attribution_compare as compare
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.agent_harness.contracts import encode

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')),patch.object(
            socket.socket,'connect_ex',side_effect=AssertionError('No network')):
        prepared=json.loads((OUT/'prepare.log').read_text(encoding='utf-8-sig'))
        path=Path(prepared['campaign']);value=campaign.load(path,ROOT)
        assert value['version']=='cm4-attribution-query-supplement-campaign-v2'
        packages=[];bundles=[]
        for row in value['packages']:
            folder=ROOT/row['package'];plan=inspect_package(folder,ROOT,require_worktree=True)
            manifest=read_json(folder/'bundle/manifest.json');launch=read_json(folder/'launch.json')
            active=source_closure(ROOT)
            assert all(manifest['code'].get(name)==digest(ROOT/name)for name in active)
            assert len(active)>=168
            if row['stage']=='fresh-case':
                assert launch['runtime_profile']==runtime_profile.fresh_descriptor()
                with TemporaryDirectory(dir=ROOT/'cache')as work:
                    spec=fresh_case.make_spec(ROOT,folder/'bundle/manifest.json',Path(work))
                    fresh_case.validate_spec(spec,manifest,ROOT,Path(work))
                    assert spec['options']['source_query_contract']=='cm4-source-bound-v4'
                    assert not spec['allow_provider_execution']
            else:
                from pipeline_v2.deployments.modal_cm4_runtime import query_compare_service
                query_compare_service.validate_config(launch,digest(folder/'bundle/manifest.json'),plan['target_run_id'])
            assert not(folder/'execution').exists(),'Local preparation must not admit execution'
            bundles.append(plan['bundle_id'])
            packages.append({'stage':plan['stage'],'package':str(folder.relative_to(ROOT)),
                'bundle_id':plan['bundle_id'],'run_id':plan['target_run_id'],'plan_sha256':digest(folder/'plan.json'),
                'active_code_files':len(active),'all_code_and_compatibility_files':len(manifest['code']),
                'provider_request_caps':plan['provider_request_caps'],'upload_bytes':plan['upload_bytes']})
        assert len(set(bundles))==1
        protected=read_json(ROOT/'pipeline_v2/reviews/cm4_provider_pins_20261203/protected-execution-before.json')
        assert all(digest(ROOT/name)==pin for name,pin in protected.items())
        old=read_json(ROOT/'cache/cm4-completion/f8882edef50de77ef682867e.json')
        for row in old['packages']:
            inspect_package(ROOT/row['package'],ROOT,require_worktree=False)
            assert digest(ROOT/row['package']/'plan.json')==row['plan_sha256']
        trace=ROOT/'pipeline_v2/reviews/cm4_053591_independent_deep_20261203/trace.jsonl'
        assert digest(trace)=='336fab43e75880c632685d4baf1dbab79cb37bc5c6237d816b9c614797839e22'
        with trace.open(encoding='utf-8')as stream:
            final=next(r['result']for r in (json.loads(line)for line in reversed(stream.readlines()))if r.get('event')=='run_finished')
        context=deepcopy(final['context'])
        # Preview only: reactivate a private copy to inspect fixed source packets.
        # This does not become a production decision or remote execution plan.
        for row in context['source_gate'].values():
            if row.get('status')=='searched':row['status']='approved'
        raw=(ROOT/'data/task1_train_files_2026/cases'/compare.QUERY).read_bytes()
        items=compare.fixed_items(context,raw);transport=ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',remote_factory=lambda:None)
        previews=[]
        for item in items:
            body,spec=compare.generation_packet(item,transport)
            assert transport.verify_frozen_request(encode(body),compare.SCHEMA,spec)[1]==spec['input_tokens']<=8500
            previews.append({'source_span':item['anchor']['span_bytes'],
                'attribution_span':item['manual_attribution']['span_bytes'],
                'attribution_changes_source_text':item['attribution_changes_text'],
                'controller_input_tokens':spec['input_tokens'],'controller_output_cap':1024,
                'source_before':item['source'],'source_after':item['attributed_source'],
                'manual_attribution':item['manual_attribution'],
                'historical_reason':item['historical_reason'],'retrieval_query':None})
        pins={name:digest(ROOT/name)for name in sorted(source_closure(ROOT))}
        report={'status':'PASS_LOCAL_ONLY','campaign':str(path.relative_to(ROOT)),'campaign_sha256':digest(path),
                'packages':packages,'protected_old_receipts':len(protected),'old_sealed_collect_inspections':2,
                'prepare_provider_requests':0,'deployments':0,'source_pins':pins,
                'fixed_packet_previews':previews,'semantic_quality':'not evaluated','evaluation_design':'supplemented_variants_not_controlled',
                'authorization':'User requested equal source/query token cap and prompt fixes; supplemented diagnostic is not controlled; AG executes; old grants retained'}
        (OUT/'READY.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        print(json.dumps({k:v for k,v in report.items()if k not in('source_pins','fixed_packet_previews')},indent=2))


if __name__=='__main__':main()
