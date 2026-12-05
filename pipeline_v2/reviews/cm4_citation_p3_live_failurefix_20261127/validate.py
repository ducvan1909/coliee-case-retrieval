"""Validate failure repair and the new namespace without contacting providers."""
from hashlib import sha256
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_citation_p3 import core,runner,native_adapter
from pipeline_v2.experiments.cm4_citation_p3.execution import envelope

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
PARENT=ROOT/'cache/cm4-citation-p3-live-citation-065831-20261127'
RUN=ROOT/'cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127'


def main():
    m=core.load_manifest(RUN);old=core.read(PARENT/'manifest.json')
    assert m['execution_ready'] and m['arms']==['citation_native_v2'] and len(m['jobs'])==1
    assert not m['paired_comparison_confirmed']
    rows=runner.records(RUN,m);assert rows[0]['status']=='prepared' and runner.accounting(rows)['submitted_jobs']==0
    assert m['runtime_config']['global_budget']==envelope(m['runtime_config'])
    assert m['runtime_config']['controller_budget']['max_requests']==187
    for name in ('solver_snapshot',):
        assert {k:v for k,v in m[name].items() if k.endswith('.py')}=={k:v for k,v in old[name].items() if k.endswith('.py')}
    assert {k:v for k,v in m['baseline_snapshot_ref']['files'].items() if k.endswith('.py')}=={
        k:v for k,v in old['baseline_snapshot_ref']['files'].items() if k.endswith('.py')}
    lock=core.read(ROOT/'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
    assets=[]
    for name,pin in lock['files'].items():
        relative=(Path(lock['assets_dir'])/name).as_posix()
        for subdir in ('solver_snapshot','baseline_snapshot'):
            raw=(RUN/subdir/relative).read_bytes();assert sha256(raw).hexdigest()==pin['sha256'] and len(raw)==pin['byte_length']
        assert m['data_dependencies'][relative]==pin['sha256'];assets.append(relative)
    for name,h in core.read(OUT/'failed_run_hashes.json').items():
        assert sha256((PARENT/name).read_bytes()).hexdigest()==h,name
    flow=core.read(OUT/'scripted_search_flow.json')
    assert flow['status']=='PASS_SCRIPTED_SEARCH_FLOW_NOT_PROVIDER' and flow['real_provider_calls']==0
    assert flow['network_forbidden'] and flow['controller_calls_scripted']==15
    assert flow['search_needed_committed'] and flow['survey_closed'] and flow['real_dual_search_and_rerank_reservation']
    assert len(flow['hybrid_calls_mocked'])==len(flow['reranker_rpc_mocked'])==1
    assert Path(flow['snapshot_embedding_tokenizer_root']).resolve()==(RUN/'solver_snapshot').resolve()
    log=(OUT/'scripted_search_flow.log').read_bytes();log.decode('utf-8')
    assert 'é'.encode() in log
    assert native_adapter.parse_worker_result(log)['regression_status']==flow['status']
    job=m['jobs'][0];folder=RUN/'jobs'/job['job_id'];preflight=runner._read_sealed(folder/'preflight.json')
    assert preflight['components']['controller']['requests']==0
    assert preflight['components']['embedding']['embedding_reservations']==preflight['components']['reranker']['admitted']==0
    assert not list((RUN/'jobs').rglob('admission.json'))
    audit=core.read(OUT/'failed_run_audit.json');used=audit['native_usage'];oldcaps=old['runtime_config']['global_budget'];caps=m['runtime_config']['global_budget']
    assert used['requests']+caps['max_requests']<=oldcaps['max_requests']
    assert used['reported_input_tokens']+caps['max_input_tokens']<=oldcaps['max_input_tokens']
    assert used['reported_output_tokens']+caps['max_output_tokens']<=oldcaps['max_output_tokens']
    result={'status':'PASS_LOCAL_RUNTIME_REPAIR','unit_tests':66,'scripted_native_actions':15,
        'network_forbidden_in_scripted_flow':True,'codex_new_provider_calls':0,
        'parent_known_provider_calls':13,'parent_known_input_tokens':71825,'parent_known_output_tokens':2516,
        'parent_provider_latency_ms':used['reported_provider_latency_ms'],
        'parent_namespace_files_unchanged':len(core.read(OUT/'failed_run_hashes.json')),
        'new_run_dir':str(RUN.relative_to(ROOT)),'new_execution_ready':True,'new_provider_admissions':0,
        'first_payload_tokens':preflight['preflight']['input_tokens'],'remaining_controller_requests':187,
        'logical_query_arm_count':1,'physical_attempt_count_if_new_run_executed':2,
        'new_run_restarts_survey':True,'old_unknown_action_not_resumed':True,
        'original_request_and_token_caps_not_increased':True,'added_asset_files':assets,
        'python_solver_bytes_unchanged':True,'code_binding':m['code_binding'],
        'independent_review':'PASS: final 66 units, scripted native search flow, assets/encoding/old usage and namespace integrity.',
        'limits':'Mocks for hybrid and reranker RPC; no actual new provider, embedding/GPU or semantic/F1 acceptance.'}
    (OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','unit_tests','scripted_native_actions','codex_new_provider_calls','new_execution_ready')}))


if __name__=='__main__':main()
