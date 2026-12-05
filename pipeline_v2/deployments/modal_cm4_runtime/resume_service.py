"""One audited successor of the clean smoke checkpoint; old state stays immutable."""
from copy import deepcopy
from pathlib import Path
import shutil
import uuid

from .checkpoints import Checkpoints
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, digest, read_json, write_once

VERSION = 'cm4-cloud-full-launch-v1'
SOURCE_CONFIG_SHA256 = '148233704b38751a6151468df81b1ee250f749671cab3521571a7bf634b58909'


def validate_config(config, manifest_hash, run_id):
    expected_keys = {'version', 'allow_provider_execution', 'fresh_case_restart_authorized',
        'manifest_sha256', 'target_run_id', 'source_contract', 'source_native_grant',
        'max_new_controller_calls', 'allow_materialization'}
    if (set(config) != expected_keys or config['version'] != VERSION
            or config['allow_provider_execution'] is not True
            or config['fresh_case_restart_authorized'] is not False
            or config['manifest_sha256'] != manifest_hash or config['target_run_id'] != run_id
            or config['allow_materialization'] is not True
            or type(config['max_new_controller_calls']) is not int
            or config['max_new_controller_calls'] != 1105):
        raise ValueError('Full continuation config differs from the bounded authorized scope')
    contract = config['source_contract']
    if (run_id == contract.get('source_run_id')
            or contract.get('source_run_id') != 'cpu-mount-20261129-201223'
            or contract.get('source_bundle_id') != '188d41bd41447fa4647d689a'
            or contract.get('source_generation') != 20
            or not isinstance(contract.get('source_checkpoint_sha256'), str)
            or len(contract['source_checkpoint_sha256']) != 64
            or any(c not in '0123456789abcdef' for c in contract['source_checkpoint_sha256'])):
        raise ValueError('Requires the real, hash-pinned source generation20')
    expected_grant = {'run_id': contract['source_run_id'],
        'manifest_sha256': contract['source_manifest_sha256'], 'spec_sha256': SOURCE_CONFIG_SHA256}
    if config['source_native_grant'] != expected_grant:
        raise ValueError('Original native grant binding differs')
    return config


def verified_source_checkpoint(state_root, source_work, source_m3, contract):
    """Never rewind or write to the old State directory, including on failure."""
    directory = contained(state_root, 'runs/'+contract['source_run_id'])
    if not directory.is_dir():
        raise ValueError('Source checkpoint directory is absent')
    def forbidden_commit():
        raise RuntimeError('Source checkpoint is immutable')
    checkpoint = Checkpoints(directory, {'work': source_work, 'm3_runtime': source_m3},
        forbidden_commit, {'bundle_sha256': contract['source_manifest_sha256'],
                           'run_id': contract['source_run_id']})
    value = checkpoint.latest()
    if value is None or value['ordinal'] != contract['source_generation']:
        raise ValueError('Source latest generation changed; no rewind or automatic rebinding')
    path = directory/'generations'/f"{value['ordinal']:020d}.json"
    if digest(path) != contract['source_checkpoint_sha256']:
        raise ValueError('Source generation differs from the pinned read-only inspection')
    checkpoint.restore()
    if source_m3.exists() and any(path.is_file() for path in source_m3.rglob('*')):
        raise ValueError('Smoke source unexpectedly contains mutable M3 attempts; cannot discard reservations')
    return {'ordinal': value['ordinal'], 'sha256': digest(path),
            'binding': value['binding'], 'files': value['files']}


def claim_successor(owners, parent_sha256, config, proof):
    old_key = 'native-grant:'+parent_sha256
    if owners.get(old_key) != config['source_native_grant']:
        raise RuntimeError('Original native grant changed; no successor provider execution')
    key = 'native-successor:'+parent_sha256
    value = {'version': 'cm4-cloud-successor-grant-v1', 'source_native_grant': config['source_native_grant'],
        'source_generation_sha256': config['source_contract']['source_checkpoint_sha256'],
        'source_run_id': config['source_contract']['source_run_id'],
        'target_run_id': config['target_run_id'], 'target_manifest_sha256': config['manifest_sha256'],
        'controller_baseline': proof['controller_baseline'],
        'controller_budget': proof['controller_budget'], 'allowance_reset': False}
    # A consumed source has exactly one successor. An identical new invocation
    # is still refused, rather than implicitly restarting admitted GPU effects.
    if not owners.put(key, value, skip_if_exists=True):
        raise RuntimeError('Source campaign already has a successor; inspect its existing call')
    return {'key': key, 'value': value}


def execute_resume(bundle_id, run_id, spec_relative, *, manifest_path, manifest,
                   owners, commit, scratch_factory, failure_factory,
                   inputs_root=Path('/inputs'), state_root=Path('/state')):
    from .qdrant_service import sidecar, verify_snapshot_database
    from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import resolve_archive
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import extract_bundle
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import find_verified_snapshot, data_binding
    from pipeline_v2.experiments.cm4_modal_runtime import runtime, resume
    from .app import check_scratch_space
    config_path = contained(inputs_root, 'specs/'+spec_relative)
    config = validate_config(read_json(config_path), digest(manifest_path), run_id)
    contract = config['source_contract']
    old_manifest_path = contained(inputs_root, 'bundles/'+contract['source_bundle_id']+'/manifest.json')
    old_manifest = read_json(old_manifest_path)
    if (digest(old_manifest_path) != contract['source_manifest_sha256']
            or data_binding(old_manifest)['data_key'] != data_binding(manifest)['data_key']):
        raise ValueError('Source/target corpus or source manifest differs')
    owner = {'run_id': run_id, 'bundle_id': bundle_id, 'stage': 'resume-native', 'nonce': uuid.uuid4().hex}
    if not owners.put('global-cpu-owner', owner, skip_if_exists=True):
        raise RuntimeError('CPU owner held; no successor starts')
    success = False
    try:
        with scratch_factory(run_id) as scratch:
            scratch = Path(scratch)
            check_scratch_space(scratch, manifest)
            root = extract_bundle(resolve_archive(Path(manifest_path).parent, inputs_root), scratch/'root', manifest_path)
            workdir = scratch/'work'
            mutable_m3 = root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'
            if mutable_m3.exists():
                shutil.move(str(mutable_m3), scratch/'historical_m3')
            # Keep all old DBs/raw/preview outside new mutable checkpoint roots.
            source_work, source_m3 = scratch/'source-work', scratch/'source-m3'
            source_generation = verified_source_checkpoint(state_root, source_work, source_m3, contract)
            proof = resume.inspect_restored(root, source_work, manifest, contract)
            source_spec = read_json(source_work/'cloud-spec.json')
            if source_spec['code'] != old_manifest['code']:
                raise ValueError('Original native source code pins differ from its Input manifest')
            target = contained(state_root, 'runs/'+run_id)
            if target.exists() and any(target.iterdir()):
                raise RuntimeError('Successor state already exists; inspect, never relaunch')
            workdir.mkdir()
            mutable_m3.mkdir(parents=True)
            write_once(workdir/'migration-source.json', {'source_generation': source_generation, 'proof': proof})
            # This migration admits only the smoke's zero-helper checkpoint.
            # Keep its existing finite allowance rather than creating a new cap.
            allowance = source_work/'helper-allowance.json'
            if allowance.exists():
                shutil.copyfile(allowance, workdir/'helper-allowance.json')
                seal = allowance.with_name(allowance.name+'.sha256')
                if seal.exists():
                    shutil.copyfile(seal, workdir/(allowance.name+'.sha256'))
            checkpoint = Checkpoints(target, {'work': workdir, 'm3_runtime': mutable_m3}, commit,
                {'bundle_sha256': digest(manifest_path), 'run_id': run_id})
            with failure_factory(workdir, checkpoint, scratch/'qdrant/server.log'):
                hit = find_verified_snapshot(manifest, inputs_root, state_root, commit=commit)
                if hit is None:
                    raise RuntimeError('Full continuation requires the existing data-bound snapshot; no reingest')
                with sidecar(scratch/'qdrant', snapshot=hit['path'], collection=manifest['retrieval']['collection']):
                    verify_snapshot_database(manifest)
                    spec = resume.migrated_spec(root, manifest_path, workdir, source_work, contract, authorized=True)
                    if spec['controller_budget']['max_requests']-proof['controller_baseline']['requests'] != config['max_new_controller_calls']:
                        raise ValueError('Full invocation would reset or exceed remaining controller allowance')
                    spec_path = workdir/'cloud-spec.json'
                    write_once(spec_path, spec)
                    grant = claim_successor(owners, manifest['files'][manifest['parent_spec']]['sha256'], config, proof)
                    write_once(workdir/'migration-ready.json', {'status': 'PASS_CLOUD_RESUME_SOURCE',
                        'manifest_sha256': digest(manifest_path), 'source_checkpoint_sha256': contract['source_checkpoint_sha256'],
                        'grant': grant, 'provider_calls': 0})
                    checkpoint.write('successor_initialized_before_provider')
                    result = runtime.run_native(root, manifest_path, spec_path, workdir, checkpoint.write,
                        max_new_controller_calls=config['max_new_controller_calls'], allow_materialization=True)
            success = True
            return {'bundle_id': bundle_id, 'run_id': run_id, 'stage': 'resume-native', 'result': result,
                'migration': {'source_generation_sha256': contract['source_checkpoint_sha256'],
                    'source_run_id': contract['source_run_id'], 'source_events': contract['source_event_count'],
                    'allowance_reset': False},
                'snapshot_reuse': {key: hit[key] for key in ('data_key', 'source_bundle_id', 'snapshot_sha256',
                    'snapshot_bytes', 'lookup_kind', 'lookup_seconds', 'snapshot_hash_seconds')}}
    finally:
        if success:
            if owners.get('global-cpu-owner') != owner:
                raise RuntimeError('Successor owner changed unexpectedly')
            owners.pop('global-cpu-owner')
