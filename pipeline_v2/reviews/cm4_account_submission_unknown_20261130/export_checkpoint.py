"""AG-only read-only export of gen88 after an uncertain controller submission.

This module never submits/cancels a function, mutates a Volume/Dict, changes a
profile, dispatches an action or infers an action outcome from trace output.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, digest, write_once


@dataclass(frozen=True)
class Source:
    profile: str = 'vanmmm400'
    workspace: str = 'vanmmm400'
    environment: str = 'main'
    run_id: str = 'cpu-account-vanmmm400-20261130-01'
    cpu_call_id: str = 'fc-01M8NKD0RB3AFSB1VXYZ7C71G6'
    generation: int = 88
    generation_sha256: str = '44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444'
    bundle_sha256: str = 'f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a'
    files: int = 5140
    bytes: int = 1149283953


SOURCE = Source()
VOLUME = 'coliee-cm4-runtime-state-v1'
DEFAULT_OUTPUT = Path('cache/cm4-account-unknown-gen88-20261130')
REPORTED_LAST_REQUEST = '31a15d6dcb71916526cfaa2d92d57d56b249218a60a8dd10f692a39b40ec89b5'
REPORTED_LAST_GPU_CALL = None


def require_source_profile(profile=None, environ=None):
    """Match the SDK/CLI effective profile without exposing any credentials."""
    environ = os.environ if environ is None else environ
    if any(name in environ for name in ('MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET')):
        raise ValueError('Credential environment overrides are present; use the pinned source profile without token overrides')
    if profile is None:
        # SDK1.5.3 CLI `modal profile current` prints this same effective value;
        # it includes MODAL_PROFILE, unlike _config_active_profile(). No RPC.
        from modal.config import _profile
        profile = _profile
    if profile != SOURCE.profile:
        raise ValueError('Effective Modal profile is not the pinned source profile vanmmm400')
    if environ.get('MODAL_ENVIRONMENT') and environ['MODAL_ENVIRONMENT'] != SOURCE.environment:
        raise ValueError('Environment override differs from pinned main environment')
    return profile


def require_source_identity(profile, workspace, environment, environ=None):
    require_source_profile(profile, environ)
    if workspace != SOURCE.workspace or environment != SOURCE.environment:
        raise ValueError('Authenticated source workspace/environment differs from vanmmm400/main')
    return {'profile': profile, 'workspace': workspace, 'environment': environment}


def _source_metadata(volume, source):
    prefix = 'runs/'+source.run_id
    entries = volume.listdir(prefix+'/generations')
    ordinals = [int(Path(entry.path).stem) for entry in entries
                if Path(entry.path).suffix == '.json' and Path(entry.path).stem.isdigit()]
    if not ordinals or max(ordinals) != source.generation:
        raise ValueError('Source latest generation differs; no rewind or automatic rebinding')
    relative = f'{prefix}/generations/{source.generation:020d}.json'
    raw = b''.join(volume.read_file(relative))
    seal = b''.join(volume.read_file(relative[:-5]+'.sha256')).decode('ascii').strip()
    if sha256(raw).hexdigest() != source.generation_sha256 or seal != source.generation_sha256:
        raise ValueError('Source generation hash/seal differs')
    meta = json.loads(raw)
    if (meta.get('version') != 'cm4-cloud-checkpoint-v1' or meta.get('ordinal') != source.generation
            or meta.get('binding') != {'bundle_sha256':source.bundle_sha256,'run_id':source.run_id}
            or not isinstance(meta.get('files'), dict) or len(meta['files']) != source.files):
        raise ValueError('Source generation identity or inventory count differs')
    total = 0
    for name, info in meta['files'].items():
        if not isinstance(name, str) or not isinstance(info, dict):
            raise ValueError('Invalid checkpoint file descriptor')
        value, count = info.get('sha256'), info.get('bytes')
        if (not isinstance(value, str) or len(value) != 64
                or any(c not in '0123456789abcdef' for c in value)
                or type(count) is not int or count < 0):
            raise ValueError('Invalid checkpoint blob hash/size')
        total += count
    if total != source.bytes:
        raise ValueError('Source inventory byte total differs')
    return prefix, raw, seal, meta


def _next_attempt(directory):
    numbers = [int(path.stem.rsplit('-',1)[-1]) for path in directory.glob('resume-admission-*.json')
               if path.stem.rsplit('-',1)[-1].isdigit()]
    return max(numbers, default=0)+1


def export_checkpoint(directory, volume, *, workers=4, resume=False, source=SOURCE, reported_last_request=None):
    """Verify/skip valid local bytes and download only missing source blobs.

    The `source` argument exists for offline fixtures. CLI always uses SOURCE.
    Existing corrupt files are preserved and rejected, never overwritten.
    """
    directory = Path(directory)
    if type(workers) is not int or not 1 <= workers <= 4:
        raise ValueError('Use one to four read-only download workers')
    if directory.is_symlink():
        raise ValueError('Export directory cannot be a symlink')
    if directory.exists() and not resume:
        raise ValueError('Export already exists; preserve it and use explicit --resume only after inspection')
    if resume and not directory.is_dir():
        raise ValueError('Resume requires an existing partial export directory')
    start = perf_counter()
    # Read-only validation before creating a fresh local export. Failures here
    # leave source unchanged and are recorded in the caller stdout/stderr only.
    prefix, raw, seal, meta = _source_metadata(volume, source)
    if not resume:
        directory.mkdir(parents=True)
        with (directory/'generation.json').open('xb') as stream:
            stream.write(raw)
        with (directory/'generation.sha256').open('x',encoding='ascii') as stream:
            stream.write(seal)
    ordinal = _next_attempt(directory) if resume else None
    label = f'resume-admission-{ordinal:04d}.json' if resume else 'admission.json'
    write_once(directory/label, {'operation':'export_read_only_checkpoint', 'source_profile':source.profile,
        'source_run_id':source.run_id,'source_cpu_call_id':source.cpu_call_id,
        'source_workspace':source.workspace,'source_environment':source.environment,
        'source_generation':source.generation,'source_generation_sha256':source.generation_sha256,
        'source_bundle_sha256':source.bundle_sha256,'expected_files':source.files,'expected_bytes':source.bytes,
        'read_workers':workers,'explicit_resume':bool(resume),'new_inference_calls':0,
        'cpu_function_spawns':0,'source_modified':False,'source_write_operations':0,'overwrite_authorized':False})
    existing, missing = [], []
    try:
        if resume:
            metadata, seal_path = directory/'generation.json', directory/'generation.sha256'
            if (metadata.is_symlink() or seal_path.is_symlink() or metadata.read_bytes() != raw
                    or seal_path.read_text(encoding='ascii').strip() != seal):
                raise ValueError('Existing partial export belongs to a different/corrupt generation; no rebinding')
        restored = directory/'restored'
        if restored.is_symlink():
            raise ValueError('Restored export root cannot be a symlink')
        restored.mkdir(exist_ok=True)
        planned = []
        # Resolve ALL paths and create ALL directories serially. In particular,
        # Windows resolve/mkdir must not race inside download worker threads.
        for name, info in meta['files'].items():
            if name.split('/')[0] not in ('work','m3_runtime'):
                raise ValueError('Unexpected checkpoint root')
            planned.append((name,info,contained(restored,name)))
        for _, _, target in planned:
            target.parent.mkdir(parents=True,exist_ok=True)
        for name, _, target in planned:
            if contained(restored,name) != target:
                raise ValueError('Planned export path changed after directory preparation')
        for path in restored.rglob('*'):
            if path.is_symlink():
                raise ValueError('Partial export contains a symlink')
            if path.is_file() and path.relative_to(restored).as_posix() not in meta['files']:
                raise ValueError('Partial export contains an unlisted file; preserve and inspect')
        for item in planned:
            name, info, target = item
            if target.exists():
                if not target.is_file() or target.stat().st_size != info['bytes'] or digest(target) != info['sha256']:
                    raise ValueError('Existing local file is corrupt/partial; preserve without overwriting: '+name)
                existing.append(info['bytes'])
            else:
                missing.append(item)

        def download(item):
            name, info, target = item
            result, size = sha256(), 0
            # No contained/resolve/mkdir in worker threads; exclusive creation
            # refuses an unexpected file even after the serial preflight.
            with target.open('xb') as stream:
                for chunk in volume.read_file(prefix+'/blobs/'+info['sha256']):
                    stream.write(chunk)
                    result.update(chunk)
                    size += len(chunk)
            if result.hexdigest() != info['sha256'] or size != info['bytes']:
                raise ValueError('Downloaded blob differs: '+name)
            return size

        with ThreadPoolExecutor(max_workers=workers) as pool:
            sizes = list(pool.map(download,missing))
        # A sealed generation is immutable, but migration must not silently
        # proceed from an older tip if the original run resumed meanwhile.
        _, final_raw, final_seal, _ = _source_metadata(volume,source)
        if final_raw != raw or final_seal != seal:
            raise ValueError('Source generation changed during export; preserve files and inspect')
    except Exception as exc:
        name = f'resume-failure-{ordinal:04d}.json' if resume else 'failure.json'
        write_once(directory/name, {'status':'EXPORT_FAILED_NO_SOURCE_WRITES','error_type':type(exc).__name__,
            'message':str(exc),'source_run_id':source.run_id,'source_generation_sha256':source.generation_sha256,
            'elapsed_seconds':perf_counter()-start,'source_modified':False,'source_write_operations':0,'new_inference_calls':0,
            'cpu_function_spawns':0,'overwrite_authorized':False,'semantic_resume_authorized':False})
        raise
    result = {'status':f'EXPORTED_SEALED_GEN{source.generation}_ALL_FILES','source_profile':source.profile,
        'source_run_id':source.run_id,'source_cpu_call_id':source.cpu_call_id,
        'source_workspace':source.workspace,'source_environment':source.environment,
        'generation':source.generation,'generation_sha256':source.generation_sha256,
        'source_bundle_sha256':source.bundle_sha256,'files':len(existing)+len(sizes),
        'bytes':sum(existing)+sum(sizes),'verified_existing_files':len(existing),
        'downloaded_files':len(sizes),'downloaded_bytes':sum(sizes),'resumed_partial_export':bool(resume),
        'elapsed_seconds':perf_counter()-start,'read_workers':workers,'source_modified':False,
        'source_write_operations':0,'latest_verified_at_start_and_end':True,
        'new_inference_calls':0,'cpu_function_spawns':0,'semantic_resume_authorized':False,
        'reported_last_request_unvalidated':{'request_id':REPORTED_LAST_REQUEST,
            'call_id':REPORTED_LAST_GPU_CALL,'expected_input_tokens':2325,'output_token_cap':1024,
            'provider_usage':None,'submission_outcome':'unknown_without_call_id',
            'resend_authorized':False,'ledger_and_action_state':'pending offline inspection; do not resend'},
        'integrity_scope':'exported bytes match sealed generation; no replay, receipt reconciliation or semantic validation'}
    if reported_last_request is not None:
        result['reported_last_request_unvalidated']=reported_last_request
    label = f'resume-result-{ordinal:04d}.json' if resume else 'result.json'
    write_once(directory/label,result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--resume',action='store_true')
    args = parser.parse_args()
    profile = require_source_profile()
    import modal
    workspace = modal.Workspace.from_context().hydrate().name
    environment = modal.environments.Environment.from_name(SOURCE.environment).hydrate().name
    require_source_identity(profile, workspace, environment)
    result = export_checkpoint(args.output,modal.Volume.from_name(VOLUME,environment_name=SOURCE.environment),workers=args.workers,resume=args.resume)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
