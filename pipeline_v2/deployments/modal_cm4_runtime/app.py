"""Explicit CPU coordinator deployment. AG deploys/uploads; imports do no work."""
from hashlib import sha256
from contextlib import contextmanager
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import uuid

import modal

APP_NAME = 'coliee-cm4-full-runtime-v1'
INPUT_VOLUME = 'coliee-cm4-runtime-input-v1'
STATE_VOLUME = 'coliee-cm4-runtime-state-v1'
OWNERS = 'coliee-cm4-runtime-owners-v1'
ROOT = Path(__file__).resolve().parents[3]
from pipeline_v2.configuration.deployment import optional_deployment_snapshot, include_deployment_snapshot, SNAPSHOT_ENV
CONFIGURATION = optional_deployment_snapshot()
if CONFIGURATION is not None:
    APP_NAME = CONFIGURATION['target']['apps']['cpu']['app']
    INPUT_VOLUME = CONFIGURATION['target']['storage']['inputs']
    STATE_VOLUME = CONFIGURATION['target']['storage']['state']
    OWNERS = CONFIGURATION['target']['storage']['owners']
app = modal.App(APP_NAME)
inputs = modal.Volume.from_name(INPUT_VOLUME, create_if_missing=True)
state = modal.Volume.from_name(STATE_VOLUME, create_if_missing=True)
owners = modal.Dict.from_name(OWNERS, create_if_missing=True)
image = (modal.Image.from_registry('qdrant/qdrant:v1.20.0', add_python='3.12',
            setup_dockerfile_commands=['ENTRYPOINT []'])
         .pip_install('numpy==2.4.4', 'requests==2.33.1', 'tokenizers==0.22.2',
                      'jinja2==3.1.6', 'jsonschema==4.26.0', 'grpclib==0.4.9', 'modal==1.5.3')
         .env({'PYTHONDONTWRITEBYTECODE': '1', 'HF_HUB_OFFLINE': '1',
               'HF_HUB_DISABLE_TELEMETRY': '1', 'PYTHONPATH': '/opt/cm4'}))
if CONFIGURATION is not None:
    import os
    image = include_deployment_snapshot(image, os.environ[SNAPSHOT_ENV], CONFIGURATION, root=ROOT)
image = image.add_local_dir(ROOT/'pipeline_v2', '/opt/cm4/pipeline_v2',
    ignore=['**/__pycache__/**', '**/artifacts/**', '**/reviews/**', '**/tests/**', '**/.env', '**/.env.*'])


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}', value):
        raise ValueError('Unsafe runtime identifier')
    return value


@contextmanager
def runtime_scratch(run_id):
    """Stable paths across checkpoints; each process still extracts a fresh tree."""
    base = Path('/tmp/cm4-runtime-runs').resolve()
    directory = base/identifier(run_id)
    if directory.exists():
        raise RuntimeError('Runtime scratch already exists; inspect prior worker rather than overwrite')
    directory.mkdir(parents=True)
    try:
        yield directory
    finally:
        # This is a disposable Linux worker directory, never an Input/State Volume.
        if directory.resolve().parent != base:
            raise RuntimeError('Scratch directory escaped its fixed root')
        shutil.rmtree(directory)


def check_scratch_space(directory, manifest):
    """Check actual worker space; the platform disk quota is not a reservation."""
    total = manifest['total_bytes']
    points = manifest['retrieval']['points']
    if type(total) is not int or total < 0 or type(points) is not int or points < 0:
        raise ValueError('Invalid scratch-space inventory')
    # Bundle extraction, Qdrant vectors/snapshot, and metadata/index headroom.
    # This is a conservative admission floor, not a measured peak requirement.
    required = max(64*1024**3, 2*total + 2*points*2560*4 + 8*1024**3)
    free = shutil.disk_usage(directory).free
    value = {'scratch_free_bytes': free, 'scratch_required_floor_bytes': required,
             'disk_policy': 'Modal default quota; no explicit ephemeral_disk request'}
    print(json.dumps(value), flush=True)
    if free < required:
        raise RuntimeError('Insufficient actual scratch space before extraction; no model call made')
    return value


@contextmanager
def persist_failure(workdir, checkpoint, server_log):
    """Keep stage failures inspectable without turning a failed commit into a retry."""
    try:
        yield
    except BaseException as exc:
        from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
        try:
            from .delta_checkpoints import DeltaCheckpoints
            if isinstance(checkpoint,DeltaCheckpoints):
                # No exact child Registry barrier is available here. The known
                # stores may be ahead of registered artifact files, even after
                # the child was reaped. Keep the last durable cut untouched.
                folder=checkpoint.destination/'failure-diagnostics'/uuid.uuid4().hex
                details={'error_type':type(exc).__name__,'message':str(exc),
                    'resubmission_authorized':False,'cpu_usage':None,
                    'last_acknowledged_checkpoint':checkpoint.head,
                    'correctness_checkpoint_written':False}
                log=Path(server_log)
                if log.is_file():
                    with log.open('rb')as stream:
                        stream.seek(max(0,log.stat().st_size-65536));tail=stream.read()
                    folder.mkdir(parents=True,exist_ok=True)
                    (folder/'qdrant-tail.log').write_bytes(tail)
                    details['server_log_tail_sha256']=sha256(tail).hexdigest()
                write_once(folder/'failure.json',details)
                checkpoint.commit()
                raise
            workdir = Path(workdir)
            ordinal = len(list(workdir.glob('stage-failure-*.json')))+1
            details = {'error_type': type(exc).__name__, 'message': str(exc),
                       'resubmission_authorized': False, 'cpu_usage': None}
            log = Path(server_log)
            if log.is_file():
                size = log.stat().st_size
                with log.open('rb') as stream:
                    stream.seek(max(0, size-65536))
                    tail = stream.read()
                workdir.mkdir(parents=True, exist_ok=True)
                (workdir/f'qdrant-tail-{ordinal:04d}.log').write_bytes(tail)
                details['server_log_tail'] = {'offset': max(0, size-65536),
                                              'sha256': sha256(tail).hexdigest()}
            write_once(workdir/f'stage-failure-{ordinal:04d}.json', details)
            checkpoint.write('stage_failed')
        except BaseException as save_error:
            if save_error is exc:raise
            print(json.dumps({'failure_checkpoint_error': type(save_error).__name__,
                              'original_error': type(exc).__name__}), flush=True)
        raise


@app.function(image=image, volumes={'/inputs': inputs, '/state': state},
              cpu=4, memory=16384,
              min_containers=0, max_containers=1, scaledown_window=2,
              timeout=86400, startup_timeout=1800, retries=0, include_source=False)
def execute(bundle_id: str, run_id: str, stage: str = 'rehearsal', spec_relative: str = ''):
    """First live stage restores/replays only. Native needs a separate explicit spec.

    Global atomic claim covers old deployment versions too. No automatic lease
    expiry/reclamation: failure leaves an inspectable claim, never starts a twin.
    """
    from pipeline_v2.deployments.modal_cm4_runtime.checkpoints import Checkpoints, digest, safe_relative
    from pipeline_v2.deployments.modal_cm4_runtime.qdrant_service import (
        sidecar, restore_and_verify, save_snapshot, verify_snapshot_database)
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle, read_json, write_once
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot
    from pipeline_v2.experiments.cm4_modal_runtime import runtime
    bundle_id, run_id = identifier(bundle_id), identifier(run_id)
    if stage not in ('rehearsal', 'continuation-preflight', 'native', 'resume-native', 'recover-native', 'migrate-account','continue-pre-effect','delta-rehearsal','delta-gen272-rehearsal','continue-clean-boundary','fresh-case','survey-b-resume','live-checkpoint','live-checkpoint-retry','paid-run-adopt','retrieval-compare','retrieval-compare-retry','retrieval-compare-pin-retry','attribution-query-compare','attribution-query-supplement','catalog-recovery','query-replay','query-replay-retry','configured-fresh','configured-recovery'):
        raise ValueError('Unknown cloud stage')
    source = Path('/inputs/bundles')/bundle_id
    manifest_path = source/'manifest.json'
    manifest = read_json(manifest_path)
    manifest_hash = digest(manifest_path)
    if bundle_id != manifest_hash[:24]:
        raise ValueError('Bundle ID does not match its manifest')
    if stage in ('configured-fresh', 'configured-recovery'):
        if CONFIGURATION is None:
            raise RuntimeError('Configured execution requires an explicitly frozen CPU deployment')
        from pipeline_v2.deployments.modal_cm4_runtime.configured_service import execute_configured
        if stage == 'configured-recovery':
            from pipeline_v2.deployments.modal_cm4_runtime.configured_preprovider_recovery import VERSION
            config = read_json(Path('/inputs/specs') / safe_relative(spec_relative))
            if config.get('version') != VERSION:
                raise RuntimeError('Configured recovery requires its explicit sealed launch contract')
        return execute_configured(bundle_id, run_id, spec_relative, manifest_path=manifest_path,
            manifest=manifest, owners=owners, commit=state.commit, scratch_factory=runtime_scratch,
            failure_factory=persist_failure, deployed_snapshot=CONFIGURATION)
    if stage=='query-replay-retry':
        from pipeline_v2.deployments.modal_cm4_runtime.query_replay_retry_service import execute_replay
        return execute_replay(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='query-replay':
        from pipeline_v2.deployments.modal_cm4_runtime.query_replay_service import execute_replay
        return execute_replay(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='catalog-recovery':
        from pipeline_v2.deployments.modal_cm4_runtime.catalog_recovery_service import execute_resume
        return execute_resume(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage in ('attribution-query-compare','attribution-query-supplement'):
        from pipeline_v2.deployments.modal_cm4_runtime.query_compare_service import execute_comparison
        return execute_comparison(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='retrieval-compare-pin-retry':
        from pipeline_v2.deployments.modal_cm4_runtime.matched_pin_retry_service import execute_comparison
        return execute_comparison(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='retrieval-compare-retry':
        from pipeline_v2.deployments.modal_cm4_runtime.matched_retry_service import execute_comparison
        return execute_comparison(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='retrieval-compare':
        from pipeline_v2.deployments.modal_cm4_runtime.matched_service import execute_comparison
        return execute_comparison(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='paid-run-adopt':
        from pipeline_v2.deployments.modal_cm4_runtime.paid_adoption_service import execute_adoption
        return execute_adoption(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='live-checkpoint-retry':
        from pipeline_v2.deployments.modal_cm4_runtime.live_checkpoint_retry_service import execute_resume
        return execute_resume(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='live-checkpoint':
        from pipeline_v2.deployments.modal_cm4_runtime.live_checkpoint_service import execute_resume
        return execute_resume(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='survey-b-resume':
        from pipeline_v2.deployments.modal_cm4_runtime.survey_b_resume_service import execute_resume
        return execute_resume(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='fresh-case':
        from pipeline_v2.deployments.modal_cm4_runtime.fresh_case_service import execute_fresh_case
        return execute_fresh_case(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='continue-clean-boundary':
        from pipeline_v2.deployments.modal_cm4_runtime.clean_boundary_service import execute_clean_boundary
        return execute_clean_boundary(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage=='delta-gen272-rehearsal':
        from pipeline_v2.deployments.modal_cm4_runtime.gen272_rehearsal_service import execute_rehearsal
        return execute_rehearsal(bundle_id,run_id,manifest_path=manifest_path,manifest=manifest,owners=owners,
            commit=state.commit,scratch_factory=runtime_scratch)
    if stage=='delta-rehearsal':
        from pipeline_v2.deployments.modal_cm4_runtime.delta_rehearsal_service import execute_rehearsal
        return execute_rehearsal(bundle_id,run_id,manifest_path=manifest_path,manifest=manifest,owners=owners,
            commit=state.commit,scratch_factory=runtime_scratch)
    if stage=='continue-pre-effect':
        from pipeline_v2.deployments.modal_cm4_runtime.pre_effect_service import execute_pre_effect
        return execute_pre_effect(bundle_id,run_id,spec_relative,manifest_path=manifest_path,manifest=manifest,
            owners=owners,commit=state.commit,scratch_factory=runtime_scratch,failure_factory=persist_failure)
    if stage == 'migrate-account':
        from pipeline_v2.deployments.modal_cm4_runtime.account_migration_service import execute_migration
        return execute_migration(bundle_id, run_id, spec_relative, manifest_path=manifest_path, manifest=manifest,
            owners=owners, commit=state.commit, scratch_factory=runtime_scratch, failure_factory=persist_failure)
    if stage == 'recover-native':
        from pipeline_v2.deployments.modal_cm4_runtime.recovery_service import execute_recovery
        return execute_recovery(bundle_id, run_id, spec_relative, manifest_path=manifest_path, manifest=manifest,
            owners=owners, commit=state.commit, scratch_factory=runtime_scratch, failure_factory=persist_failure)
    if stage == 'resume-native':
        from pipeline_v2.deployments.modal_cm4_runtime.resume_service import execute_resume
        return execute_resume(bundle_id, run_id, spec_relative, manifest_path=manifest_path, manifest=manifest,
            owners=owners, commit=state.commit, scratch_factory=runtime_scratch, failure_factory=persist_failure)
    owner = {'run_id': run_id, 'bundle_id': bundle_id, 'stage': stage, 'nonce': uuid.uuid4().hex}
    if not owners.put('global-cpu-owner', owner, skip_if_exists=True):
        raise RuntimeError('Cloud worker lease already held; inspect rather than submitting another job')
    success = False
    try:
        # A provider-enabled grant cannot be reset by choosing another run ID.
        if stage == 'native':
            safe_relative(spec_relative)
            spec_source = Path('/inputs/specs')/spec_relative
            spec_hash = digest(spec_source)
            grant = {'run_id': run_id, 'manifest_sha256': manifest_hash, 'spec_sha256': spec_hash}
            # A code overlay cannot mint a second allowance for the same parent.
            grant_key = 'native-grant:'+manifest['files'][manifest['parent_spec']]['sha256']
            if not owners.put(grant_key, grant, skip_if_exists=True) and owners.get(grant_key) != grant:
                raise RuntimeError('Campaign remaining allowance already granted to another cloud run')
        with runtime_scratch(run_id) as temporary:
            scratch = Path(temporary)
            check_scratch_space(scratch, manifest)
            from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
            archive = resolve_archive(source, Path('/inputs'))
            root = extract_bundle(archive, scratch/'root', manifest_path)
            workdir = scratch/'work'
            mutable_m3 = root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
            # Historical runtime ledgers remain archived in the immutable bundle.
            # The fresh execution namespace has a separate empty M3 runtime root.
            archived_m3 = scratch/'historical_m3'
            if mutable_m3.exists():
                shutil.move(str(mutable_m3), archived_m3)
            checkpoint = Checkpoints(Path('/state/runs')/run_id,
                {'work': workdir, 'm3_runtime': mutable_m3}, state.commit,
                {'bundle_sha256': manifest_hash, 'run_id': run_id})
            checkpoint.restore()
            workdir.mkdir(exist_ok=True)
            mutable_m3.mkdir(parents=True, exist_ok=True)
            # Restore verification scans the immutable input; use its original
            # historical M3 ledgers during preflight, never mix with mutable state.
            # Snapshot identity depends on the exact corpus/vector/config bytes,
            # not this bundle's Python code or campaign/history metadata. Legacy
            # verified receipts are adopted without rewriting/copying snapshots.
            snapshot_hit = find_verified_snapshot(manifest, Path('/inputs'), Path('/state'), commit=state.commit)
            snapshot = snapshot_hit['path'] if snapshot_hit else None
            with persist_failure(workdir, checkpoint, scratch/'qdrant/server.log'), sidecar(scratch/'qdrant', snapshot=snapshot,
                         collection=manifest['retrieval']['collection']):
                if snapshot_hit is None:
                    verified = restore_and_verify(root, manifest, progress=lambda x: print(json.dumps(x), flush=True))
                    snapshot_folder = Path('/state/verified-snapshots')/bundle_id
                    snapshot = snapshot_folder/'collection.snapshot'
                    snapshot_receipt = snapshot_folder/'verified.json'
                    snapshot_folder.mkdir(parents=True, exist_ok=True)
                    meta = save_snapshot(manifest['retrieval']['collection'], snapshot)
                    write_once(snapshot_receipt, {'manifest_sha256': manifest_hash,
                        'snapshot_sha256': meta['sha256'], 'bytes': meta['bytes'], 'verification': verified})
                    state.commit()
                    snapshot_hit = find_verified_snapshot(manifest, Path('/inputs'), Path('/state'), commit=state.commit)
                    if snapshot_hit is None:
                        raise RuntimeError('Fresh verified snapshot was not discoverable by its data binding')
                    snapshot_hit['lookup_kind'] = 'created_and_verified'
                else:
                    verify_snapshot_database(manifest)
                if stage in ('rehearsal', 'continuation-preflight'):
                    terminal_name = 'recorded' if stage == 'rehearsal' else 'continuation-preflight'
                    if (workdir/(terminal_name+'.json')).exists():
                        result = runtime._gate(workdir, terminal_name, manifest_path)
                    else:
                        # verify_bundle requires original historical files; return
                        # the archive only while doing its read-only checks.
                        if any(mutable_m3.iterdir()):
                            raise RuntimeError('Rehearsal must not contain new M3 runtime work')
                        mutable_m3.rmdir()
                        shutil.move(str(archived_m3), mutable_m3)
                        try:
                            if not (workdir/'preflight.json').exists():
                                runtime.run_preflight(root, manifest_path, workdir)
                            if stage == 'rehearsal':
                                result = runtime.run_recorded(root, manifest_path, workdir)
                        finally:
                            shutil.move(str(mutable_m3), archived_m3)
                            mutable_m3.mkdir()
                        if stage == 'continuation-preflight':
                            from pipeline_v2.experiments.cm4_modal_runtime.native import prepare_continuation_spec
                            spec_path = workdir/'continuation-preview-spec.json'
                            prepare_continuation_spec(root, manifest_path, workdir, spec_path)
                            result = runtime.run_native(root, manifest_path, spec_path, workdir,
                                                        checkpoint.write, mode='prepare')
                        checkpoint.write(stage+'_complete')
                else:
                    # Runtime locations are freshly generated in this container;
                    # user-supplied config never rewrites an archived Windows spec.
                    from pipeline_v2.experiments.cm4_modal_runtime.native import prepare_continuation_spec
                    config = read_json(spec_source)
                    if config != {'version': 'cm4-cloud-continuation-launch-v1', 'allow_provider_execution': True,
                                  'fresh_case_restart_authorized': False, 'manifest_sha256': manifest_hash}:
                        raise RuntimeError('Explicit continuation smoke config differs')
                    if (workdir/'native-result.json').exists():
                        result = read_json(workdir/'native-result.json')
                    else:
                        spec_path = workdir/'cloud-spec.json'
                        if spec_path.exists():
                            raise RuntimeError('Prior native launch exists; inspect uncertain effects, never restart')
                        prepare_continuation_spec(root, manifest_path, workdir, spec_path, authorized=True)
                        result = runtime.run_native(root, manifest_path, spec_path, workdir, checkpoint.write)
            success = True
            return {'bundle_id': bundle_id, 'run_id': run_id, 'stage': stage, 'result': result,
                    'local_machine_needed_for_compute': False,
                    'snapshot_reuse': {key: snapshot_hit[key] for key in (
                        'data_key', 'source_bundle_id', 'source_manifest_sha256',
                        'source_receipt_sha256', 'snapshot_sha256', 'snapshot_bytes',
                        'lookup_kind', 'lookup_seconds', 'snapshot_hash_seconds')}}
    finally:
        if success:
            if owners.get('global-cpu-owner') != owner:
                raise RuntimeError('Cloud worker ownership changed unexpectedly')
            owners.pop('global-cpu-owner')
        # Failure intentionally leaves owner + checkpoints for explicit inspection.
