"""AG-only smoke dispatch using the already deployed and verified cloud bundle."""
import argparse
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest

ROOT = Path(__file__).resolve().parents[3]
BUNDLE_ID = '188d41bd41447fa4647d689a'
MANIFEST_HASH = '188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a'
RUN_ID = 'cpu-mount-20261129-201223'
CPU_FUNCTION = 'fu-O4N52KjXa9x8FWLc9H4EeP'
CONFIG_NAME = 'cm4-native-smoke4-20261129.json'
CONFIG = {'version': 'cm4-cloud-continuation-launch-v1', 'allow_provider_execution': True,
          'fresh_case_restart_authorized': False, 'manifest_sha256': MANIFEST_HASH}
SCOPE = {'controller_max_calls': 4, 'embedding_max_calls': 0, 'reranker_max_calls': 0,
         'materialization': False, 'automatic_retry': False}


def validate_local():
    manifest = read_json(ROOT/'cache/cm4-modal-overlay-20261129-mountfix/manifest.json')
    if digest(ROOT/'cache/cm4-modal-overlay-20261129-mountfix/manifest.json') != MANIFEST_HASH:
        raise ValueError('Frozen bundle manifest changed')
    for name, expected in manifest['code'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Source changed from deployed smoke4 defaults: '+name)
    record = read_json(ROOT/'cache/cm4-modal-launch-mount-20261129-201223/result.json')
    result = record['result']
    if (result['bundle_id'] != BUNDLE_ID or result['run_id'] != RUN_ID
            or result['result']['status'] != 'PASS_CLOUD_CONTINUATION_PREFLIGHT'
            or result['result']['manifest_sha256'] != MANIFEST_HASH
            or result['result']['provider_calls'] != 0):
        raise ValueError('Saved cloud preflight binding differs')
    return manifest


def prepare(directory):
    directory = Path(directory)
    validate_local()
    if directory.exists():
        raise ValueError('Smoke directory already exists; inspect, never re-prepare')
    write_once(directory/'launch-config.json', CONFIG)
    plan = {'version': 'cm4-cloud-native-smoke4-dispatch-v1', 'bundle_id': BUNDLE_ID,
            'run_id': RUN_ID, 'manifest_sha256': MANIFEST_HASH, 'config_relative': CONFIG_NAME,
            'config_sha256': digest(directory/'launch-config.json'), 'scope': SCOPE,
            'preflight_call_id': 'fc-01M8KQ0TN1CTK5MVTTN0FBSBQ7',
            'native_job_is_new_child_of_original_prefix': True,
            'new_case_restart': False, 'provider_calls_so_far': 0}
    write_once(directory/'plan.json', plan)
    return plan


def check(directory):
    validate_local()
    directory = Path(directory)
    plan = read_json(directory/'plan.json')
    if (plan['bundle_id'] != BUNDLE_ID or plan['run_id'] != RUN_ID or plan['scope'] != SCOPE
            or plan['manifest_sha256'] != MANIFEST_HASH or plan['config_relative'] != CONFIG_NAME
            or read_json(directory/'launch-config.json') != CONFIG
            or digest(directory/'launch-config.json') != plan['config_sha256']):
        raise ValueError('Prepared smoke dispatch changed')
    return plan


def submit(directory):
    import modal
    directory = Path(directory)
    plan = check(directory)
    if (directory/'admission.json').exists() or (directory/'submission.json').exists():
        raise ValueError('Smoke already admitted; collect same call, never resubmit')
    owners = modal.Dict.from_name('coliee-cm4-runtime-owners-v1')
    if owners.get('global-cpu-owner') is not None:
        raise RuntimeError('Cloud owner is held; no release or submission')
    parent = read_json(ROOT/'cache/cm4-modal-overlay-20261129-mountfix/manifest.json')['parent_spec']
    grant_key = 'native-grant:'+digest(ROOT/parent)
    if owners.get(grant_key) is not None:
        raise RuntimeError('Native campaign already granted; inspect existing execution, no new dispatch')
    function = modal.Function.from_name('coliee-cm4-full-runtime-v1', 'execute').hydrate()
    if function.object_id != CPU_FUNCTION:
        raise RuntimeError('Deployed CPU function ID differs')
    # Local admission precedes all remote writes/spawn. A failed or interrupted
    # upload is inspectable; this command never automatically submits again.
    write_once(directory/'admission.json', {**plan, 'stage': 'native',
        'state': 'submission_may_be_unknown_until_call_id_saved'})
    volume = modal.Volume.from_name('coliee-cm4-runtime-input-v1')
    with volume.batch_upload(force=False) as batch:
        batch.put_file(directory/'launch-config.json', '/specs/'+CONFIG_NAME)
    write_once(directory/'config-upload.json', {'config_relative': CONFIG_NAME,
               'config_sha256': plan['config_sha256'], 'inference_calls': 0})
    call = function.spawn(BUNDLE_ID, RUN_ID, 'native', CONFIG_NAME)
    value = {'call_id': call.object_id, 'run_id': RUN_ID, 'bundle_id': BUNDLE_ID,
             'stage': 'native', 'scope': SCOPE, 'wait_policy': 'same_call_no_resend'}
    write_once(directory/'submission.json', value)
    return value


def collect(directory):
    import modal
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    directory = Path(directory)
    if (directory/'result.json').exists():
        return read_json(directory/'result.json')
    submission = read_json(directory/'submission.json')
    if submission['scope'] != SCOPE or submission['run_id'] != RUN_ID:
        raise ValueError('Foreign native submission')
    receipt = {'call_id': submission['call_id'], 'request_id': RUN_ID}
    try:
        value = ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(submission['call_id']),
                                                   receipt, component='cloud_native_smoke4')
    except BaseException as exc:
        index = len(list(directory.glob('collect-failure-*.json')))+1
        write_once(directory/f'collect-failure-{index:04d}.json', {'receipt': receipt,
            'scope': SCOPE, 'model_usage': None, 'cpu_usage': None, 'resubmission_authorized': False,
            'error_type': type(exc).__name__, 'message': str(exc)})
        raise
    result = {'result': value, 'receipt': receipt, 'scope': SCOPE}
    write_once(directory/'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'check', 'submit', 'collect'))
    parser.add_argument('--run-dir', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(globals()[args.command](args.run_dir), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
