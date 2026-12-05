"""Prepare locally; AG deploys/uploads/runs one CPU-only gen272 delta gate."""
import argparse
import json
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime.bundle import prepare_update,digest,read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference
from pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run import client
from pipeline_v2.deployments.modal_cm4_runtime import gen272_rehearsal_service as service

ROOT=Path(__file__).resolve().parents[3]
RUN=ROOT/'cache/cm4-g272-gate'
BUNDLE=ROOT/'cache/cm4-g272-overlay'
AUDIT=ROOT/'pipeline_v2/reviews/cm4_gen272_state_audit_20261130'
BASE=ROOT/'cache/cm4-modal-bundle-20261129-131326/manifest.json'
BASE_SHA='7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
REUSE='5ac3a7ee7e9d0cf687f34730'
CPU_ID='fu-jFvyrwfnzo3v2gMypEmJzj'


def validate_audit():
    audit=read_json(AUDIT/'audit.json');inventory=read_json(AUDIT/'inventory-main.json')
    if (audit['status']!='PASS_GEN272_LEDGER_BINDINGS_AND_REPLAY_NOT_SEMANTIC_OR_DEPLOY_AUTHORIZATION'
            or audit['source']['generation']!=272 or audit['source']['events']!=2053
            or audit['source']['generation_sha256']!=service.GEN or audit['source']['db_sha256']!=service.DB
            or audit['usage']['requests']!=515 or audit['usage']['actions']!=509
            or audit['safe_local_action_boundary']is not True or audit['new_abort_event_needed']is not False
            or inventory['status']!='PASS_LOCAL_GEN272_ALL_FILES_AND_CONVENTIONAL_SEALS'
            or inventory['generation_sha256']!=service.GEN or inventory['source_db_sha256']!=service.DB
            or inventory['files']!=7046 or inventory['bytes']!=2010031338):
        raise ValueError('Completed gen272 inventory/ledger audit required')
    return audit,inventory


def validate_final_trace():
    value=read_json(AUDIT/'audit-final.json')
    if (value.get('status')!='PASS_GEN272_AUDIT_WITH_FINAL_SEALED_TRACE'
            or value.get('parent_audit_sha256')!=digest(AUDIT/'audit.json')
            or value.get('authoritative_DB_actions')!=509 or value.get('final_trace_actions')!=509
            or value.get('final_trace_seq')!=2053 or value.get('consistent_usage_and_counters')is not True):
        raise ValueError('Final sealed trace/DB audit binding differs')
    return value


def prepare():
    if RUN.exists() or BUNDLE.exists():raise ValueError('Fresh gate namespace required; preserve existing plan')
    validate_audit();validate_final_trace()
    prepare_update(ROOT,BASE,BUNDLE,expected_base_sha256=BASE_SHA)
    manifest_hash=digest(BUNDLE/'manifest.json');manifest=read_json(BUNDLE/'manifest.json')
    write_once(BUNDLE/'archive-reference.json',reference(manifest,REUSE))
    items=[{'local_path':str((BUNDLE/name).resolve()),'remote_path':'bundles/'+manifest_hash[:24]+'/'+name,
        'sha256':digest(BUNDLE/name),'bytes':(BUNDLE/name).stat().st_size}
        for name in ('manifest.json','base-manifest.json','overlay.tar','archive-reference.json')]
    plan={'version':'cm4-gen272-cpu-delta-gate-v1','bundle_id':manifest_hash[:24],'manifest_sha256':manifest_hash,
        'bundle':str(BUNDLE.resolve()),'target_run_id':service.RUN,'stage':'delta-gen272-rehearsal',
        'source_run_id':'cpu-pre-effect-20261130-01','source_generation':272,'source_generation_sha256':service.GEN,
        'source_db_sha256':service.DB,'source_events':2053,'source_requests':515,'source_actions':509,
        'audit_sha256':digest(AUDIT/'audit.json'),'inventory_audit_sha256':digest(AUDIT/'inventory-main.json'),
        'final_audit_sha256':digest(AUDIT/'audit-final.json'),
        'upload_items':items,'upload_bytes':sum(v['bytes']for v in items),'archive_reused_from':REUSE,
        'new_model_calls_authorized':0,'new_solver_inputs_authorized':0,'CPU_function_inputs_authorized':1,
        'source_writes_authorized':False,'old_owner_grant_mutations_authorized':False,'local_prepare_provider_calls':0}
    write_once(RUN/'plan.json',plan);return plan


def check():
    plan=read_json(RUN/'plan.json');validate_audit();validate_final_trace()
    if (plan.get('version')!='cm4-gen272-cpu-delta-gate-v1' or plan['stage']!='delta-gen272-rehearsal'
            or plan['target_run_id']!=service.RUN or plan['source_generation_sha256']!=service.GEN
            or plan['source_db_sha256']!=service.DB or plan['source_events']!=2053
            or plan['new_model_calls_authorized']!=0 or plan['new_solver_inputs_authorized']!=0
            or digest(AUDIT/'audit.json')!=plan['audit_sha256']
            or digest(AUDIT/'audit-final.json')!=plan['final_audit_sha256']
            or digest(AUDIT/'inventory-main.json')!=plan['inventory_audit_sha256']):
        raise ValueError('Gate plan source/scope changed')
    manifest_path=Path(plan['bundle'])/'manifest.json';manifest=read_json(manifest_path)
    if digest(manifest_path)!=plan['manifest_sha256'] or plan['bundle_id']!=plan['manifest_sha256'][:24]:
        raise ValueError('Bundle binding changed')
    for name,pin in manifest['code'].items():
        if digest(ROOT/name)!=pin:raise ValueError('Code changed after prepare: '+name)
    for item in plan['upload_items']:
        path=Path(item['local_path'])
        if path.stat().st_size!=item['bytes'] or digest(path)!=item['sha256']:raise ValueError('Upload changed')
    return plan


def upload():
    plan=check();modal=client();volume=modal.Volume.from_name('coliee-cm4-runtime-input-v1',environment_name='main')
    for index,item in enumerate(plan['upload_items'],1):
        receipt=RUN/f'upload-result-{index:03d}.json';admission=RUN/f'upload-admission-{index:03d}.json'
        if receipt.exists():
            if read_json(receipt)['item']!=item:raise ValueError('Foreign upload receipt')
            continue
        if admission.exists():raise RuntimeError('Uncertain prior upload; inspect, never overwrite')
        write_once(admission,{'item':item,'new_model_calls':0});start=perf_counter()
        try:
            with volume.batch_upload(force=False)as batch:batch.put_file(item['local_path'],'/'+item['remote_path'])
        except BaseException as exc:
            write_once(RUN/f'upload-failure-{index:03d}.json',{'error_type':type(exc).__name__,'item':item});raise
        write_once(receipt,{'item':item,'elapsed_seconds':perf_counter()-start,'new_model_calls':0})
    return {'status':'UPLOADED_CPU_GATE_FOUR_FILES_NO_INFERENCE','files':len(plan['upload_items']),
        'upload_bytes':plan['upload_bytes'],'base_tar_upload_bytes':0,'new_model_calls':0}


def submit():
    plan=check()
    if (RUN/'admission.json').exists():raise RuntimeError('Gate already admitted; collect same call, never resend')
    for index,item in enumerate(plan['upload_items'],1):
        if read_json(RUN/f'upload-result-{index:03d}.json')['item']!=item:raise RuntimeError('Uploads incomplete')
    modal=client();owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    service.validate_source_terminal(modal.FunctionCall.from_id('fc-01M8NZKJ9X62A5AVXFSWJPQEBH').get_call_graph())
    old_owner=owners.get('global-cpu-owner');service.validate_old_owner(old_owner)
    if owners.get(service.GATE_KEY)is not None:raise RuntimeError('Per-source gate grant already held; inspect')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if function.object_id!=CPU_ID:raise RuntimeError('CPU endpoint changed')
    stats=function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:raise RuntimeError('CPU must be idle')
    write_once(RUN/'admission.json',{'bundle_id':plan['bundle_id'],'run_id':service.RUN,'stage':plan['stage'],
        'source_generation_sha256':service.GEN,'old_global_owner':old_owner,'new_model_calls_authorized':0,
        'new_solver_inputs_authorized':0,'CPU_function_inputs_authorized':1,'spawn_outcome':'unknown_until_call_id_saved'})
    call=function.spawn(plan['bundle_id'],service.RUN,plan['stage'])
    value={'call_id':call.object_id,'run_id':service.RUN,'bundle_id':plan['bundle_id'],'stage':plan['stage']}
    write_once(RUN/'submission.json',value);return value


def validate_gate_result(value,plan):
    if not isinstance(value,dict):raise ValueError('CPU gate returned an unexpected result')
    required={'status':service.STATUS,'bundle_id':plan['bundle_id'],'run_id':service.RUN,
        'stage':service.STAGE,'source_generation_sha256':service.GEN,'source_db_sha256':service.DB,'events':2053,
        'raw_rows_exact':True,'state_projection_exact':True,'source_and_old_owners_unchanged':True,
        'grant_key':service.GATE_KEY,'grant_retained':True,'new_model_calls':0,'new_solver_function_inputs':0,
        'CPU_function_inputs':1}
    if any(value.get(k)!=expected or type(value.get(k))is not type(expected)for k,expected in required.items()):
        raise ValueError('CPU gate result binding/scope differs')
    checkpoints=value.get('checkpoints');usage=value.get('usage',{})
    if (not isinstance(checkpoints,list) or len(checkpoints)!=4 or not isinstance(usage,dict)
            or any(not isinstance(row,dict) or not isinstance(row.get('metrics'),dict)for row in checkpoints)
            or any(type(row['metrics'].get(key))is not int for row in checkpoints[1:]
                for key in ('sqlite_backup_bytes','tail_rows'))
            or any(row.get('metrics',{}).get('sqlite_backup_bytes')!=0 for row in checkpoints[1:])
            or sum(row.get('metrics',{}).get('tail_rows',-999)for row in checkpoints[1:])!=7
            or usage.get('requests')!=515 or usage.get('actions')!=509
            or usage.get('charged_input_tokens')!=2296777 or usage.get('charged_output_tokens')!=52664
            or usage.get('reported_input_tokens')!=2294452 or usage.get('reported_output_tokens')!=51640):
        raise ValueError('CPU gate result counters/normal-barrier delta differs')
    return value


def record_gate_validation(result,plan):
    try:
        validate_gate_result(result['result'],plan)
        sub=read_json(RUN/'submission.json')
        if (sub['bundle_id']!=plan['bundle_id'] or sub['run_id']!=service.RUN or sub['stage']!=service.STAGE
                or result['receipt']['call_id']!=sub['call_id'] or result['receipt']['request_id']!=service.RUN):
            raise ValueError('CPU gate receipt/call binding differs')
    except (ValueError,KeyError,TypeError,AttributeError,OSError)as exc:
        path=RUN/'gate-validation-failure.json'
        if not path.exists():write_once(path,{'status':'INVALID_CPU_GATE_RESULT_PRESERVED','error_type':type(exc).__name__,
            'result_sha256':digest(RUN/'result.json'),'resend_authorized':False,'new_model_calls_authorized':0})
        raise ValueError('CPU gate result invalid; preserve raw result, do not resend')from exc
    path=RUN/'gate-validation.json'
    value={'status':'PASS_GEN272_CPU_GATE_RESULT_BINDING','result_sha256':digest(RUN/'result.json'),
        'source_generation_sha256':service.GEN,'bundle_id':plan['bundle_id'],'new_model_calls':0,
        'solver_execution_authorized':False}
    if path.exists():
        if read_json(path)!=value:raise ValueError('Existing gate validation differs')
    else:write_once(path,value)
    return result


def collect():
    plan=check()
    if (RUN/'result.json').exists():return record_gate_validation(read_json(RUN/'result.json'),plan)
    sub=read_json(RUN/'submission.json')
    if any(sub[k]!=plan[k]for k in ('bundle_id','stage')) or sub['run_id']!=service.RUN:raise ValueError('Foreign gate call')
    modal=client()
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    receipt={'call_id':sub['call_id'],'request_id':service.RUN}
    try:value=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(sub['call_id']),receipt,component='gen272_cpu_delta_gate')
    except BaseException as exc:
        index=len(list(RUN.glob('collect-failure-*.json')))+1
        write_once(RUN/f'collect-failure-{index:03d}.json',{'error_type':type(exc).__name__,'receipt':receipt,'resend_authorized':False});raise
    result={'receipt':receipt,'result':value};write_once(RUN/'result.json',result)
    return record_gate_validation(result,plan)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','inspect','upload','submit','collect']);args=parser.parse_args()
    print(json.dumps(check()if args.command=='inspect'else globals()[args.command](),ensure_ascii=False,indent=2))
