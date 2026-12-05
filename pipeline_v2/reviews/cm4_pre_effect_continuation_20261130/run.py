"""Explicit local prepare and AG upload/submit/collect for one gen88 child."""
import argparse
from pathlib import Path
import json
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime import pre_effect
from pipeline_v2.experiments.cm4_modal_runtime.bundle import prepare_update,digest,read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference
from pipeline_v2.deployments.modal_cm4_runtime import pre_effect_service as service

ROOT=Path(__file__).resolve().parents[3]
RUN=ROOT/'cache/cm4-pre-effect-run-20261130'
BUNDLE=ROOT/'cache/cm4-modal-overlay-20261130-pre-effect'
EVIDENCE=ROOT/'cache/cm4-pre-effect-evidence-20261130'
ENVELOPE=ROOT/'cache/cm4-account-unknown-gen88-20261130'
BASE=ROOT/'cache/cm4-modal-bundle-20261129-131326/manifest.json'
BASE_SHA='7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
REUSE='5ac3a7ee7e9d0cf687f34730'


def evidence_files(directory=EVIDENCE):
    directory=Path(directory)
    names={'source-manifest.json','oldwave-manifest.json','proof.json','contract.json'}
    names.update('probe/'+n for n in ('admission.json','cleanup.json','cpu-task-info.json','hash-exec-receipt.json',
        'hash-exec.stderr.bin','hash-exec.stdout.bin','metadata-after.json','metadata-before.json','mounted-source-hashes.json','result.json'))
    names.update('recent-generations/'+f'{i:020d}'+suffix for i in range(84,89)for suffix in ('.json','.sha256'))
    paths=list(directory.rglob('*'))
    if directory.is_symlink()or any(p.is_symlink()for p in paths):raise ValueError('Proof symlinks forbidden')
    actual={p.relative_to(directory).as_posix()for p in paths if p.is_file()}
    if actual!=names:raise ValueError('Proof folder must contain only its closed 24-file evidence set')
    return [directory/name for name in sorted(names)]


def prepare(directory=RUN,bundle=BUNDLE,*,config_relative='cm4-pre-effect-20261130-01.json'):
    directory,bundle=Path(directory),Path(bundle)
    if directory.exists()or bundle.exists():raise ValueError('Fresh local prepare namespace required')
    evidence=evidence_files()
    proof=pre_effect.inspect_source(ROOT,ENVELOPE,EVIDENCE);contract=pre_effect.source_contract_from(proof)
    if read_json(EVIDENCE/'contract.json')!=contract or read_json(EVIDENCE/'proof.json')!=proof['proof']:
        raise ValueError('Staged source proof differs')
    prepare_update(ROOT,BASE,bundle,expected_base_sha256=BASE_SHA)
    manifest_hash=digest(bundle/'manifest.json');manifest=read_json(bundle/'manifest.json')
    write_once(bundle/'archive-reference.json',reference(manifest,REUSE))
    relative='pre-effect-evidence/'+contract['evidence_proof_sha256']
    config={'version':service.VERSION,'manifest_sha256':manifest_hash,'target_run_id':service.TARGET,
        'source_contract':contract,'evidence_relative':relative,'allow_provider_execution':True,
        'max_new_controller_calls':903,'allow_materialization':True,'fresh_case_restart_authorized':False}
    service.validate_config(config,manifest_hash,service.TARGET)
    directory.mkdir(parents=True)
    write_once(directory/'launch.json',config)
    items=[]
    def item(path,remote):
        items.append({'local_path':str(path.resolve()),'remote_path':remote,'sha256':digest(path),'bytes':path.stat().st_size})
    for name in ('manifest.json','base-manifest.json','overlay.tar','archive-reference.json'):
        item(bundle/name,'bundles/'+manifest_hash[:24]+'/'+name)
    for path in evidence:item(path,relative+'/'+path.relative_to(EVIDENCE).as_posix())
    item(directory/'launch.json','specs/'+config_relative)
    plan={'version':service.VERSION,'manifest_sha256':manifest_hash,'bundle_id':manifest_hash[:24],
        'bundle':str(bundle.resolve()),'target_run_id':service.TARGET,'stage':'continue-pre-effect',
        'config_relative':config_relative,'config_sha256':digest(directory/'launch.json'),
        'source_contract':contract,'upload_items':items,'upload_bytes':sum(v['bytes']for v in items),
        'archive_reused_from':REUSE,'source_state_reused_from_volume':pre_effect.RUN,
        'allowed_controller_requests':903,'allowed_embedding_requests':7,'allowed_reranker_requests':8,
        'local_prepare_provider_calls':0,'state_reset_authorized':False}
    write_once(directory/'plan.json',plan)
    return plan


def check(directory=RUN):
    directory=Path(directory);plan=read_json(directory/'plan.json');config=read_json(directory/'launch.json')
    manifest=read_json(Path(plan['bundle'])/'manifest.json')
    if digest(Path(plan['bundle'])/'manifest.json')!=plan['manifest_sha256']or digest(directory/'launch.json')!=plan['config_sha256']:
        raise ValueError('Prepared plan binding changed')
    service.validate_config(config,plan['manifest_sha256'],plan['target_run_id'])
    for name,h in manifest['code'].items():
        if digest(ROOT/name)!=h:raise ValueError('Code changed since prepare: '+name)
    for item in plan['upload_items']:
        path=Path(item['local_path'])
        if digest(path)!=item['sha256']or path.stat().st_size!=item['bytes']:raise ValueError('Prepared upload differs')
    return plan,config


def client():
    from pipeline_v2.reviews.cm4_account_submission_unknown_20261130.export_checkpoint import require_source_profile,require_source_identity
    profile=require_source_profile()
    import modal
    require_source_identity(profile,modal.Workspace.from_context().hydrate().name,
        modal.environments.Environment.from_name('main').hydrate().name)
    return modal


def upload(directory=RUN):
    directory=Path(directory);plan,_=check(directory);modal=client()
    volume=modal.Volume.from_name('coliee-cm4-runtime-input-v1',environment_name='main')
    for index,item in enumerate(plan['upload_items'],1):
        receipt=directory/f'upload-result-{index:03d}.json'
        if receipt.exists():
            if read_json(receipt)['item']!=item:raise ValueError('Upload receipt changed')
            continue
        admission=directory/f'upload-admission-{index:03d}.json'
        if admission.exists():raise RuntimeError('Prior upload outcome uncertain; inspect rather than overwrite/resend')
        write_once(admission,{'item':item,'model_calls':0});started=perf_counter()
        try:
            with volume.batch_upload(force=False)as batch:batch.put_file(item['local_path'],'/'+item['remote_path'])
        except BaseException as exc:
            write_once(directory/f'upload-failure-{index:03d}.json',{'error_type':type(exc).__name__,'item':item,'model_calls':0})
            raise
        write_once(receipt,{'item':item,'elapsed_seconds':perf_counter()-started,'model_calls':0})
    result={'status':'UPLOADED_SMALL_OVERLAY_AND_PROOF_NO_INFERENCE','files':len(plan['upload_items']),
        'upload_bytes':plan['upload_bytes'],'model_calls':0,'new_CPU_function_inputs':0,'base_tar_upload_bytes':0}
    if not(directory/'upload-complete.json').exists():write_once(directory/'upload-complete.json',result)
    return result


def submit(directory=RUN):
    directory=Path(directory);plan,config=check(directory)
    if (directory/'admission.json').exists():raise RuntimeError('Already admitted; collect same call, never resend')
    for i,item in enumerate(plan['upload_items'],1):
        if read_json(directory/f'upload-result-{i:03d}.json')['item']!=item:raise ValueError('Uploads incomplete')
    modal=client();owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    if owners.get('global-cpu-owner')is not None or owners.get('native-pre-effect:'+pre_effect.GEN)is not None:
        raise RuntimeError('Owner or per-source grant already held')
    prior=read_json(ENVELOPE/'restored/work/account-migration-ready.json')['grant']
    if owners.get(prior['key'])!=prior['value']:raise RuntimeError('Original campaign grant changed')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if function.object_id!='fu-jFvyrwfnzo3v2gMypEmJzj':raise RuntimeError('CPU function ID changed')
    stats=function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:raise RuntimeError('CPU must be idle')
    write_once(directory/'admission.json',{'bundle_id':plan['bundle_id'],'run_id':plan['target_run_id'],
        'stage':plan['stage'],'config_sha256':plan['config_sha256'],'max_new_controller_calls':903,
        'spawn_outcome':'unknown_until_call_id_saved','allowance_reset':False})
    call=function.spawn(plan['bundle_id'],plan['target_run_id'],plan['stage'],plan['config_relative'])
    result={'call_id':call.object_id,'run_id':plan['target_run_id'],'bundle_id':plan['bundle_id'],'stage':plan['stage']}
    write_once(directory/'submission.json',result);return result


def collect(directory=RUN):
    directory=Path(directory);plan,_=check(directory)
    if (directory/'result.json').exists():return read_json(directory/'result.json')
    submission=read_json(directory/'submission.json')
    if submission.get('run_id')!=plan['target_run_id']or submission.get('stage')!=plan['stage']:raise ValueError('Foreign call')
    modal=client()
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    receipt={'call_id':submission['call_id'],'request_id':submission['run_id']}
    try:result=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(submission['call_id']),receipt,component='pre_effect_cpu')
    except BaseException as exc:
        ordinal=len(list(directory.glob('collect-failure-*.json')))+1
        write_once(directory/f'collect-failure-{ordinal:03d}.json',{'error_type':type(exc).__name__,'receipt':receipt,'resend_authorized':False})
        raise
    value={'receipt':receipt,'result':result};write_once(directory/'result.json',value);return value


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prepare','inspect','upload','submit','collect'])
    args=parser.parse_args()
    result=check()[0]if args.command=='inspect'else globals()[args.command]()
    print(json.dumps(result,ensure_ascii=False,indent=2))
