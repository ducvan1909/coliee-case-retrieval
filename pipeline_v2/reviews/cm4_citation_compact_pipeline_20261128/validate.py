"""Read-only pre-first-run compact continuation verification; never calls providers."""
from hashlib import sha256
import json
from pathlib import Path
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_citation_p3 import core,continuation,execution
from pipeline_v2.experiments.cm4_citation_p3.runner import _read_sealed

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/c3c2'
def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()
def inventory(p):return {str(f.relative_to(p)):digest(f) for f in p.rglob('*') if f.is_file()}

def main():
    m=core.load_manifest(RUN);parent=read(ROOT/'cache/c3c1/manifest.json')
    assert m['execution_ready'] and m['query_ids']==['065831.txt'] and m['arms']==['citation_native_v2'] and len(m['jobs'])==1
    folder=RUN/'jobs'/m['jobs'][0]['job_id'];spec=read(folder/'spec.json');native=Path(spec['job_dir'])
    c=spec['continuation'];assert c['profile']=='c3c1-known-length69-compact' and c['inherited_count']==69 and c['event_count']==267
    continuation.verify_pins(c['parent_pins']);continuation.validate_child_inherited_artifacts(spec)
    assert not (folder/'admission.json').exists() and not (folder/'result.json').exists()
    events=Ledger(native/'session').read();state=RunState(events);seed=read(folder/'seed_events.json')
    assert len(events)==267 and events[1:]==seed[1:]
    assert state.usage()['requests']==69 and state.usage()['actions']==64
    assert not state.final and not state.in_flight and not state.pending_action and not state.active_action
    assert state.last_receipt['request_id']==c['failed_request_id'] and state.last_receipt['error']=='modal_incomplete_generation'
    assert state.last_receipt['action'] is None and state.last_receipt['raw_model_reply'] is None
    for name in ('seed_started.json','seed_complete.json'):continuation.read_sealed(native/name)
    pre=_read_sealed(folder/'preflight.json');assert pre['status']=='prepared' and pre['error'] is None
    assert pre['preflight']['status']=='ready' and pre['preflight']['input_tokens']==6717 and pre['preflight']['admitted'] is False
    assert pre['cost']==execution._known_cost_floor(pre)=={'input_tokens':0,'output_tokens':0,'latency_ms':0}
    assert pre['components']['controller']['requests']==pre['components']['embedding']['model_requests']==pre['components']['reranker']['admitted']==0
    assert pre['cumulative_native_components']['controller']['requests']==69
    assert pre['cumulative_native_cost']==c['inherited_cost']
    assert pre['coverage']['source_survey']['coverage']['assessed_bytes']==21403
    assert pre['coverage']['citation_review']['citation_decisions']==5 and pre['prediction']==['004268.txt']
    assert pre['coverage']['native']['queries']==1 and pre['coverage']['native']['query_candidate_pairs']==9
    context=next(e['cm_context'] for e in reversed(events) if e.get('cm_context'))
    assert context['candidate_id']=='047054.txt' and sum(map(len,context['candidate_conclusions'].values()))==5
    cfg=m['runtime_config'];assert cfg['controller_budget']['max_requests']==60
    assert cfg['embedding_budget']['max_requests']==14 and cfg['reranker_budget']['max_requests']==7
    assert cfg['global_budget']==execution.envelope(cfg)==m['budget_policy']==m['settings']['budget_policy']
    assert cfg==m['settings']['runtime_config'] and spec['controller_budget']==continuation.COMPACT_CONTROLLER
    assert spec['expected_structured_outputs_policy']==continuation.COMPACT_POLICY
    canary=continuation.validate_compact_canary(ROOT/'cache/cjson2')
    assert spec['options']['controller_function_id']==canary['controller_function_id']
    external=c['external_accounting'];assert external['unknown_cjson1']['provider_usage'] is None and external['unknown_cjson1']['reservation_requests']==1
    original=external['original_caps'];glob=cfg['global_budget']
    assert 140+2+1+glob['max_requests']<=original['max_requests']
    assert 779428+6717+glob['max_input_tokens']<=original['max_input_tokens']
    assert 28775+1024+glob['max_output_tokens']<=original['max_output_tokens']
    assert glob=={'max_jobs':1,'max_requests':81,'max_input_tokens':19728432,'max_output_tokens':61440}
    diff=[name for name,h in m['solver_snapshot'].items() if h!=parent['solver_snapshot'].get(name)]
    assert diff==['pipeline_v2/deployments/modal_qwen36_27b/app.py']
    assert m['baseline_snapshot_ref']['files']==parent['baseline_snapshot_ref']['files']
    parent_raw=Path(read(ROOT/'cache/c3c1/jobs'/m['jobs'][0]['job_id']/'spec.json')['job_dir'])/'raw_requests'
    for p in parent_raw.rglob('*'):
        if p.is_file():assert digest(p)==digest(native/'raw_requests'/p.relative_to(parent_raw))
    expected_raw={name for name in c['inherited_artifacts'] if name.startswith('raw_requests/')}
    actual_raw={p.relative_to(native).as_posix() for p in (native/'raw_requests').rglob('*') if p.is_file()}
    assert actual_raw==expected_raw
    for directory,review in [('cache/p3c3','cm4_citation_p3_actual_20261128'),('cache/t68p1','cm4_citation_t68_probe_actual_20261128'),('cache/c3c1','cm4_citation_continuation_actual_20261128'),('cache/cjson2','cm4_citation_compact_actual_20261128')]:
        assert inventory(ROOT/directory)==read(ROOT/'pipeline_v2/reviews'/review/'run_hashes.json')
    value={'status':'PASS_COMPACT_PIPELINE_PRE_FIRST_RUN','execution_ready':True,'new_provider_calls':0,
        'new_admissions':0,'inherited_requests':69,'inherited_actions':64,'inherited_decisions':5,'survey_bytes':21403,
        'first_candidate':'047054.txt','first_payload_tokens':6717,'expected_policy':spec['expected_structured_outputs_policy'],
        'incremental_caps':cfg,'combined_controller_caps':spec['controller_budget'],'fresh_cost':pre['cost'],
        'external_unknown_cost_retained':True,'request_token_bounds_include_unknown_reservation':True,
        'new_frozen_diff':diff,'baseline_unchanged':True,'histories_unchanged':True,'code_binding':m['code_binding'],
        'path_budget':m['filesystem_path_budget'],'limits':'Preflight only. Canary validated one actual response; this continuation has no actual provider generation or semantic/full-case acceptance.'}
    (OUT/'validation.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:value[k] for k in ('status','execution_ready','new_provider_calls','first_candidate','first_payload_tokens')}))

if __name__=='__main__':main()
