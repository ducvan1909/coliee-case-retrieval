"""Local preparation and explicit AG dispatch of the bounded full successor."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest
from pipeline_v2.experiments.cm4_modal_runtime.resume import source_checkpoint_contract

ROOT = Path(__file__).resolve().parents[3]
SMOKE = ROOT/'cache/cm4-cloud-native-smoke4-20261129/result.json'
TARGET_RUN = 'cpu-full-20261129-01'
CONFIG_NAME = 'cm4-full-resume-20261129-01.json'
CPU_FUNCTION = 'fu-O4N52KjXa9x8FWLc9H4EeP'
SCOPE = {'controller_max_calls': 1105, 'embedding_max_calls': 23, 'reranker_max_calls': 24,
         'allow_materialization': True, 'automatic_retry': False, 'fresh_case_restart': False}


def prepare(directory, bundle):
    directory, bundle = Path(directory).resolve(), Path(bundle).resolve()
    if directory.exists():
        raise ValueError('Full successor directory already exists; never re-prepare')
    manifest_path = bundle/'manifest.json'
    manifest = read_json(manifest_path)
    for name, expected in manifest['code'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('New runtime code changed: '+name)
    contract = source_checkpoint_contract(read_json(SMOKE))
    plan = {'version': 'cm4-full-resume-dispatch-v1', 'target_run_id': TARGET_RUN,
        'bundle': str(bundle), 'bundle_id': digest(manifest_path)[:24],
        'manifest_sha256': digest(manifest_path), 'source_contract_template': contract,
        'config_relative': CONFIG_NAME, 'scope': SCOPE,
        'source_result_file_sha256': digest(SMOKE),
        'source_native_grant': {'run_id': contract['source_run_id'],
            'manifest_sha256': contract['source_manifest_sha256'],
            'spec_sha256': '148233704b38751a6151468df81b1ee250f749671cab3521571a7bf634b58909'},
        'provider_calls_at_prepare': 0}
    write_once(directory/'plan-template.json', plan)
    return plan


def check(directory):
    directory = Path(directory)
    plan = read_json(directory/'plan-template.json')
    if (plan['scope'] != SCOPE or plan['target_run_id'] != TARGET_RUN
            or plan['config_relative'] != CONFIG_NAME or digest(SMOKE) != plan['source_result_file_sha256']
            or plan['source_contract_template'] != source_checkpoint_contract(read_json(SMOKE))):
        raise ValueError('Full successor plan/source changed')
    manifest_path = Path(plan['bundle'])/'manifest.json'
    if digest(manifest_path) != plan['manifest_sha256'] or plan['bundle_id'] != plan['manifest_sha256'][:24]:
        raise ValueError('New bundle identity changed')
    for name, expected in read_json(manifest_path)['code'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Full runtime source changed: '+name)
    return plan


def inspect_source(volume, template):
    """Read real generation metadata/result only. No CPU/GPU function is spawned."""
    prefix = 'runs/'+template['source_run_id']
    entries = volume.listdir(prefix+'/generations')
    generations = [int(Path(entry.path).stem) for entry in entries
                   if re.fullmatch(r'\d{20}\.json', Path(entry.path).name)]
    if not generations or max(generations) != 20:
        raise ValueError('Source latest generation is not20; do not rewind or rebind automatically')
    relative = prefix+'/generations/00000000000000000020.json'
    raw = b''.join(volume.read_file(relative))
    seal = b''.join(volume.read_file(relative[:-5]+'.sha256')).decode('ascii').strip()
    generation_hash = sha256(raw).hexdigest()
    if seal != generation_hash:
        raise ValueError('Source generation seal differs')
    meta = json.loads(raw)
    if (meta['version'] != 'cm4-cloud-checkpoint-v1' or meta['ordinal'] != 20
            or meta['binding'] != {'bundle_sha256': template['source_manifest_sha256'],
                                   'run_id': template['source_run_id']}):
        raise ValueError('Source generation binding differs')
    if any(name.startswith('m3_runtime/') for name in meta['files']):
        raise ValueError('Cache-only source unexpectedly contains mutable M3 state')
    result_info = meta['files']['work/native-result.json']
    blob = b''.join(volume.read_file(prefix+'/blobs/'+result_info['sha256']))
    if sha256(blob).hexdigest() != result_info['sha256'] or len(blob) != result_info['bytes']:
        raise ValueError('Source native result blob differs')
    if json.loads(blob) != read_json(SMOKE)['result']['result']:
        raise ValueError('Source checkpoint native result differs from the saved smoke receipt')
    return {'status': 'PINNED_REAL_SOURCE_GENERATION', 'generation': 20,
        'sha256': generation_hash, 'binding': meta['binding'],
        'native_result_blob_sha256': result_info['sha256'],
        'generation_metadata': meta, 'provider_calls': 0,
        'full_blob_and887event_validation': 'required inside CPU successor before any provider effect'}


def bind_source(directory):
    import modal
    directory = Path(directory)
    plan = check(directory)
    if (directory/'source-inspection.json').exists() or (directory/'full-launch.json').exists():
        raise ValueError('Source already pinned; inspect existing metadata, never silently rebind')
    inspection = inspect_source(modal.Volume.from_name('coliee-cm4-runtime-state-v1'), plan['source_contract_template'])
    contract = source_checkpoint_contract(read_json(SMOKE), checkpoint_sha256=inspection['sha256'])
    config = {'version': 'cm4-cloud-full-launch-v1', 'allow_provider_execution': True,
        'fresh_case_restart_authorized': False, 'manifest_sha256': plan['manifest_sha256'],
        'target_run_id': TARGET_RUN, 'source_contract': contract,
        'source_native_grant': plan['source_native_grant'], 'max_new_controller_calls': 1105,
        'allow_materialization': True}
    from pipeline_v2.deployments.modal_cm4_runtime.resume_service import validate_config
    validate_config(config, plan['manifest_sha256'], TARGET_RUN)
    write_once(directory/'source-inspection.json', inspection)
    write_once(directory/'full-launch.json', config)
    return {'status': inspection['status'], 'source_checkpoint_sha256': inspection['sha256'],
            'target_run_id': TARGET_RUN, 'provider_calls': 0}


def submit(directory):
    import modal
    from pipeline_v2.deployments.modal_cm4_runtime.resume_service import validate_config
    directory = Path(directory)
    plan = check(directory)
    if (directory/'admission.json').exists():
        raise ValueError('Full successor already admitted; collect same call, never resubmit')
    config = validate_config(read_json(directory/'full-launch.json'), plan['manifest_sha256'], TARGET_RUN)
    inspection = read_json(directory/'source-inspection.json')
    if config['source_contract'] != source_checkpoint_contract(read_json(SMOKE), checkpoint_sha256=inspection['sha256']):
        raise ValueError('Pinned full config changed')
    manifest = read_json(Path(plan['bundle'])/'manifest.json')
    parent_sha = manifest['files'][manifest['parent_spec']]['sha256']
    owners = modal.Dict.from_name('coliee-cm4-runtime-owners-v1')
    if owners.get('global-cpu-owner') is not None:
        raise RuntimeError('CPU owner is held; no submission or release')
    if owners.get('native-grant:'+parent_sha) != plan['source_native_grant']:
        raise RuntimeError('Original native grant differs; no new allowance')
    if owners.get('native-successor:'+parent_sha) is not None:
        raise RuntimeError('Campaign already has a successor; inspect existing execution')
    function = modal.Function.from_name('coliee-cm4-full-runtime-v1', 'execute').hydrate()
    if function.object_id != CPU_FUNCTION:
        raise RuntimeError('CPU function ID differs')
    write_once(directory/'admission.json', {'stage': 'resume-native', 'run_id': TARGET_RUN,
        'bundle_id': plan['bundle_id'], 'scope': SCOPE, 'config_sha256': digest(directory/'full-launch.json'),
        'source_checkpoint_sha256': inspection['sha256'], 'state': 'spawn_may_be_unknown_until_call_id_saved'})
    with modal.Volume.from_name('coliee-cm4-runtime-input-v1').batch_upload(force=False) as batch:
        batch.put_file(directory/'full-launch.json', '/specs/'+CONFIG_NAME)
    write_once(directory/'config-upload.json', {'config_sha256': digest(directory/'full-launch.json'), 'inference_calls': 0})
    call = function.spawn(plan['bundle_id'], TARGET_RUN, 'resume-native', CONFIG_NAME)
    value = {'call_id': call.object_id, 'run_id': TARGET_RUN, 'bundle_id': plan['bundle_id'],
             'stage': 'resume-native', 'scope': SCOPE, 'wait_policy': 'same_call_no_resend'}
    write_once(directory/'submission.json', value)
    return value


def collect(directory):
    import modal
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    directory = Path(directory)
    if (directory/'result.json').exists():
        return read_json(directory/'result.json')
    submission = read_json(directory/'submission.json')
    if submission['scope'] != SCOPE or submission['run_id'] != TARGET_RUN:
        raise ValueError('Foreign successor submission')
    receipt = {'call_id': submission['call_id'], 'request_id': TARGET_RUN}
    try:
        result = ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(submission['call_id']),
                                                   receipt, component='cloud_full_successor')
    except BaseException as exc:
        index = len(list(directory.glob('collect-failure-*.json')))+1
        write_once(directory/f'collect-failure-{index:04d}.json', {'receipt': receipt, 'scope': SCOPE,
            'model_usage': None, 'cpu_usage': None, 'resubmission_authorized': False,
            'error_type': type(exc).__name__, 'message': str(exc)})
        raise
    record = {'result': result, 'receipt': receipt, 'scope': SCOPE}
    write_once(directory/'result.json', record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'check', 'bind-source', 'submit', 'collect'))
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--bundle', type=Path)
    args = parser.parse_args()
    if args.command == 'prepare':
        if args.bundle is None:
            parser.error('--bundle is required for prepare')
        value = prepare(args.run_dir, args.bundle)
    else:
        value = globals()[args.command.replace('-', '_')](args.run_dir)
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
