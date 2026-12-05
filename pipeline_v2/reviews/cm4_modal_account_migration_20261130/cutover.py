"""Local staging and AG-only transfer/one-shot launch in vanmmm400/main."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tarfile

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once,archive_source,contained
from .target_runtime import require_target

ROOT=Path(__file__).resolve().parents[3]
CHECKPOINT=ROOT/'cache/cm4-account-source-gen300-20261130'
SNAPSHOT=ROOT/'cache/cm4-account-snapshot-20261130'
TARGET=ROOT/'cache/cm4-account-target-20261130.json'
FENCE=ROOT/'cache/cm4-account-old-fence-20261130/result.json'
TERMINAL=ROOT/'cache/cm4-account-source-terminal-20261130.json'
ORIGINAL=ROOT/'cache/cm4-modal-bundle-20261129-131326'
SNAPSHOT_BUNDLE=ROOT/'cache/cm4-modal-overlay-20261129-diskfix'
SOURCE_BUNDLE=ROOT/'cache/cm4-modal-overlay-20261130-recovery-final'
OLD_WAVE=ROOT/'cache/cm4-modal-overlay-20261130-manifestfix'


def stage(directory):
    directory=Path(directory).resolve()
    if directory.exists():raise ValueError('Stage directory exists; preserve and inspect')
    envelope=directory/'source-envelope';envelope.mkdir(parents=True)
    for source,name in [(CHECKPOINT/'generation.json','generation.json'),(CHECKPOINT/'generation.sha256','generation.sha256'),
                        (SOURCE_BUNDLE/'manifest.json','source-manifest.json'),(OLD_WAVE/'manifest.json','oldwave-manifest.json'),
                        (TARGET,'target-runtime.json')]:shutil.copyfile(source,envelope/name)
    shutil.copytree(CHECKPOINT/'restored/work',envelope/'restored/work')
    # Immutable original provenance/owners remain on the old account; copy only
    # source payloads. Do not manufacture old active grants in the new Dict.
    with tarfile.open(directory/'source.tar','w') as archive:
        for path in sorted(envelope.rglob('*')):
            if path.is_symlink():raise ValueError('Source envelope cannot contain symlinks')
            if path.is_file():archive.add(path,arcname=path.relative_to(envelope).as_posix(),recursive=False)
    result={'status':'STAGED_FOREIGN_SOURCE_WITHOUT_PROVIDER','source_archive_sha256':digest(directory/'source.tar'),
        'source_archive_bytes':(directory/'source.tar').stat().st_size,
        'source_generation_sha256':digest(envelope/'generation.json'),'target_runtime_sha256':digest(TARGET),
        'file_count':sum(p.is_file()for p in envelope.rglob('*')),'provider_calls':0}
    write_once(directory/'stage.json',result)
    return result


def prepare(directory,bundle):
    from pipeline_v2.experiments.cm4_modal_runtime import account_migration as migration
    from pipeline_v2.deployments.modal_cm4_runtime.account_migration_service import VERSION,TARGET_RUN
    directory,bundle=Path(directory).resolve(),Path(bundle).resolve()
    if (directory/'plan.json').exists():raise ValueError('Prepared migration plan already exists')
    staged=read_json(directory/'stage.json')
    if digest(directory/'source.tar')!=staged['source_archive_sha256']:raise ValueError('Staged source archive differs')
    envelope=directory/'source-envelope'
    contract=migration.source_contract(envelope)
    proof=migration.inspect_source(ROOT,envelope,contract)
    target=read_json(TARGET);fence=read_json(FENCE)
    manifest_path=bundle/'manifest.json';manifest=read_json(manifest_path)
    for name,expected in manifest['code'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Current production code differs: '+name)
    spec={'version':VERSION,'target_run_id':TARGET_RUN,'manifest_sha256':digest(manifest_path),
        'allow_provider_execution':True,'fresh_case_restart_authorized':False,'source_contract':contract,
        'target_runtime':target,'source_archive_sha256':staged['source_archive_sha256'],
        'source_archive_bytes':staged['source_archive_bytes'],
        'source_archive_relative':'migrations/'+staged['source_archive_sha256']+'/source.tar',
        'max_new_controller_calls':931,'allow_materialization':True,'source_fence':fence,
        'source_terminal':None}
    write_once(directory/'source-proof.json',proof)
    write_once(directory/'launch-template.json',spec)
    plan={'version':'cm4-account-cutover-plan-v1','bundle':str(bundle),'bundle_id':spec['manifest_sha256'][:24],
        'manifest_sha256':spec['manifest_sha256'],'target_runtime_sha256':digest(TARGET),
        'source_archive_sha256':staged['source_archive_sha256'],'source_proof_sha256':digest(directory/'source-proof.json'),
        'launch_template_sha256':digest(directory/'launch-template.json'),
        'target_run_id':TARGET_RUN,'config_relative':'cm4-account-vanmmm400-20261130-01.json','provider_calls':0}
    write_once(directory/'plan.json',plan)
    return plan


def check(directory):
    directory=Path(directory)
    plan=read_json(directory/'plan.json');template=read_json(directory/'launch-template.json')
    if digest(directory/'launch-template.json')!=plan['launch_template_sha256'] or digest(directory/'source-proof.json')!=plan['source_proof_sha256']:
        raise ValueError('Prepared config/source proof differs')
    path=Path(plan['bundle'])/'manifest.json'
    if digest(path)!=plan['manifest_sha256']:raise ValueError('Prepared target bundle differs')
    if digest(TARGET)!=plan['target_runtime_sha256'] or read_json(TARGET)!=template['target_runtime']:
        raise ValueError('Captured target runtime changed')
    for name,expected in read_json(path)['code'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Prepared code changed: '+name)
    return plan,template


def target_client(template):
    from modal.config import _profile
    target=template['target_runtime']
    require_target(target['profile'],target['workspace'],target['environment'],current_profile=_profile)
    import modal
    if modal.Workspace.from_context().hydrate().name!=target['workspace']:
        raise RuntimeError('Authenticated target workspace differs')
    # All resources in this workflow use the explicit main environment.
    if modal.environments.Environment.from_name(target['environment']).hydrate().name!=target['environment']:
        raise RuntimeError('Target environment differs')
    return modal


def upload_items(directory):
    directory=Path(directory);plan,template=check(directory)
    bundle=Path(plan['bundle']);legacy=read_json(SNAPSHOT_BUNDLE/'manifest.json')
    legacy_id=digest(SNAPSHOT_BUNDLE/'manifest.json')[:24]
    if legacy_id!='5ac3a7ee7e9d0cf687f34730':raise ValueError('Snapshot source bundle identity differs')
    # This account has no old tar to reference. Transfer the one original tar
    # once, under the same attested snapshot-source bundle ID.
    items=[('input',ORIGINAL/'bundle.tar',f'bundles/{legacy_id}/bundle.tar',None),
        ('input',SNAPSHOT_BUNDLE/'manifest.json',f'bundles/{legacy_id}/manifest.json',digest(SNAPSHOT_BUNDLE/'manifest.json')),
        ('input',SNAPSHOT_BUNDLE/'base-manifest.json',f'bundles/{legacy_id}/base-manifest.json',digest(SNAPSHOT_BUNDLE/'base-manifest.json')),
        ('input',SNAPSHOT_BUNDLE/'overlay.tar',f'bundles/{legacy_id}/overlay.tar',digest(SNAPSHOT_BUNDLE/'overlay.tar')),
        ('input',bundle/'manifest.json',f"bundles/{plan['bundle_id']}/manifest.json",plan['manifest_sha256']),
        ('input',bundle/'base-manifest.json',f"bundles/{plan['bundle_id']}/base-manifest.json",digest(bundle/'base-manifest.json')),
        ('input',bundle/'overlay.tar',f"bundles/{plan['bundle_id']}/overlay.tar",digest(bundle/'overlay.tar')),
        ('input',bundle/'archive-reference.json',f"bundles/{plan['bundle_id']}/archive-reference.json",digest(bundle/'archive-reference.json')),
        ('input',directory/'source.tar',template['source_archive_relative'],template['source_archive_sha256']),
        ('state',SNAPSHOT/'collection.snapshot',f'verified-snapshots/{legacy_id}/collection.snapshot','d224fa8c2e9f8e9211a5efb2cf9ae9eb22a6c475563e34f0340543937f9e2ad7'),
        ('state',SNAPSHOT/'verified.json',f'verified-snapshots/{legacy_id}/verified.json','fb4fa030b391d6e56ea6586df33112511d080677880c2c85eaf05502618ee3d0')]
    archive=archive_source(bundle)
    if archive.resolve()!=(ORIGINAL/'bundle.tar').resolve():raise ValueError('Base archive source changed')
    return [{'volume':volume,'local_path':str(path),'remote_path':remote,'bytes':path.stat().st_size,
             'sha256':expected,'integrity':'full content verified on cloud extraction'if expected is None else'expected SHA256'}
            for volume,path,remote,expected in items]


def upload(directory):
    from time import perf_counter
    directory=Path(directory);_,template=check(directory);modal=target_client(template)
    items=upload_items(directory);total=0
    volumes={'input':modal.Volume.from_name('coliee-cm4-runtime-input-v1',environment_name='main'),
             'state':modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')}
    # These names are created by CPU deploy. No model or CPU function is called.
    for i,item in enumerate(items,1):
        receipt=directory/f'upload-result-{i:02d}.json'
        if receipt.exists():
            saved=read_json(receipt)
            if saved['item']!=item:raise ValueError('Completed upload descriptor changed')
            continue
        admission=directory/f'upload-admission-{i:02d}.json'
        if admission.exists():raise RuntimeError('Prior upload outcome uncertain; inspect receipt/remote file, no overwrite')
        path=Path(item['local_path'])
        if item['sha256']is not None and digest(path)!=item['sha256']:raise ValueError('Upload local content differs')
        write_once(admission,{'item':item,'new_provider_calls':0})
        started=perf_counter()
        try:
            with volumes[item['volume']].batch_upload(force=False) as batch:
                batch.put_file(path,'/'+item['remote_path'])
        except BaseException as exc:
            write_once(directory/f'upload-failure-{i:02d}.json',{'item':item,'error_type':type(exc).__name__,
                'message':str(exc),'elapsed_seconds':perf_counter()-started,'new_provider_calls':0})
            raise
        write_once(receipt,{'item':item,'elapsed_seconds':perf_counter()-started,'new_provider_calls':0})
        total+=item['bytes']
    value={'status':'UPLOADED_ACCOUNT_DATA_CHAIN_NO_INFERENCE','items':len(items),
        'new_upload_bytes_this_invocation':total,'new_model_requests':0,'new_cpu_function_spawns':0}
    if not (directory/'upload-complete.json').exists():write_once(directory/'upload-complete.json',value)
    return value


def bind_terminal(directory):
    from pipeline_v2.deployments.modal_cm4_runtime.account_migration_service import validate_config
    directory=Path(directory);plan,config=check(directory)
    if (directory/'launch.json').exists():raise ValueError('Launch already bound; preserve it')
    proof=read_json(TERMINAL)
    if proof.get('fence_receipt_sha256')!=digest(FENCE):raise ValueError('Terminal/cancel lineage differs')
    config['source_terminal']=proof
    validate_config(config,plan['manifest_sha256'],plan['target_run_id'])
    write_once(directory/'launch.json',config)
    return {'status':'BOUND_SOURCE_TERMINAL_PROOF','new_provider_calls':0}


def verify_upload_receipts(directory):
    directory=Path(directory)
    items=upload_items(directory)
    marker=read_json(directory/'upload-complete.json')
    if marker.get('status')!='UPLOADED_ACCOUNT_DATA_CHAIN_NO_INFERENCE' or marker.get('items')!=len(items):
        raise RuntimeError('Upload completion marker differs')
    for index,item in enumerate(items,1):
        path=directory/f'upload-result-{index:02d}.json'
        if not path.is_file() or read_json(path).get('item')!=item:
            raise RuntimeError('Upload receipt missing or changed; no CPU submission')
    return items


def submit(directory):
    from pipeline_v2.deployments.modal_cm4_runtime.account_migration_service import validate_config,SOURCE_GEN
    directory=Path(directory);plan,_=check(directory)
    if (directory/'admission.json').exists():raise RuntimeError('Migration already admitted; collect same call')
    config=validate_config(read_json(directory/'launch.json'),plan['manifest_sha256'],plan['target_run_id'])
    verify_upload_receipts(directory)
    modal=target_client(config)
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main',create_if_missing=True)
    if owners.get('global-cpu-owner')is not None or owners.get('account-migration-source:'+SOURCE_GEN)is not None:
        raise RuntimeError('Target owner/grant already exists; no repeat')
    target=config['target_runtime']
    method=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    if method.object_id!=target['function_ids']['cpu']:raise RuntimeError('CPU endpoint identity changed')
    with modal.Volume.from_name('coliee-cm4-runtime-input-v1',environment_name='main').batch_upload(force=False) as batch:
        batch.put_file(directory/'launch.json','/specs/'+plan['config_relative'])
    write_once(directory/'admission.json',{'target_run_id':plan['target_run_id'],'bundle_id':plan['bundle_id'],
        'stage':'migrate-account','config_sha256':digest(directory/'launch.json'),'spawn_outcome':'unknown_until_call_id_saved'})
    call=method.spawn(plan['bundle_id'],plan['target_run_id'],'migrate-account',plan['config_relative'])
    value={'run_id':plan['target_run_id'],'call_id':call.object_id,'bundle_id':plan['bundle_id'],'stage':'migrate-account'}
    write_once(directory/'submission.json',value);return value


def collect(directory):
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    directory=Path(directory);plan,template=check(directory);modal=target_client(template)
    if (directory/'result.json').exists():return read_json(directory/'result.json')
    submission=read_json(directory/'submission.json')
    if submission.get('stage')!='migrate-account' or submission.get('run_id')!=plan['target_run_id']:raise ValueError('Foreign submission')
    receipt={'call_id':submission['call_id'],'request_id':submission['run_id']}
    try:
        result=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(submission['call_id']),receipt,component='account_migration_cpu')
    except BaseException as exc:
        i=len(list(directory.glob('collect-failure-*.json')))+1
        write_once(directory/f'collect-failure-{i:04d}.json',{'receipt':receipt,'error_type':type(exc).__name__,
            'message':str(exc),'model_usage':None,'cpu_usage':None,'resubmission_authorized':False})
        raise
    record={'result':result,'receipt':receipt};write_once(directory/'result.json',record);return record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['stage','prepare','inspect','upload','bind-terminal','submit','collect'])
    parser.add_argument('--run-dir',type=Path,default=Path('cache/cm4-account-cutover-20261130'))
    parser.add_argument('--bundle',type=Path)
    args=parser.parse_args()
    if args.command=='stage':result=stage(args.run_dir)
    elif args.command=='prepare':result=prepare(args.run_dir,args.bundle)
    elif args.command=='inspect':
        plan,template=check(args.run_dir)
        result={'status':'PREPARED_ACCOUNT_MIGRATION_NOT_SUBMITTED','plan':plan,
            'source_terminal_bound':(args.run_dir/'launch.json').exists(),'admitted':(args.run_dir/'admission.json').exists(),
            'upload_complete':(args.run_dir/'upload-complete.json').exists(),'provider_calls':0}
    else:result=globals()[args.command.replace('-','_')](args.run_dir)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
