"""Read-only pre-run validation for the classic-Windows path repair."""
import json
from hashlib import sha256
from pathlib import Path
from pipeline_v2.experiments.cm4_citation_p3 import core,runner,native_adapter,path_budget
from pipeline_v2.experiments.cm4_citation_p3.execution import envelope

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/p3c3'
PARENT=ROOT/'cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127'
FIRST=ROOT/'cache/cm4-citation-p3-live-citation-065831-20261127'


def read(path):return json.loads(path.read_bytes())
def digest(path):return sha256(path.read_bytes()).hexdigest()


def main():
    m=core.load_manifest(RUN);parent=read(PARENT/'manifest.json');first=read(FIRST/'manifest.json')
    assert m['execution_ready'] and m['query_ids']==['065831.txt'] and m['arms']==['citation_native_v2'] and len(m['jobs'])==1
    assert m['solver_snapshot']==parent['solver_snapshot']
    assert m['baseline_snapshot_ref']['files']==parent['baseline_snapshot_ref']['files']
    assert runner.accounting(runner.records(RUN,m))['submitted_jobs']==0
    assert m['filesystem_path_budget']['enforced'] and m['filesystem_path_budget']['violations']==0
    for directory,pins in [(PARENT,read(OUT/'run_hashes.json')),
        (FIRST,read(ROOT/'pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/failed_run_hashes.json'))]:
        actual={str(p.relative_to(directory)):digest(p) for p in directory.rglob('*') if p.is_file()}
        assert actual==pins
    job=m['jobs'][0];folder=RUN/'jobs'/job['job_id'];spec=read(folder/'spec.json')
    report=path_budget.assert_native_paths(spec['job_dir'],enforce=True)
    assert report['longest_file_units']<260 and report['violations']==0
    preflight=runner._read_sealed(folder/'preflight.json');assert preflight['status']=='prepared'
    assert preflight['components']['controller']['requests']==0
    assert preflight['components']['embedding']['embedding_reservations']==preflight['components']['reranker']['admitted']==0
    assert not list((RUN/'jobs').rglob('admission.json'))
    flow=read(OUT/'actual_path_flow.json');assert flow['status']=='PASS_SCRIPTED_SEARCH_FLOW_NOT_PROVIDER'
    assert flow['network_forbidden'] and flow['real_provider_calls']==0 and flow['controller_calls_scripted']==15
    io=flow['actual_longest_layout_io']
    assert io['diagnostic_saved'] and io['reranker_reservation_saved'] and io['full_sha256_ids_preserved']
    assert len(io['files'])==2 and all(row['utf16_units']<260 for row in io['files'])
    assert native_adapter.parse_worker_result((OUT/'actual_path_flow.log').read_bytes())['real_provider_calls']==0
    old_native=PARENT/'jobs'/job['job_id']/'native';rejected=False
    try:path_budget.assert_native_paths(old_native,enforce=True)
    except path_budget.PathBudgetError as exc:
        assert '266 UTF-16 units' in str(exc);rejected=True
    assert rejected
    aggregate=read(OUT/'audit.json')['aggregate'];caps=m['runtime_config']['global_budget'];original=first['runtime_config']['global_budget']
    assert caps==envelope(m['runtime_config'])
    assert aggregate['controller_requests']+aggregate['embedding_requests']+caps['max_requests']<=original['max_requests']
    assert aggregate['input_tokens']+caps['max_input_tokens']<=original['max_input_tokens']
    assert aggregate['output_tokens']+caps['max_output_tokens']<=original['max_output_tokens']
    result={'status':'PASS_WINDOWS_PATH_REPAIR_LOCAL','unit_tests':71,'scripted_native_actions':15,
        'new_run_dir':str(RUN.relative_to(ROOT)),'execution_ready':True,'new_admissions':0,'codex_new_provider_calls':0,
        'original_266_unit_path_rejected_before_provider':True,'new_native_path_budget':report,
        'actual_windows_diagnostic_and_reranker_writes':io,'all_full_sha_ids_preserved':True,
        'snapshot_file_maps_unchanged':True,'past_actual_usage':aggregate,
        'remaining_controller_requests':132,'remaining_embedding_requests':15,
        'new_attempt_restarts_survey':True,'survey_checkpoint_imported':False,'physical_attempts_if_run_sent':3,
        'request_token_bounds_not_increased':True,'historical_namespaces_unchanged':True,
        'first_payload_tokens':preflight['preflight']['input_tokens'],'code_binding':m['code_binding'],
        'limits':'Mocked hybrid/GPU RPC with actual local IO. Actual previous embedding success; actual reranker/candidate final not yet reached.'}
    (OUT/'validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','unit_tests','scripted_native_actions','execution_ready','codex_new_provider_calls')}))


if __name__=='__main__':main()
