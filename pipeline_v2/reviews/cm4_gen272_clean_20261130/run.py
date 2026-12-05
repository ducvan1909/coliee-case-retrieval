"""Prepare locally, AG continues the case from audited gen272 with delta."""
import argparse
import json
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime import clean_boundary as clean
from pipeline_v2.experiments.cm4_modal_runtime.bundle import prepare_update,digest,read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference
from pipeline_v2.deployments.modal_cm4_runtime import clean_boundary_service as service
from pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run import client

ROOT=Path(__file__).resolve().parents[3]
RUN=ROOT/'cache/g272c'
BUNDLE=ROOT/'cache/g272co'
ENVELOPE=ROOT/'cache/g272'
EVIDENCE=ROOT/'cache/g272e'
BASE=ROOT/'cache/cm4-modal-bundle-20261129-131326/manifest.json'
BASE_SHA='7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
REUSE='5ac3a7ee7e9d0cf687f34730'
CONFIG='cm4-clean-gen272-20261130-01.json'


def prepare():
    if RUN.exists() or BUNDLE.exists():raise ValueError('Fresh successor namespace required')
    proof=clean.inspect_source(ROOT,ENVELOPE,EVIDENCE);contract=clean.source_contract_from(proof)
    if read_json(EVIDENCE/'contract.json')!=contract:raise ValueError('Prepared source contract changed')
    prepare_update(ROOT,BASE,BUNDLE,expected_base_sha256=BASE_SHA)
    mh=digest(BUNDLE/'manifest.json');manifest=read_json(BUNDLE/'manifest.json')
    write_once(BUNDLE/'archive-reference.json',reference(manifest,REUSE))
    relative='clean-boundary-evidence/'+contract['source_proof_sha256']
    config={'version':service.VERSION,'manifest_sha256':mh,'target_run_id':service.TARGET,
        'source_contract':contract,'evidence_relative':relative,'allow_provider_execution':True,
        'max_new_controller_calls':814,'allow_materialization':True,'fresh_case_restart_authorized':False}
    service.validate_config(config,mh,service.TARGET);write_once(RUN/'launch.json',config)
    items=[]
    def item(path,remote):
        items.append({'local_path':str(path.resolve()),'remote_path':remote,'sha256':digest(path),'bytes':path.stat().st_size})
    for name in ('manifest.json','base-manifest.json','overlay.tar','archive-reference.json'):item(BUNDLE/name,'bundles/'+mh[:24]+'/'+name)
    for name in clean.EVIDENCE_NAMES:item(EVIDENCE/name,relative+'/'+name)
    item(RUN/'launch.json','specs/'+CONFIG)
    plan={'version':service.VERSION,'manifest_sha256':mh,'bundle_id':mh[:24],'bundle':str(BUNDLE.resolve()),
        'target_run_id':service.TARGET,'stage':service.STAGE,'config_relative':CONFIG,'config_sha256':digest(RUN/'launch.json'),
        'source_contract':contract,'upload_items':items,'upload_bytes':sum(x['bytes']for x in items),
        'archive_reused_from':REUSE,'allowed_controller_requests':814,'allowed_embedding_requests':7,
        'allowed_reranker_requests':8,'materialized_cache_ready':5,'local_prepare_provider_calls':0,
        'state_reset_authorized':False,'gate_result_sha256':clean.GATE_RESULT,'source_state_reused_from_volume':clean.source.SOURCE_RUN}
    write_once(RUN/'plan.json',plan);return plan


def check():
    plan=read_json(RUN/'plan.json');config=read_json(RUN/'launch.json')
    if (plan.get('version')!=service.VERSION or plan['target_run_id']!=service.TARGET or plan['stage']!=service.STAGE
            or plan['config_relative']!=CONFIG or plan['allowed_controller_requests']!=814
            or plan['allowed_embedding_requests']!=7 or plan['allowed_reranker_requests']!=8
            or plan['state_reset_authorized']is not False or plan['gate_result_sha256']!=clean.GATE_RESULT
            or plan['source_contract']!=config['source_contract']or digest(RUN/'launch.json')!=plan['config_sha256']):
        raise ValueError('Successor launch scope/binding changed')
    manifest_path=Path(plan['bundle'])/'manifest.json';manifest=read_json(manifest_path)
    if digest(manifest_path)!=plan['manifest_sha256']or plan['bundle_id']!=plan['manifest_sha256'][:24]:raise ValueError('Bundle changed')
    service.validate_config(config,plan['manifest_sha256'],service.TARGET)
    clean.verify_gate(ROOT,EVIDENCE)
    for name,pin in manifest['code'].items():
        if digest(ROOT/name)!=pin:raise ValueError('Code changed after prepare: '+name)
    for item in plan['upload_items']:
        path=Path(item['local_path'])
        if path.stat().st_size!=item['bytes']or digest(path)!=item['sha256']:raise ValueError('Prepared upload changed')
    return plan,config


def upload():
    plan,_=check();modal=client();volume=modal.Volume.from_name('coliee-cm4-runtime-input-v1',environment_name='main')
    for index,item in enumerate(plan['upload_items'],1):
        receipt=RUN/f'upload-result-{index:03d}.json';admission=RUN/f'upload-admission-{index:03d}.json'
        if receipt.exists():
            if read_json(receipt)['item']!=item:raise ValueError('Foreign upload receipt')
            continue
        if admission.exists():raise RuntimeError('Prior upload uncertain; preserve and inspect')
        write_once(admission,{'item':item,'new_model_calls':0});start=perf_counter()
        try:
            with volume.batch_upload(force=False)as batch:batch.put_file(item['local_path'],'/'+item['remote_path'])
        except BaseException as exc:
            write_once(RUN/f'upload-failure-{index:03d}.json',{'error_type':type(exc).__name__,'item':item});raise
        write_once(receipt,{'item':item,'elapsed_seconds':perf_counter()-start,'new_model_calls':0})
    return {'status':'UPLOADED_CLEAN_GEN272_CODE_AND_EVIDENCE','files':len(plan['upload_items']),
        'upload_bytes':plan['upload_bytes'],'base_tar_upload_bytes':0,'source_checkpoint_upload_bytes':0,'new_model_calls':0}


def submit():
    plan,config=check()
    if (RUN/'admission.json').exists():raise RuntimeError('Already admitted; collect same call, never resend')
    for index,item in enumerate(plan['upload_items'],1):
        if read_json(RUN/f'upload-result-{index:03d}.json')['item']!=item:raise ValueError('Uploads incomplete')
    modal=client();owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    clean.source.validate_source_terminal(modal.FunctionCall.from_id(clean.source.SOURCE_CALL).get_call_graph())
    service.verify_owners(owners,config['source_contract'])
    if owners.get(service.GRANT_KEY)is not None:raise RuntimeError('Source successor already granted; inspect same call')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if function.object_id!='fu-jFvyrwfnzo3v2gMypEmJzj':raise RuntimeError('CPU function ID changed')
    stats=function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:raise RuntimeError('CPU must be idle')
    # Refuse a moved source before creating local admission, then service checks again.
    from pipeline_v2.reviews.cm4_account_submission_unknown_20261130.export_checkpoint import _source_metadata
    from pipeline_v2.reviews.cm4_gen272_stopped_20261130.collect_checkpoint import SOURCE
    _source_metadata(modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main'),SOURCE)
    write_once(RUN/'admission.json',{'bundle_id':plan['bundle_id'],'run_id':service.TARGET,'stage':service.STAGE,
        'config_sha256':plan['config_sha256'],'source_generation_sha256':clean.source.GEN,
        'max_new_controller_calls':814,'allowance_reset':False,'spawn_outcome':'unknown_until_call_id_saved'})
    call=function.spawn(plan['bundle_id'],service.TARGET,service.STAGE,plan['config_relative'])
    value={'call_id':call.object_id,'run_id':service.TARGET,'bundle_id':plan['bundle_id'],'stage':service.STAGE}
    write_once(RUN/'submission.json',value);return value


def validate_result(value,plan):
    if (not isinstance(value,dict)or value.get('bundle_id')!=plan['bundle_id']or value.get('run_id')!=service.TARGET
            or value.get('stage')!=service.STAGE or value.get('allowance_reset')is not False or not isinstance(value.get('result'),dict)):
        raise ValueError('Foreign successor result')
    result=value['result']
    if result.get('status')not in ('complete','partial','unknown','failure'):raise ValueError('Invalid terminal result status')
    if result.get('status')=='complete'and result.get('whole_case_complete')is not True:raise ValueError('Completion without whole case proof')
    part=result.get('clean_boundary')
    if part is not None and(part.get('source_checkpoint_sha256')!=clean.source.GEN or part.get('imported_event_count')!=2053
            or part.get('new_abort_event_added')is not False or part.get('last_action_redispatched')is not False):
        raise ValueError('Wrong imported source result')
    # Early failures can lack counters/seed info; preserve them as failures, never claim complete.
    if result['status']=='complete'and part is None:raise ValueError('Completion missing source import binding')
    return value


def collect():
    plan,_=check()
    if (RUN/'result.json').exists():
        value=read_json(RUN/'result.json');sub=read_json(RUN/'submission.json')
        if (sub['bundle_id']!=plan['bundle_id']or sub['run_id']!=service.TARGET or sub['stage']!=service.STAGE
                or value['receipt']['call_id']!=sub['call_id']or value['receipt']['request_id']!=service.TARGET):
            raise ValueError('Cached successor receipt/call differs; preserve and inspect')
        validate_result(value['result'],plan);return value
    sub=read_json(RUN/'submission.json')
    if sub['bundle_id']!=plan['bundle_id']or sub['run_id']!=service.TARGET or sub['stage']!=service.STAGE:raise ValueError('Foreign call')
    modal=client()
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    receipt={'call_id':sub['call_id'],'request_id':service.TARGET}
    try:value=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(sub['call_id']),receipt,component='clean_gen272_cpu')
    except BaseException as exc:
        index=len(list(RUN.glob('collect-failure-*.json')))+1
        write_once(RUN/f'collect-failure-{index:03d}.json',{'error_type':type(exc).__name__,'receipt':receipt,'resend_authorized':False});raise
    result={'receipt':receipt,'result':value};write_once(RUN/'result.json',result)
    try:validate_result(value,plan)
    except (ValueError,KeyError,TypeError)as exc:
        write_once(RUN/'result-validation-failure.json',{'error_type':type(exc).__name__,'resend_authorized':False,
            'result_sha256':digest(RUN/'result.json')});raise
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prepare','inspect','upload','submit','collect'])
    args=parser.parse_args();print(json.dumps(check()[0]if args.command=='inspect'else globals()[args.command](),ensure_ascii=False,indent=2))
