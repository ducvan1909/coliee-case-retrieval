"""A new dispatch namespace for the proved pre-provider manifest-path failure.

Reuse the tested full dispatcher while keeping its historical plan/constants
unchanged outside each synchronous command. No old admission is cleared.
"""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
from hashlib import sha256

from pipeline_v2.reviews.cm4_cloud_full_resume_20261129 import cli as dispatcher
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, contained

TARGET_RUN = 'cpu-full-20261130-02'
CONFIG_NAME = 'cm4-full-resume-20261130-02.json'
SOURCE_HASH = '48040763fb1706b19f2844aad5a07d646d12afafd4ddc4a32b7c6e6348e81d7b'


@contextmanager
def namespace():
    previous = dispatcher.TARGET_RUN, dispatcher.CONFIG_NAME, dispatcher.inspect_source
    original_inspect = dispatcher.inspect_source
    def pinned_source(volume, template):
        result = original_inspect(volume, template)
        if result['sha256'] != SOURCE_HASH:
            raise ValueError('Original source gen20 changed after the failed no-provider attempt; no rebind')
        return result
    dispatcher.TARGET_RUN, dispatcher.CONFIG_NAME = TARGET_RUN, CONFIG_NAME
    dispatcher.inspect_source = pinned_source
    try:
        yield
    finally:
        dispatcher.TARGET_RUN, dispatcher.CONFIG_NAME, dispatcher.inspect_source = previous


def audit_downloaded_source(directory, volume):
    """Read immutable gen20 blobs and run the actual proof before paid CPU setup."""
    from pipeline_v2.experiments.cm4_modal_runtime import resume
    directory = Path(directory)
    plan = dispatcher.check(directory)
    inspection = read_json(directory/'source-inspection.json')
    config = read_json(directory/'full-launch.json')
    if inspection['sha256'] != SOURCE_HASH or config['source_contract']['source_checkpoint_sha256'] != SOURCE_HASH:
        raise ValueError('Downloaded source proof must use the original generation20 hash')
    source = directory/'source-proof-input'
    if source.exists() or (directory/'source-proof.json').exists():
        raise ValueError('Source download/proof already exists; preserve partial files and inspect, do not overwrite')
    source.mkdir()
    files = inspection['generation_metadata']['files']
    downloaded = 0
    for name, info in files.items():
        if not name.startswith('work/') or name.startswith('work/native-preview/'):
            continue
        target = contained(source, name[len('work/'):])
        target.parent.mkdir(parents=True, exist_ok=True)
        h, size = sha256(), 0
        remote = 'runs/'+config['source_contract']['source_run_id']+'/blobs/'+info['sha256']
        with target.open('xb') as stream:
            for chunk in volume.read_file(remote):
                h.update(chunk)
                stream.write(chunk)
                size += len(chunk)
        if size != info['bytes'] or h.hexdigest() != info['sha256']:
            raise ValueError('Actual source blob size/hash differs: '+name)
        downloaded += size
    manifest = read_json(Path(plan['bundle'])/'manifest.json')
    old = read_json(dispatcher.ROOT/'cache/cm4-modal-overlay-20261129-mountfix/manifest.json')
    if read_json(source/'cloud-spec.json')['code'] != old['code']:
        raise ValueError('Source cloud spec code pins differ from its sealed original manifest')
    proof = resume.inspect_restored(dispatcher.ROOT, source, manifest, config['source_contract'])
    report = {'status': 'PASS_GENUINE_GEN20_LOCAL_SOURCE_PROOF', 'source_checkpoint_sha256': SOURCE_HASH,
        'manifest_sha256': plan['manifest_sha256'], 'downloaded_bytes': downloaded,
        'source_event_count': proof['source_event_count'], 'proof': proof,
        'model_calls': 0, 'cpu_function_spawns': 0,
        'scope': 'Real source metadata/blobs inspected locally; successor rechecks them before provider effects.'}
    write_once(directory/'source-proof.json', report)
    return {'status': report['status'], 'downloaded_bytes': downloaded, 'source_event_count': proof['source_event_count'],
            'source_checkpoint_sha256': SOURCE_HASH, 'model_calls': 0, 'cpu_function_spawns': 0}


def command(name, directory, bundle=None):
    with namespace():
        if name == 'prepare':
            return dispatcher.prepare(directory, bundle)
        if name == 'bind-source':
            import modal
            dispatcher.bind_source(directory)
            return audit_downloaded_source(directory, modal.Volume.from_name('coliee-cm4-runtime-state-v1'))
        if name == 'submit':
            directory = Path(directory)
            if not (directory/'source-proof.json').is_file():
                raise RuntimeError('Genuine source proof has not passed; no CPU/provider submission')
            proof = read_json(directory/'source-proof.json')
            plan = dispatcher.check(directory)
            if (proof['status'] != 'PASS_GENUINE_GEN20_LOCAL_SOURCE_PROOF'
                    or proof['source_checkpoint_sha256'] != SOURCE_HASH
                    or proof['manifest_sha256'] != plan['manifest_sha256'] or proof['source_event_count'] != 887):
                raise RuntimeError('Genuine source proof binding changed; no submission')
        return getattr(dispatcher, name.replace('-', '_'))(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'check', 'bind-source', 'submit', 'collect'))
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--bundle', type=Path)
    args = parser.parse_args()
    if args.command == 'prepare' and args.bundle is None:
        parser.error('--bundle is required for prepare')
    print(json.dumps(command(args.command, args.run_dir, args.bundle), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
