"""Configured one-case coordinator with durable grants; no legacy target literals."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
from time import perf_counter
import uuid

from pipeline_v2.configuration.core import canonical
from pipeline_v2.configuration import validate_binding
from pipeline_v2.experiments.cm4_modal_runtime import configured, worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, digest, read_json, write_once

VERSION = 'cm4-configured-launch-v1'
PARAGRAPH_CONTEXT_VERSION = 'cm4-configured-launch-v2'


def launch_spec_version(config):
    if config.get('version') == PARAGRAPH_CONTEXT_VERSION:
        return configured.PARAGRAPH_CONTEXT_VERSION
    return configured.VERSION


def validate_launch(config, manifest_sha, run_id, deployed_snapshot):
    if isinstance(config, dict) and config.get('version') == 'cm4-configured-preprovider-recovery-v1':
        from .configured_preprovider_recovery import validate_launch as validate_recovery_launch
        return validate_recovery_launch(config, manifest_sha, run_id, deployed_snapshot)
    fields = {'version','manifest_sha256','target_run_id','configuration','deployment_receipts',
              'query_id','allow_provider_execution','max_new_controller_calls'}
    version = config.get('version') if isinstance(config, dict) else None
    if version == PARAGRAPH_CONTEXT_VERSION:
        fields = fields | {'configured_version'}
    if not isinstance(config, dict) or set(config) != fields or version not in (VERSION, PARAGRAPH_CONTEXT_VERSION):
        raise ValueError('Invalid configured launch contract')
    if version == PARAGRAPH_CONTEXT_VERSION and config['configured_version'] != configured.PARAGRAPH_CONTEXT_VERSION:
        raise ValueError('Launch v2 requires explicit configured v4')
    snapshot = configured.snapshot_of(config['configuration'])
    deployed = configured.snapshot_of(deployed_snapshot)
    for item in (snapshot, deployed):
        item['target'].pop('function_ids')
    if snapshot != deployed:
        raise ValueError('Deployed configuration differs from launch')
    if (config['manifest_sha256'] != manifest_sha or config['target_run_id'] != run_id
            or config['allow_provider_execution'] is not True
            or type(config['max_new_controller_calls']) is not int
            or config['max_new_controller_calls'] != config['configuration']['policy']['controller_requests']):
        raise ValueError('Configured launch scope changed')
    validate_binding(config['configuration'], config['deployment_receipts'])
    return deepcopy(config)


def claim(owners, config, identity):
    """Exact same-call reentry only; env changes never reset the grant."""
    if isinstance(config, dict) and config.get('version') == 'cm4-configured-preprovider-recovery-v1':
        from .configured_preprovider_recovery import claim as claim_recovery
        return claim_recovery(owners, config, identity)
    key = 'configured-experiment:' + sha256(canonical(config)).hexdigest()
    owner = {'run_id':config['target_run_id'], 'manifest_sha256':config['manifest_sha256'],
             'configuration_sha256':sha256(canonical(config['configuration'])).hexdigest(),
             'nonce':uuid.uuid4().hex}
    if owners.get(key+':terminal') is not None:
        raise RuntimeError('Configured execution is terminal; collect its saved result')
    candidate = {'owner':owner, 'allowance_reset':False,
                 'max_new_controller_calls':config['max_new_controller_calls']}
    fence = 'configured-run:' + config['target_run_id']
    binding = sha256(canonical(config)).hexdigest()
    if not owners.put(fence, binding, skip_if_exists=True) and owners.get(fence) != binding:
        raise RuntimeError('Run identifier already bound to another configuration; never reset its grant')
    saved, restarting = worker_restart.admit(owners, key, candidate, identity, config)
    owner = saved['owner']
    if not owners.put('global-cpu-owner', owner, skip_if_exists=True) and owners.get('global-cpu-owner') != owner:
        raise RuntimeError('CPU owner held; preserve configured grant')
    return {'key':key, 'value':saved}, restarting


def finalize_terminal(owners, grant, result, run_id):
    if not result.get('safe_to_resume') and result.get('status') in ('complete','partial','failure'):
        marker = grant['key']+':terminal'
        terminal = {'result_sha256':sha256(canonical(result)).hexdigest(), 'run_id':run_id}
        if not owners.put(marker, terminal, skip_if_exists=True) and owners.get(marker) != terminal:
            raise RuntimeError('Configured terminal marker differs')
        if owners.get('global-cpu-owner') == grant['value']['owner']:
            owners.pop('global-cpu-owner')
    return result


def execute_configured(bundle_id, run_id, spec_relative, *, manifest_path, manifest,
                       owners, commit, scratch_factory, failure_factory, deployed_snapshot,
                       inputs_root=Path('/inputs'), state_root=Path('/state')):
    import modal
    from .delta_checkpoints import DeltaCheckpoints
    from .app import check_scratch_space
    from .qdrant_service import sidecar, restore_and_verify, save_snapshot, verify_snapshot_database
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    from pipeline_v2.experiments.cm4_modal_runtime import runtime

    started = perf_counter()
    def progress(phase, **details):
        print(json.dumps({'component': 'configured_cpu', 'phase': phase,
                          'run_id': run_id, 'elapsed_seconds': round(perf_counter() - started, 3),
                          **details}), flush=True)

    mh = digest(manifest_path)
    config = validate_launch(read_json(contained(inputs_root, 'specs/'+spec_relative)), mh, run_id, deployed_snapshot)
    if bundle_id != mh[:24]:
        raise ValueError('Configured bundle identity differs')
    validate_binding(config['configuration'], config['deployment_receipts'],
                     expected_sources=configured.expected_deployment_sources(manifest))
    bound = deepcopy(config['configuration'])
    for role, receipt in config['deployment_receipts'].items():
        bound['target']['function_ids'][role] = receipt['function_id']
    configured.lookup(modal, configured.target_of(bound), 'cpu')
    grant, restarting = claim(owners, config, worker_restart.runtime_identity())
    target = contained(state_root, 'runs/'+run_id)
    if target.exists() and any(target.iterdir()) and not restarting:
        raise RuntimeError('Existing state without authenticated reentry')
    with scratch_factory(run_id) as directory:
        scratch = Path(directory)
        check_scratch_space(scratch, manifest)
        progress('extracting_bundle', bundle_id=bundle_id)
        root = extract_bundle(resolve_archive(Path(manifest_path).parent, inputs_root), scratch/'root', manifest_path)
        progress('bundle_extracted_and_verified', files=manifest.get('file_count'))
        mutable = root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
        if mutable.exists():
            shutil.move(str(mutable), scratch/'historical_m3')
        mutable.mkdir(parents=True)
        work = scratch/'work'
        work.mkdir()
        cp = DeltaCheckpoints(target, {'work':work, 'm3_runtime':mutable}, commit,
            {'bundle_sha256':mh, 'run_id':run_id})
        if restarting:
            identity = worker_restart.runtime_identity()
            cp.recover_interrupted_publication(worker_restart.takeover_proof(owners, grant['key'], identity, cp.binding))
            cp.restore()
        spec = configured.build_spec(root, manifest, mh, work, bound, config['query_id'],
            authorized=True, deployment_receipts=config['deployment_receipts'],
            version=launch_spec_version(config))
        configured.validate_spec(spec, manifest, root, work, allow_execution=True)
        path = work/'configured-spec.json'
        if path.exists():
            previous = read_json(path)
            configured.relocate_spec(previous, spec)
            if previous != spec:
                proof = work/'spec-relocations'/(sha256(canonical(previous)).hexdigest()+'.json')
                if not proof.exists():
                    write_once(proof, previous)
                # The origin is preserved; only the materialized worker path mapping changes.
                temporary = path.with_suffix('.relocating')
                write_once(temporary, spec)
                temporary.replace(path)
                if cp.head is not None:
                    cp.write('configured_path_mapping_relocated', changes={
                        'files':[{'path':'work/configured-spec.json','replace':True},
                                 {'path':'work/'+proof.relative_to(work).as_posix(),'replace':False}],
                        'databases':[], 'stores':[], 'writer_quiescent':True})
        else:
            write_once(path, spec)
        runtime.validate_configured_native_launch(root, manifest_path, path, work,
            max_new_controller_calls=config['max_new_controller_calls'])
        progress('configured_native_launch_validated', spec_version=spec['version'])
        if (work/'native-result.json').exists():
            return finalize_terminal(owners, grant, read_json(work/'native-result.json'), run_id)
        resources = spec['configuration']['resources']
        progress('finding_verified_qdrant_snapshot')
        hit = find_verified_snapshot(manifest, inputs_root, state_root, commit=commit)
        progress('qdrant_snapshot_lookup_complete', found=hit is not None)
        with failure_factory(work, cp, scratch/'qdrant/server.log'), sidecar(scratch/'qdrant',
                snapshot=hit['path'] if hit else None, collection=manifest['retrieval']['collection'], resources=resources):
            if hit:
                progress('verifying_restored_qdrant_snapshot')
                verify_snapshot_database(manifest, resources=resources)
                progress('restored_qdrant_snapshot_verified')
            else:
                progress('restoring_and_verifying_qdrant', points=manifest['retrieval']['points'])
                verified = restore_and_verify(root, manifest, resources=resources,
                    progress=lambda row: progress('restoring_qdrant_progress', **row))
                progress('qdrant_restore_verified', points=manifest['retrieval']['points'])
                snapshot_folder = contained(state_root, 'verified-snapshots/' + bundle_id)
                snapshot_folder.mkdir(parents=True, exist_ok=True)
                snapshot = snapshot_folder / 'collection.snapshot'
                progress('saving_verified_qdrant_snapshot')
                meta = save_snapshot(manifest['retrieval']['collection'], snapshot, resources=resources)
                write_once(snapshot_folder / 'verified.json', {
                    'manifest_sha256': mh, 'snapshot_sha256': meta['sha256'],
                    'bytes': meta['bytes'], 'verification': verified})
                commit()
                progress('qdrant_snapshot_committed', bytes=meta['bytes'], sha256=meta['sha256'])
                hit = find_verified_snapshot(manifest, inputs_root, state_root, commit=commit)
                if hit is None:
                    raise RuntimeError('Fresh configured Qdrant snapshot was not discoverable by its data binding')
                progress('qdrant_snapshot_reuse_verified')
            if cp.head is None:
                cp.write('configured_initialized_before_provider')
            progress('launching_native_query_case_worker')
            result = runtime.run_native(root, manifest_path, path, work, cp.write,
                max_new_controller_calls=config['max_new_controller_calls'], allow_materialization=True,
                restart_worker=restarting)
        return finalize_terminal(owners, grant, result, run_id)
