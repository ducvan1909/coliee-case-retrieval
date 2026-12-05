"""Local prepare and explicit AG upload/submit commands; no implicit remote work."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from .bundle import archive_source, digest, prepare_bundle, prepare_update, read_json, write_once

APP_NAME = 'coliee-cm4-full-runtime-v1'
INPUT_VOLUME = 'coliee-cm4-runtime-input-v1'


def upload(bundle, *, reuse_bundle=None):
    import modal
    bundle = Path(bundle).resolve()
    manifest = read_json(bundle/'manifest.json')
    if manifest['archive'] != 'bundle.tar':
        raise ValueError('A fully packed bundle is required')
    archive = archive_source(bundle)
    pointer = None
    if reuse_bundle is not None:
        from .archive_reference import reference
        pointer = reference(manifest, reuse_bundle)
        write_once(bundle/'archive-reference.json', pointer)
    bundle_id = digest(bundle/'manifest.json')[:24]
    volume = modal.Volume.from_name(INPUT_VOLUME)
    with volume.batch_upload(force=False) as batch:
        batch.put_file(bundle/'manifest.json', '/bundles/'+bundle_id+'/manifest.json')
        if pointer is None:
            batch.put_file(archive, '/bundles/'+bundle_id+'/bundle.tar')
        else:
            batch.put_file(bundle/'archive-reference.json', '/bundles/'+bundle_id+'/archive-reference.json')
        if manifest.get('layer'):
            batch.put_file(bundle/'base-manifest.json', '/bundles/'+bundle_id+'/base-manifest.json')
            batch.put_file(bundle/'overlay.tar', '/bundles/'+bundle_id+'/overlay.tar')
    result = {'bundle_id': bundle_id, 'manifest_sha256': digest(bundle/'manifest.json'),
              'bytes': manifest['total_bytes'], 'provider_calls': 0, 'remote_upload': True,
              'archive_reused_from': reuse_bundle,
              'archive_upload_bytes': 0 if pointer else archive.stat().st_size}
    write_once(bundle/'upload.json', result)
    return result


def submit(bundle_id, run_id, directory, *, stage='rehearsal'):
    import modal
    from pipeline_v2.deployments.modal_cm4_runtime.app import identifier
    identifier(bundle_id)
    identifier(run_id)
    if stage not in ('rehearsal', 'continuation-preflight'):
        raise ValueError('This command authorizes only zero-provider CPU stages')
    directory = Path(directory)
    if directory.exists():
        raise ValueError('Launch directory exists: inspect its same call, never resubmit')
    write_once(directory/'admission.json', {'bundle_id': bundle_id, 'run_id': run_id,
        'stage': stage, 'gpu_provider_calls_authorized': 0,
        'state': 'spawn_may_be_unknown_until_submission_recorded'})
    function = modal.Function.from_name(APP_NAME, 'execute')
    call = function.spawn(bundle_id, run_id, stage)
    value = {'call_id': call.object_id, 'bundle_id': bundle_id, 'run_id': run_id,
             'stage': stage, 'wait_policy': 'same_call_no_resend'}
    write_once(directory/'submission.json', value)
    return value


def collect(directory):
    import modal
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    directory = Path(directory)
    if (directory/'result.json').exists():
        return read_json(directory/'result.json')
    submission = read_json(directory/'submission.json')
    call = modal.FunctionCall.from_id(submission['call_id'])
    receipt = {'request_id': submission['run_id'], 'call_id': submission['call_id']}
    try:
        value = ModalQwenTransport._wait_for_result(call, receipt, component='cloud_cpu_rehearsal')
    except BaseException as exc:
        ordinal = len(list(directory.glob('collect-failure-*.json')))+1
        write_once(directory/f'collect-failure-{ordinal:04d}.json',
                   {'receipt': receipt, 'error_type': type(exc).__name__,
                    'message': str(exc), 'call_id': submission['call_id'],
                    'gpu_model_calls_authorized': 0, 'cpu_usage': None,
                    'resubmission_authorized': False})
        raise
    write_once(directory/'result.json', {'result': value, 'receipt': receipt})
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('prepare')
    prepare.add_argument('--root', type=Path, default=Path.cwd())
    prepare.add_argument('--output', type=Path, required=True)
    prepare.add_argument('--pack', action='store_true')
    update = commands.add_parser('prepare-update')
    update.add_argument('--root', type=Path, default=Path.cwd())
    update.add_argument('--base-manifest', type=Path, required=True)
    update.add_argument('--expected-base-sha256', required=True)
    update.add_argument('--output', type=Path, required=True)
    up = commands.add_parser('upload')
    up.add_argument('--bundle', type=Path, required=True)
    up.add_argument('--reuse-bundle', help='Reuse the tar physically present in this uploaded bundle ID')
    sub = commands.add_parser('submit-rehearsal')
    sub.add_argument('--bundle-id', required=True)
    sub.add_argument('--run-id', required=True)
    sub.add_argument('--launch-dir', type=Path, required=True)
    cont = commands.add_parser('submit-continuation-preflight')
    cont.add_argument('--bundle-id', required=True)
    cont.add_argument('--run-id', required=True)
    cont.add_argument('--launch-dir', type=Path, required=True)
    poll = commands.add_parser('collect')
    poll.add_argument('--launch-dir', type=Path, required=True)
    args = p.parse_args()
    if args.command == 'prepare':
        result = prepare_bundle(args.root, args.output, pack=args.pack)
    elif args.command == 'prepare-update':
        result = prepare_update(args.root, args.base_manifest, args.output,
                                expected_base_sha256=args.expected_base_sha256)
    elif args.command == 'upload':
        result = upload(args.bundle, reuse_bundle=args.reuse_bundle)
    elif args.command == 'submit-rehearsal':
        result = submit(args.bundle_id, args.run_id, args.launch_dir)
    elif args.command == 'submit-continuation-preflight':
        result = submit(args.bundle_id, args.run_id, args.launch_dir, stage='continuation-preflight')
    else:
        result = collect(args.launch_dir)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
