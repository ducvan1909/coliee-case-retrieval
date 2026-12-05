"""Explicit one-successor recovery of the sealed preempted run, never a restart."""
from pathlib import Path
import shutil
import uuid

from .checkpoints import Checkpoints
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, digest, read_json, write_once
from pipeline_v2.experiments.cm4_modal_runtime import recovery

VERSION = 'cm4-cloud-recovery-launch-v1'
TARGET = 'cpu-recovery-20261130-01'


def validate_config(config, manifest_hash, run_id):
    keys = {'version', 'manifest_sha256', 'target_run_id', 'allow_provider_execution',
        'fresh_case_restart_authorized', 'source_contract', 'max_new_controller_calls',
        'allow_materialization', 'source_native_grant', 'source_successor_grant', 'evidence_relative'}
    if (set(config) != keys or config['version'] != VERSION or config['manifest_sha256'] != manifest_hash
            or config['target_run_id'] != run_id or run_id != TARGET
            or config['allow_provider_execution'] is not True or config['fresh_case_restart_authorized'] is not False
            or config['max_new_controller_calls'] != 1029 or config['allow_materialization'] is not True):
        raise ValueError('Recovery config differs from the exact bounded scope')
    contract = config['source_contract']
    if (contract.get('version') != recovery.SOURCE_VERSION
            or contract.get('source_checkpoint_sha256') != recovery.known.GENERATION_SHA
            or contract.get('source_manifest_sha256') != recovery.known.MANIFEST_SHA
            or contract.get('source_run_id') != recovery.known.RUN_ID
            or contract.get('source_generation') != 377 or contract.get('source_event_count') != 1190
            or contract.get('request_id') != recovery.known.REQUEST_ID
            or contract.get('call_id') != recovery.known.GPU_CALL):
        raise ValueError('Recovery source identity differs')
    successor = config['source_successor_grant']
    if (successor.get('target_run_id') != recovery.known.RUN_ID
            or successor.get('target_manifest_sha256') != recovery.known.MANIFEST_SHA
            or successor.get('source_native_grant') != config['source_native_grant']
            or successor.get('allowance_reset') is not False):
        raise ValueError('Source successor lineage differs')
    from .checkpoints import safe_relative
    safe_relative(config['evidence_relative'])
    return config


def claim_recovery(owners, parent_sha, config, proof):
    if (owners.get('native-grant:'+parent_sha) != config['source_native_grant']
            or owners.get('native-successor:'+parent_sha) != config['source_successor_grant']):
        raise RuntimeError('Original grants changed; no new recovery allowance')
    key = 'native-recovery:'+config['source_contract']['source_checkpoint_sha256']
    value = {'version': VERSION, 'target_run_id': config['target_run_id'],
        'target_manifest_sha256': config['manifest_sha256'], 'source_contract': config['source_contract'],
        'recovery_id': proof['reconciliation_fields']['recovery']['recovery_id'],
        'controller_baseline': proof['controller_baseline'], 'allowance_reset': False}
    if not owners.put(key, value, skip_if_exists=True):
        raise RuntimeError('Source checkpoint already granted a recovery; never relaunch')
    return {'key': key, 'value': value}


def carry_helpers(source_work, workdir):
    """Only the paid helper journal/cache becomes active; old controller effects stay archived."""
    source_work, workdir = Path(source_work), Path(workdir)
    for name in ('helper-rpc', 'waves'):
        shutil.copytree(source_work/name, workdir/name)
    for name in ('helper-allowance.json', 'helper-allowance.json.sha256'):
        shutil.copyfile(source_work/name, workdir/name)
    # Preserve controller diagnostics and unresolved effect76 as historical,
    # outside the new effect journal. The reconciliation proof links that call.
    for name in ('effects', 'native/raw_requests'):
        shutil.copytree(source_work/name, workdir/'source-archive'/name)
    for name in ('stage-failure-0001.json', 'cloud-spec.json'):
        shutil.copyfile(source_work/name, workdir/'source-archive'/name)


def execute_recovery(bundle_id, run_id, spec_relative, *, manifest_path, manifest,
                     owners, commit, scratch_factory, failure_factory,
                     inputs_root=Path('/inputs'), state_root=Path('/state')):
    from .resume_service import verified_source_checkpoint
    from .qdrant_service import sidecar, verify_snapshot_database
    from .app import check_scratch_space
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot, data_binding
    from pipeline_v2.experiments.cm4_modal_runtime import runtime
    config = validate_config(read_json(contained(inputs_root, 'specs/'+spec_relative)), digest(manifest_path), run_id)
    contract = config['source_contract']
    old_manifest_path = contained(inputs_root, 'bundles/'+contract['source_bundle_id']+'/manifest.json')
    if digest(old_manifest_path) != recovery.known.MANIFEST_SHA or data_binding(read_json(old_manifest_path)) != data_binding(manifest):
        raise ValueError('Recovery changed source manifest or retrieval data')
    owner = {'run_id': run_id, 'bundle_id': bundle_id, 'stage': 'recover-native', 'nonce': uuid.uuid4().hex}
    if not owners.put('global-cpu-owner', owner, skip_if_exists=True):
        raise RuntimeError('CPU owner held; recovery cannot start')
    success = False
    try:
        with scratch_factory(run_id) as temporary:
            scratch = Path(temporary)
            check_scratch_space(scratch, manifest)
            root = extract_bundle(resolve_archive(Path(manifest_path).parent, inputs_root), scratch/'root', manifest_path)
            mutable_m3 = root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
            if mutable_m3.exists():
                shutil.move(str(mutable_m3), scratch/'historical_m3')
            envelope = scratch/'source'
            source_work = envelope/'restored/work'
            source_meta = verified_source_checkpoint(state_root, source_work, envelope/'restored/m3_runtime', contract)
            source_gen = contained(state_root, 'runs/'+contract['source_run_id']+'/generations/00000000000000000377.json')
            envelope.mkdir(exist_ok=True)
            shutil.copyfile(source_gen, envelope/'generation.json')
            shutil.copyfile(source_gen.with_suffix('.sha256'), envelope/'generation.sha256')
            shutil.copyfile(old_manifest_path, envelope/'source-manifest.json')
            shutil.copytree(contained(inputs_root, 'specs/'+config['evidence_relative']), envelope/'gpu')
            proof = recovery.inspect_source(root, source_work, envelope/'source-manifest.json', contract)
            target = contained(state_root, 'runs/'+run_id)
            if target.exists() and any(target.iterdir()):
                raise RuntimeError('Recovery target already contains state; no relaunch')
            workdir = scratch/'work'
            workdir.mkdir()
            mutable_m3.mkdir(parents=True)
            carry_helpers(source_work, workdir)
            # Keep recovered raw and its source metadata in the new checkpoint,
            # rather than leaving the only copy in disposable scratch paths.
            evidence = workdir/'recovery-evidence'
            evidence.mkdir()
            for name in ('generation.json', 'generation.sha256', 'source-manifest.json'):
                shutil.copyfile(envelope/name, evidence/name)
            shutil.copytree(envelope/'gpu', evidence/'gpu')
            checkpoint = Checkpoints(target, {'work':workdir, 'm3_runtime':mutable_m3}, commit,
                {'bundle_sha256':digest(manifest_path),'run_id':run_id})
            with failure_factory(workdir, checkpoint, scratch/'qdrant/server.log'):
                hit = find_verified_snapshot(manifest, inputs_root, state_root, commit=commit)
                if hit is None:
                    raise RuntimeError('Recovery requires the existing verified snapshot; no reingest')
                with sidecar(scratch/'qdrant', snapshot=hit['path'], collection=manifest['retrieval']['collection']):
                    verify_snapshot_database(manifest)
                    spec = recovery.recovered_spec(root, manifest_path, workdir, source_work, contract, authorized=True,
                        raw_path=evidence/'gpu/provider-result.json', source_manifest_path=evidence/'source-manifest.json')
                    spec_path = workdir/'cloud-spec.json'
                    write_once(spec_path, spec)
                    grant = claim_recovery(owners, manifest['files'][manifest['parent_spec']]['sha256'], config, proof)
                    write_once(workdir/'recovery-ready.json', {'status':'PASS_CLOUD_RECOVERY_SOURCE',
                        'manifest_sha256':digest(manifest_path), 'source_checkpoint_sha256':contract['source_checkpoint_sha256'],
                        'source_generation':source_meta, 'grant':grant, 'provider_calls':0})
                    checkpoint.write('recovery_initialized_before_provider')
                    result = runtime.run_native(root, manifest_path, spec_path, workdir, checkpoint.write,
                        max_new_controller_calls=1029, allow_materialization=True)
            success = True
            return {'bundle_id':bundle_id,'run_id':run_id,'stage':'recover-native','result':result,
                'recovery_source':contract,'allowance_reset':False}
    finally:
        if success:
            if owners.get('global-cpu-owner') != owner:
                raise RuntimeError('Recovery owner changed')
            owners.pop('global-cpu-owner')
