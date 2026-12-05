"""Read-only validation of the prepared actual continuation, before first submission."""
from hashlib import sha256
import json
from pathlib import Path
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_citation_p3 import core,continuation,budget_continuation
from pipeline_v2.experiments.cm4_citation_p3.runner import _read_sealed

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    run=ROOT/'cache/c3full';parent=ROOT/'cache/c3c2';m=core.load_manifest(run)
    p=core.load_manifest(parent,allow_infrastructure_drift=True)
    assert m['execution_ready'] and m['query_ids']==['065831.txt'] and m['arms']==['citation_native_v2']
    assert m['solver_snapshot']==p['solver_snapshot']
    assert m['baseline_snapshot_ref']['files']==p['baseline_snapshot_ref']['files']
    folder=run/'jobs'/m['jobs'][0]['job_id'];spec=core.read(folder/'spec.json');native=Path(spec['job_dir'])
    assert not (folder/'admission.json').exists()and not (folder/'result.json').exists()
    c=spec['continuation'];assert c['profile']==budget_continuation.PROFILE and c['authorization_kind']=='budget_grant'
    assert c['inherited_count']==129 and c['event_count']==507 and not c['snapshot_changes']
    assert 'failed_request_id'not in c and not c['probe_action_imported']
    continuation.verify_pins(c['parent_pins']);continuation.validate_child_inherited_artifacts(spec)
    grant=continuation.read_sealed(Path(c['budget_grant']['copied_path']))
    assert grant==budget_continuation.load_allowance(OUT/'allowance.json')
    assert c['budget_grant']['automatic_recursive_fork']is False
    for key,caps in budget_continuation.APPROVED_INCREMENTAL.items():assert m['runtime_config'][key]==caps
    assert spec['controller_budget']=={'max_requests':1329,'max_actions':1324,'max_input_tokens':10827749,
        'max_payload_tokens':8500,'max_output_tokens':1024,'max_total_tokens':12076464,'max_retries':0}
    assert spec['settings']['embedding_budget']=={'max_requests':36,'max_input_tokens':262483}
    assert spec['reranker_budget']=={'max_requests':36,'max_reserved_tokens':80748544}
    assert m['runtime_config']['global_budget']=={'max_jobs':1,'max_requests':1264,
        'max_input_tokens':89105344,'max_output_tokens':1228800}
    events=Ledger(native/'session').read();seed=core.read(folder/'seed_events.json');state=RunState(events)
    assert len(events)==507 and events[1:]==seed[1:] and events[-1]['kind']=='action_result'
    assert not state.final and not state.in_flight and not state.pending_action and not state.active_action
    assert state.last_receipt['status']=='success'
    assert state.usage()['requests']==129 and state.usage()['actions']==124
    pre=_read_sealed(folder/'preflight.json')
    assert pre['status']=='prepared'and pre['error']is None and pre['preflight']['status']=='ready'
    assert pre['cost']=={'input_tokens':0,'output_tokens':0,'latency_ms':0}
    assert pre['components']['controller']['requests']==pre['components']['embedding']['model_requests']==pre['components']['reranker']['admitted']==0
    assert pre['coverage']['citation_review']['citation_decisions']==31
    assert pre['coverage']['source_survey']['coverage']['assessed_bytes']==21403
    assert pre['coverage']['native']['queries']==4 and pre['coverage']['native']['query_candidate_pairs']==39
    assert pre['prediction']==['004268.txt']
    prior=c['external_accounting'];assert prior['unknown_cjson1_usage']is None and prior['unknown_cjson1_reservation_retained']==1
    assert prior['prior_campaign']['charged_controller_slots']==200
    assert spec['expected_structured_outputs_policy']==continuation.COMPACT_POLICY
    value={'status':'PASS_COMPLETION_PRE_FIRST_RUN','execution_ready':True,'provider_calls':0,
        'fresh_requests':0,'fresh_cost':pre['cost'],'inherited_requests':129,'inherited_actions':124,
        'seed_events':507,'decisions':31,'survey_bytes':21403,'queries':4,'query_candidate_pairs':39,
        'first_payload_tokens':pre['preflight']['input_tokens'],'incremental_caps':m['runtime_config'],
        'identical_solver_and_baseline_snapshots':True,'unknown_prior_usage_retained':True,
        'code_binding':m['code_binding'],'parent_inventory_verified':True,'raw_provenance_preserved':True,
        'filesystem_path_budget':m['filesystem_path_budget'],
        'limits':'Local preflight only; no actual child generation, semantic accuracy or whole-case completion claim.'}
    (OUT/'validation.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:value[k]for k in ('status','execution_ready','provider_calls','first_payload_tokens')}))


if __name__=='__main__':main()
