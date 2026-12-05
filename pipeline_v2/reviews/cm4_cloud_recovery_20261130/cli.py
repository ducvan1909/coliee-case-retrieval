"""Prepare locally; AG alone uploads, transfers the stopped owner and submits once."""
import argparse
import json
from pathlib import Path
from hashlib import sha256

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest, write_once
from pipeline_v2.experiments.cm4_modal_runtime import recovery
from pipeline_v2.deployments.modal_cm4_runtime.recovery_service import VERSION, TARGET, validate_config

ROOT = Path(__file__).resolve().parents[3]
CHECKPOINT = ROOT/'cache/cm4-preemption-evidence-20261130/checkpoint'
GPU = CHECKPOINT.parent/'gpu'
OLD_MANIFEST = ROOT/'cache/cm4-modal-overlay-20261130-manifestfix/manifest.json'
CPU_FUNCTION = 'fu-O4N52KjXa9x8FWLc9H4EeP'
PARENT = '6d9093eb2b93dfcc9caaa9218e55c1d5ba5255d3eb593e169d7dd17bee9699ca'
OLD_OWNER = {'run_id':recovery.known.RUN_ID,'bundle_id':recovery.known.MANIFEST_SHA[:24],
             'stage':'resume-native','nonce':'f6a0f59c15bc4b3ea2eafcd8c3ed510b'}


def prepare(directory, bundle):
    directory, bundle = Path(directory).resolve(), Path(bundle).resolve()
    if directory.exists():
        raise ValueError('Recovery namespace already exists; no re-prepare')
    contract = recovery.source_contract(CHECKPOINT, GPU, OLD_MANIFEST)
    proof = recovery.inspect_source(ROOT, CHECKPOINT/'restored/work', OLD_MANIFEST, contract, raw_path=GPU/'provider-result.json')
    old_ready = read_json(CHECKPOINT/'restored/work/migration-ready.json')
    successor = old_ready['grant']['value']
    manifest = read_json(bundle/'manifest.json')
    for name, expected in manifest['code'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Bundle code differs: '+name)
    config_name = 'cm4-recovery-20261130-01.json'
    config = {'version':VERSION,'manifest_sha256':digest(bundle/'manifest.json'),'target_run_id':TARGET,
        'allow_provider_execution':True,'fresh_case_restart_authorized':False,'source_contract':contract,
        'max_new_controller_calls':1029,'allow_materialization':True,
        'source_native_grant':successor['source_native_grant'],'source_successor_grant':successor,
        'evidence_relative':'cm4-recovery-20261130-01-evidence'}
    validate_config(config, config['manifest_sha256'], TARGET)
    write_once(directory/'launch.json', config)
    write_once(directory/'source-proof.json', proof)
    plan = {'bundle':str(bundle),'bundle_id':config['manifest_sha256'][:24],
        'manifest_sha256':config['manifest_sha256'],'config_sha256':digest(directory/'launch.json'),
        'config_relative':config_name,'target_run_id':TARGET,'source_proof_sha256':digest(directory/'source-proof.json'),
        'source_manifest_sha256':digest(OLD_MANIFEST),'provider_calls':0}
    write_once(directory/'plan.json',plan)
    return plan


def check(directory):
    directory=Path(directory)
    plan=read_json(directory/'plan.json')
    config=validate_config(read_json(directory/'launch.json'),plan['manifest_sha256'],TARGET)
    if digest(directory/'launch.json')!=plan['config_sha256'] or digest(directory/'source-proof.json')!=plan['source_proof_sha256']:
        raise ValueError('Prepared config/proof changed')
    path=Path(plan['bundle'])/'manifest.json'
    if digest(path)!=plan['manifest_sha256']:
        raise ValueError('Prepared bundle changed')
    for name, expected in read_json(path)['code'].items():
        if digest(ROOT/name)!=expected:
            raise ValueError('Code changed after prepare: '+name)
    if recovery.source_contract(CHECKPOINT,GPU,OLD_MANIFEST)!=config['source_contract']:
        raise ValueError('Original capture/source changed')
    return plan,config


def verify_remote_source(volume, contract):
    prefix='runs/'+recovery.known.RUN_ID+'/generations/'
    ordinals=[int(Path(e.path).stem) for e in volume.listdir(prefix)
              if Path(e.path).suffix=='.json' and Path(e.path).stem.isdigit()]
    if not ordinals or max(ordinals)!=377:
        raise RuntimeError('Source latest is no longer377; no rebind/rewind')
    raw=b''.join(volume.read_file(prefix+'00000000000000000377.json'))
    seal=b''.join(volume.read_file(prefix+'00000000000000000377.sha256')).decode().strip()
    if sha256(raw).hexdigest()!=contract['source_checkpoint_sha256'] or seal!=contract['source_checkpoint_sha256']:
        raise RuntimeError('Source generation seal changed')


def check_grants(owners, config):
    if owners.get('native-grant:'+PARENT)!=config['source_native_grant'] or owners.get('native-successor:'+PARENT)!=config['source_successor_grant']:
        raise RuntimeError('Original grants differ')
    if owners.get('native-recovery:'+recovery.known.GENERATION_SHA) is not None:
        raise RuntimeError('Recovery already granted; no resubmit')


def release_old_owner(directory, *, confirmed=False):
    import modal
    from pipeline_v2.agent_harness.modal_qwen import traceback_contains_remote_call
    directory=Path(directory)
    _,config=check(directory)
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1')
    state=modal.Volume.from_name('coliee-cm4-runtime-state-v1')
    verify_remote_source(state,config['source_contract'])
    check_grants(owners,config)
    if owners.get('global-cpu-owner')!=OLD_OWNER:
        raise RuntimeError('Not the exact stopped owner; no release')
    call=modal.FunctionCall.from_id(recovery.known.CPU_CALL)
    try:
        call.get(timeout=0)
    except RuntimeError as exc:
        if 'CPU owner held; no successor starts' not in str(exc) or not traceback_contains_remote_call(exc.__traceback__):
            raise RuntimeError('Not the recorded terminal replacement-owner failure') from exc
    except BaseException as exc:
        raise RuntimeError('Old CPU terminal cannot be proven; no release') from exc
    else:
        raise RuntimeError('Old CPU did not end with the recorded failure')
    if not confirmed:
        return {'status':'EXACT_TERMINAL_OWNER_CONFIRMED_NOT_RELEASED','owner':OLD_OWNER}
    if (directory/'owner-release-admission.json').exists():
        raise RuntimeError('Release already admitted; inspect instead of repeating')
    write_once(directory/'owner-release-admission.json',{'owner':OLD_OWNER,'source_checkpoint_sha256':recovery.known.GENERATION_SHA,
        'old_call_id':recovery.known.CPU_CALL,'operator_confirmed_no_active_workers':True})
    check_grants(owners,config)
    if owners.get('global-cpu-owner')!=OLD_OWNER:
        raise RuntimeError('Owner changed before release')
    removed=owners.pop('global-cpu-owner')
    if removed!=OLD_OWNER:
        raise RuntimeError('Unexpected owner removed; stop all work')
    value={'status':'RELEASED_EXACT_PREEMPTED_OWNER','owner':removed,'old_grants_preserved':True}
    write_once(directory/'owner-release.json',value)
    return value


def submit(directory):
    import modal
    directory=Path(directory)
    plan,config=check(directory)
    if (directory/'admission.json').exists():
        raise RuntimeError('Recovery already admitted; collect same call, no resend')
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1')
    if owners.get('global-cpu-owner') is not None:
        raise RuntimeError('CPU owner held')
    check_grants(owners,config)
    verify_remote_source(modal.Volume.from_name('coliee-cm4-runtime-state-v1'),config['source_contract'])
    upload=read_json(Path(plan['bundle'])/'upload.json')
    if upload['bundle_id']!=plan['bundle_id']:
        raise RuntimeError('Recovery bundle not uploaded')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute').hydrate()
    if function.object_id!=CPU_FUNCTION:
        raise RuntimeError('CPU function identity changed')
    # Upload immutable config/evidence before admitting a CPU spawn. A failed
    # partial upload is not retried automatically under this namespace.
    write_once(directory/'upload-admission.json',{'config_sha256':plan['config_sha256'],'provider_calls':0})
    with modal.Volume.from_name('coliee-cm4-runtime-input-v1').batch_upload(force=False) as batch:
        batch.put_file(directory/'launch.json','/specs/'+plan['config_relative'])
        for name in ('provider-result.json','result.json'):
            batch.put_file(GPU/name,'/specs/'+config['evidence_relative']+'/'+name)
    write_once(directory/'admission.json',{'run_id':TARGET,'bundle_id':plan['bundle_id'],
        'stage':'recover-native','state':'spawn_may_be_unknown_until_call_id_saved','provider_calls_at_admission':0})
    call=function.spawn(plan['bundle_id'],TARGET,'recover-native',plan['config_relative'])
    value={'run_id':TARGET,'bundle_id':plan['bundle_id'],'call_id':call.object_id,'stage':'recover-native'}
    write_once(directory/'submission.json',value)
    return value


def collect(directory):
    import modal
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    directory=Path(directory)
    if (directory/'result.json').exists():
        return read_json(directory/'result.json')
    submission=read_json(directory/'submission.json')
    if submission.get('run_id')!=TARGET or submission.get('stage')!='recover-native':
        raise ValueError('Foreign recovery submission')
    receipt={'call_id':submission['call_id'],'request_id':TARGET}
    scope={'controller_max_new_requests':1029,'helper_remaining_requests':{'embedding':7,'reranker':8},
        'automatic_retry':False,'fresh_case_restart':False}
    try:
        value=ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(submission['call_id']),
            receipt,component='cloud_preemption_recovery')
    except BaseException as exc:
        index=len(list(directory.glob('collect-failure-*.json')))+1
        write_once(directory/f'collect-failure-{index:04d}.json',{'receipt':receipt,'scope':scope,
            'model_usage':None,'cpu_usage':None,'resubmission_authorized':False,
            'error_type':type(exc).__name__,'message':str(exc)})
        raise
    result={'result':value,'receipt':receipt,'scope':scope}
    write_once(directory/'result.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('prepare','inspect','check-owner','release-owner','submit','collect'))
    parser.add_argument('--run-dir',type=Path,required=True)
    parser.add_argument('--bundle',type=Path)
    parser.add_argument('--confirmed-no-active-workers',action='store_true')
    args=parser.parse_args()
    if args.command=='prepare': value=prepare(args.run_dir,args.bundle)
    elif args.command=='inspect':
        plan,config=check(args.run_dir)
        value={'status':'PREPARED_LOCAL_RECOVERY','plan':plan,'admitted':(args.run_dir/'admission.json').exists(),'provider_calls':0}
    elif args.command in ('check-owner','release-owner'):
        if args.command=='release-owner' and not args.confirmed_no_active_workers:
            raise ValueError('Owner release requires explicit operator quiescence confirmation')
        value=release_old_owner(args.run_dir,confirmed=args.command=='release-owner')
    elif args.command=='submit': value=submit(args.run_dir)
    else: value=collect(args.run_dir)
    print(json.dumps(value,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
