"""AG read-only recovery evidence: observe the same GPU call and export gen377.

No .spawn/.remote, cancellation, owner/grant mutation, ledger change or action dispatch.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, read_json, write_once, digest

RUN_ID = 'cpu-full-20261130-02'
CPU_CALL = 'fc-01M8M648MMYK2SQ1VFP47NGWF1'
GPU_CALL = 'fc-01M8MB3VT4B96TA1X6JNY0T9SQ'
REQUEST_ID = 'ca87bd951d5ca6d700ac778c0ce2d67f9a3f70085615f1890ff21fa475b3c4e1'
GENERATION_SHA = 'ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0'
MANIFEST_SHA = 'da6553107619334162a0581726832f0da63c2da24cd272ec004e70dd0e9f41bc'


def observe_gpu(directory, call, wait):
    directory = Path(directory)
    if directory.exists():
        raise ValueError('GPU observation directory exists; preserve evidence, do not overwrite')
    receipt = {'request_id': REQUEST_ID, 'call_id': GPU_CALL}
    write_once(directory/'observation.json', {'call_id': GPU_CALL, 'request_id': REQUEST_ID,
        'operation': 'get_existing_call_only', 'new_inference_calls': 0, 'dispatch_authorized': False})
    start = perf_counter()
    try:
        raw = wait(call, receipt, component='preemption_existing_gpu_result')
    except Exception as exc:
        value = {'status': 'EXISTING_CALL_RESULT_UNAVAILABLE', 'receipt': receipt,
            'error_type': type(exc).__name__, 'message': str(exc), 'model_usage': None,
            'elapsed_seconds': perf_counter()-start, 'new_inference_calls': 0,
            'resubmission_authorized': False}
        write_once(directory/'failure.json', value)
        return value
    write_once(directory/'provider-result.json', raw)
    raw_path = directory/'provider-result.json'
    result = {'status': 'CAPTURED_EXISTING_GPU_RESULT_NOT_DISPATCHED', 'receipt': receipt,
        'raw_sha256': sha256(raw_path.read_bytes()).hexdigest(),
        'elapsed_seconds': perf_counter()-start, 'new_inference_calls': 0,
        'model_or_action_validation': 'pending against sealed gen377 request/manifest',
        'dispatch_authorized': False}
    write_once(directory/'result.json', result)
    return result


def export_checkpoint(directory, volume, *, workers=4, resume=False):
    directory = Path(directory)
    if directory.exists() and not resume:
        raise ValueError('Checkpoint export exists; preserve partial files and inspect, never overwrite')
    if resume and not directory.is_dir():
        raise ValueError('Resume requires the existing partial export directory')
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError('Use one to four read-only download workers')
    prefix = 'runs/'+RUN_ID
    entries = volume.listdir(prefix+'/generations')
    ordinals = [int(Path(entry.path).stem) for entry in entries
                if Path(entry.path).suffix == '.json' and Path(entry.path).stem.isdigit()]
    if not ordinals or max(ordinals) != 377:
        raise ValueError('Latest checkpoint is not377; no rewind or automatic rebinding')
    relative = prefix+'/generations/00000000000000000377.json'
    raw = b''.join(volume.read_file(relative))
    seal = b''.join(volume.read_file(relative[:-5]+'.sha256')).decode('ascii').strip()
    if sha256(raw).hexdigest() != GENERATION_SHA or seal != GENERATION_SHA:
        raise ValueError('Generation377 manifest/seal differs')
    meta = json.loads(raw)
    if (meta['ordinal'] != 377 or meta['version'] != 'cm4-cloud-checkpoint-v1'
            or meta['binding'] != {'bundle_sha256': MANIFEST_SHA, 'run_id': RUN_ID}):
        raise ValueError('Generation377 identity differs')
    if resume:
        if ((directory/'generation.json').is_symlink() or (directory/'generation.sha256').is_symlink()
                or (directory/'generation.json').read_bytes() != raw
                or (directory/'generation.sha256').read_text(encoding='ascii').strip() != seal):
            raise ValueError('Partial export belongs to a different/corrupt generation; never overwrite')
    else:
        directory.mkdir(parents=True)
        with (directory/'generation.json').open('xb') as stream:
            stream.write(raw)
        with (directory/'generation.sha256').open('x', encoding='ascii') as stream:
            stream.write(seal)
    start = perf_counter()
    restored = directory/'restored'
    if restored.is_symlink():
        raise ValueError('Restored export root cannot be a symlink')
    restored.mkdir(exist_ok=True)
    planned = []
    # On Windows, resolving a not-yet-existing parent while another thread
    # creates it can yield a different long-path prefix in Python 3.12. Plan
    # and create the whole directory tree serially, before any pool task starts.
    for name, info in meta['files'].items():
        if name.split('/')[0] not in ('work', 'm3_runtime'):
            raise ValueError('Unexpected checkpoint root')
        target = contained(restored, name)
        if (not isinstance(info['sha256'], str) or len(info['sha256']) != 64
                or any(c not in '0123456789abcdef' for c in info['sha256'])
                or type(info['bytes']) is not int or info['bytes'] < 0):
            raise ValueError('Invalid blob descriptor')
        planned.append((name, info, target))
    for _, _, target in planned:
        target.parent.mkdir(parents=True, exist_ok=True)
    for name, _, target in planned:
        if contained(restored, name) != target:
            raise ValueError('Planned path changed after directory preparation')
    existing, missing = [], []
    expected_names = set(meta['files'])
    for path in restored.rglob('*'):
        if path.is_symlink():
            raise ValueError('Partial export contains a symlink')
        if path.is_file() and path.relative_to(restored).as_posix() not in expected_names:
            raise ValueError('Partial export has an unlisted file; inspect without deleting it')
    for item in planned:
        name, info, target = item
        if target.exists():
            if not target.is_file() or target.stat().st_size != info['bytes'] or digest(target) != info['sha256']:
                raise ValueError('Existing partial file differs; preserve without overwriting: '+name)
            existing.append(info['bytes'])
        else:
            missing.append(item)
    ordinal = len(list(directory.glob('resume-admission-*.json')))+1
    if resume:
        write_once(directory/f'resume-admission-{ordinal:04d}.json', {
            'generation_sha256': GENERATION_SHA, 'verified_existing_files': len(existing),
            'missing_files': len(missing), 'new_inference_calls': 0, 'overwrite_authorized': False})
    def download(item):
        name, info, target = item
        # No path resolution or mkdir inside worker threads. Exclusive create
        # also refuses a file that appears after the serial verification.
        h, size = sha256(), 0
        with target.open('xb') as stream:
            for chunk in volume.read_file(prefix+'/blobs/'+info['sha256']):
                stream.write(chunk)
                h.update(chunk)
                size += len(chunk)
        if h.hexdigest() != info['sha256'] or size != info['bytes']:
            raise ValueError('Checkpoint blob changed: '+name)
        return size
    try:
        # Only downloads run in parallel; source Volume remains read-only.
        with ThreadPoolExecutor(max_workers=workers) as pool:
            sizes = list(pool.map(download, missing))
    except Exception as exc:
        failure_name = f'resume-failure-{ordinal:04d}.json' if resume else 'failure.json'
        write_once(directory/failure_name, {'error_type': type(exc).__name__, 'message': str(exc),
            'source_unchanged': True, 'new_inference_calls': 0, 'elapsed_seconds': perf_counter()-start})
        raise
    result = {'status': 'EXPORTED_SEALED_GEN377_ALL_FILES', 'run_id': RUN_ID,
        'generation_sha256': GENERATION_SHA, 'files': len(existing)+len(sizes), 'bytes': sum(existing)+sum(sizes),
        'verified_existing_files': len(existing), 'downloaded_files': len(sizes),
        'downloaded_bytes': sum(sizes), 'resumed_partial_export': bool(resume),
        'elapsed_seconds': perf_counter()-start, 'read_workers': workers,
        'new_inference_calls': 0, 'cpu_function_spawns': 0, 'source_modified': False,
        'resume_or_dispatch_authorized': False}
    result_name = f'resume-result-{ordinal:04d}.json' if resume else 'result.json'
    write_once(directory/result_name, result)
    return result


def main():
    import modal
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('observe-gpu', 'export-checkpoint'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--resume', action='store_true', help='Verify existing files and download only missing ones; never overwrite')
    args = parser.parse_args()
    if args.command == 'observe-gpu':
        value = observe_gpu(args.output, modal.FunctionCall.from_id(GPU_CALL), ModalQwenTransport._wait_for_result)
    else:
        value = export_checkpoint(args.output, modal.Volume.from_name('coliee-cm4-runtime-state-v1'), workers=args.workers,
                                  resume=args.resume)
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
