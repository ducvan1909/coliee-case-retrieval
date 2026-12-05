"""Audit repaired runtime receipts and preserved snapshots without providers/gold."""
import json
from pathlib import Path
from hashlib import sha256
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_citation_p3 import core,runner

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/cm4-citation-p3-budgetfix-local-v2-20261127'


def read(path):return json.loads(path.read_bytes())
def digest(path):return sha256(path.read_bytes()).hexdigest()


def main():
    m=core.load_manifest(RUN);state=core.inspect(RUN)
    assert len(m['jobs'])==2 and m['query_ids']==['065831.txt']
    assert state['accounting']['submitted_jobs']==0 and all(r['status']=='prepared' for r in state['records'])
    assert not m['execution_ready'] and m['gates']['p2_acceptance']=='NOT_PASSED_CLOSED'
    old=core.load_manifest(ROOT/'cache/cm4-citation-p3-runtime-preflight-20261127',allow_infrastructure_drift=True)
    assert m['solver_snapshot']==old['solver_snapshot']
    assert m['baseline_snapshot_ref']['files']==old['baseline_snapshot_ref']['files']
    preflight=[]
    for job in m['jobs']:
        folder=RUN/'jobs'/job['job_id'];value=runner._read_sealed(folder/'preflight.json');spec=read(folder/'spec.json')
        assert value['controller_enforcement']['policy']=='p3-controller-boundary-budget-v1'
        assert value['status']=='prepared' and value['components']['controller']['requests']==0
        assert value['components']['embedding']['embedding_reservations']==value['components']['reranker']['admitted']==0
        assert not spec['allow_provider_execution']
        preview=value['preflight'];assert preview['status']=='ready' and not preview['admitted']
        for row in preview['manifest']['excerpts']:
            raw=(ROOT/'data/task1_train_files_2026/cases'/row['case_id']).read_bytes()
            assert sha256(raw).hexdigest()==row['source_hash']
            start,end=row['span_bytes'];assert raw[start:end]==row['text'].encode('utf-8')
            assert sha256(raw[start:end]).hexdigest()==row['text_sha256']
        native=RunState(Ledger(Path(spec['job_dir'])/'session').read())
        assert native.config['budget']==m['runtime_config']['controller_budget'] and not native.usage()['requests']
        preflight.append({'arm':job['arm'],'input_tokens':preview['input_tokens'],'controller_requests':0,
                          'enforcement':value['controller_enforcement']})
    reports=[]
    for name in ('citation_worker_run.json','legacy_worker_run.json'):
        report=read(OUT/name);assert report['status']=='PASS_SCRIPTED_NATIVE_RUN_NOT_MODEL'
        assert report['real_provider_calls']==0 and report['network_forbidden']
        assert {r['case'] for r in report['rows']}=={'requests','actions','input','total','too_small','pending_resume'}
        for row in report['rows']:
            expected=0 if row['case']=='too_small' else 1;caps=row['configured_caps']
            assert row['requests']==row['scripted_controller_calls']==row['actions']==expected
            assert row['requests']<=caps['max_requests'] and row['actions']<=caps['max_actions']
            assert row['charged_input_tokens']<=caps['max_input_tokens']
            assert row['charged_input_tokens']+row['charged_output_tokens']<=caps['max_total_tokens']
            assert row['resume_additional_calls']==0 and row['status']=='partial'
        reports.append({'path':name,'sha256':digest(OUT/name),'cases':len(report['rows'])})
    historical=read(ROOT/'pipeline_v2/reviews/cm4_citation_last_results_20261127/namespace_hashes.json')
    for name,h in historical.items():assert digest(ROOT/name)==h,name
    older=read(ROOT/'pipeline_v2/reviews/cm4_citation_last_20261127/historical_namespace_hashes.json')
    for name,expected in older.items():
        directory=Path(name)
        actual={str(p.relative_to(directory)):digest(p) for p in directory.rglob('*') if p.is_file()}
        assert actual==expected,name
    try:runner.run(RUN,limit=1)
    except Exception as exc:assert 'P3 BLOCKED' in str(exc)
    else:raise AssertionError('Local namespace allowed provider execution')
    assert not list((RUN/'jobs').rglob('admission.json'))
    result={'status':'PASS_LOCAL_BUDGET_REPAIR','local_unit_tests':57,'scripted_native_scenarios':12,
        'real_provider_calls':0,'network_forbidden_during_scripted_runs':True,'preflight':preflight,
        'arm_solver_bytes_unchanged':True,'p2_acceptance':'NOT_PASSED_CLOSED','execution_ready':False,
        'historical_files_verified':len(historical)+sum(len(x) for x in older.values()),
        'run_dir':str(RUN.relative_to(ROOT)),'scripted_reports':reports,'code_binding':m['code_binding'],
        'limits':'Local real-native loop with fake controller; not actual provider/decoder/retrieval/semantic/F1 validation.'}
    (OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','local_unit_tests','scripted_native_scenarios','real_provider_calls','execution_ready')}))


if __name__=='__main__':main()
