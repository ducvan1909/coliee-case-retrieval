"""Audit already-local cutover receipts, without contacting Modal."""
from hashlib import sha256
import json
from pathlib import Path

from .export_checkpoint import SOURCE


def audit(root=Path('.')):
    root=Path(root);directory=root/'cache/cm4-account-cutover-20261130'
    inputs={}
    def read(path):
        raw=path.read_bytes();inputs[path.relative_to(root).as_posix()]=sha256(raw).hexdigest()
        return json.loads(raw)
    outer=read(directory/'result.json');envelope=outer['result'];result=envelope['result']
    submission=read(directory/'submission.json');plan=read(directory/'plan.json')
    terminal=read(root/'cache/cm4-account-source-terminal-20261130.json')
    uploads=[read(directory/f'upload-result-{i:02d}.json')for i in range(1,12)]
    complete=read(directory/'upload-complete.json')
    assert outer['receipt']['call_id']==SOURCE.cpu_call_id
    assert submission['call_id']==SOURCE.cpu_call_id
    assert envelope['run_id']==SOURCE.run_id and envelope['bundle_id']==SOURCE.bundle_sha256[:24]
    assert plan['manifest_sha256']==SOURCE.bundle_sha256
    assert envelope['stage']=='migrate-account'and envelope['target_workspace']==SOURCE.workspace
    migration=result['account_migration'];baseline=result['controller_baseline'];controller=result['components']['controller']
    fresh=result['new_controller'];caps=result['controller_enforcement']['caps'];cache=result['cache']
    assert migration['imported_event_count']==1583 and migration['accepted_local_action_executed']is True
    assert migration['receipt_reconciliation_added']is False and envelope['allowance_reset']is False
    assert (baseline['requests'],baseline['actions'])==(398,393)
    assert (controller['requests'],controller['actions'],controller['unknown_receipts'])==(426,420,1)
    assert fresh['requests']==controller['requests']-baseline['requests']==28
    assert fresh['actions']==controller['actions']-baseline['actions']==27
    for field in ('reported_input_tokens','reported_output_tokens','reported_provider_latency_ms'):
        assert abs(fresh[field]-(controller[field]-baseline[field]))<1e-6
    assert controller['charged_input_tokens']-controller['reported_input_tokens']==2325
    assert controller['charged_output_tokens']-controller['reported_output_tokens']==1024
    assert result['status']=='unknown'and result['safe_to_resume']is False and result['whole_case_complete']is False
    assert result['error']is None and result['prediction']==['004268.txt']
    assert result['components']['embedding']['model_requests']==0 and result['components']['reranker']['admitted']==0
    remaining={'controller_requests':caps['max_requests']-controller['requests'],
        'controller_actions':caps['max_actions']-controller['actions'],
        'controller_input_tokens':caps['max_input_tokens']-controller['charged_input_tokens'],
        'controller_total_tokens':caps['max_total_tokens']-controller['charged_input_tokens']-controller['charged_output_tokens']}
    assert list(remaining.values())==[903,904,8907924,10111228]
    assert [(v['consumed_from_matching_native_receipts'],v['materialized_not_yet_consumed'])for v in cache['reconciliation']]==[(2,2),(8,8)]
    assert cache['cache_reads']==1 and cache['ready_items']==10 and cache['blocked_items']==1
    prior=result['campaign_prior'];floor=result['campaign_known_cost_floor']
    assert floor['input_tokens']==prior['known_input_tokens']+fresh['reported_input_tokens']==2840156
    assert floor['output_tokens']==prior['known_output_tokens']+fresh['reported_output_tokens']==58592
    assert all(v['new_provider_calls']==0 for v in uploads)
    assert sum(v['item']['bytes']for v in uploads)==complete['new_upload_bytes_this_invocation']==18081167625
    assert terminal['status']=='SOURCE_INPUT_TERMINAL_AND_CHECKPOINT_PINNED'
    assert terminal['input_statuses'][0]['status']=='FAILURE'and terminal['old_owner_and_grants_retained']is True
    return {'status':'PASS_LOCAL_CUTOVER_RESULT_AUDIT_NOT_FULL_GEN88_REPLAY','input_sha256':inputs,
        'json_pointer_evidence':{'migration':'/result/result/account_migration',
            'controller':'/result/result/components/controller','new_controller':'/result/result/new_controller',
            'cache':'/result/result/cache','cost':'/result/result/campaign_known_cost_floor'},
        'cpu_call_id':SOURCE.cpu_call_id,'target_run_id':SOURCE.run_id,
        'migration_imported_events':1583,'new_requests':28,'new_committed_actions':27,'new_unknown_receipts':1,
        'new_known_cost_floor':result['new_known_cost_floor'],'campaign_known_cost_floor':floor,
        'remaining_controller':remaining,'helpers_new':0,'cache_ready':10,'cache_blocked':1,
        'prediction':result['prediction'],'safe_to_resume':False,'whole_case_complete':False,
        'gen88_full_checkpoint_locally_verified':False,'unknown_submission_root_cause':'not established',
        'reported_last_request_not_yet_verified_from_journal':{'expected_input_tokens':2325,'output_token_cap':1024},
        'new_codex_provider_calls':0,'source_mutated':False,'resend_authorized':False}


if __name__=='__main__':print(json.dumps(audit(),ensure_ascii=False,indent=2))
