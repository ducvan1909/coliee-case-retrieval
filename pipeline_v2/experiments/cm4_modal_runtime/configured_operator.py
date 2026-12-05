"""Explicit AG handoff for one fresh configured query case; imports do no RPC."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter
import uuid

from pipeline_v2.configuration import load_configuration, validate_binding
from pipeline_v2.configuration.core import canonical
from pipeline_v2.configuration.deployment import freeze_deployment_snapshot
from . import configured
from .bundle import archive_source, contained, digest, prepare_update, read_json, safe_relative, write_once

VERSION = 'cm4-configured-case-handoff-v1'
RUN = 'cpu-qwen38-053591-current-20261205-01'
QUERY = '053591.txt'
BASE = 'cache/cm4-modal-bundle-20261129-131326/manifest.json'
BASE_SHA = '7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
G1 = 'cache/cm4-g1-executions/g1-qwen38-ducvan122006-20261205-02/G1_ACCEPTED.json'
OBSERVATIONS = 'pipeline_v2/reviews/cm4_qwen38_g1_20261205/TARGET_OBSERVATIONS.json'


def _put_same(path, value):
    path = Path(path)
    if path.exists():
        if read_json(path) != value:
            raise RuntimeError('Write-once handoff artifact differs: ' + str(path))
    else:
        write_once(path, value)
    return value


def _directory(out):
    path = Path(out).resolve() / 'execution'
    if path.is_symlink():
        raise RuntimeError('Execution journal symlink forbidden')
    path.mkdir(parents=True, exist_ok=True)
    return path


def _pin(path, root):
    path = Path(path)
    return {'path': path.relative_to(root).as_posix(), 'sha256': digest(path), 'bytes': path.stat().st_size}


def prepare(root, out, query_id=QUERY, run_id=RUN):
    """Freeze local code, configuration and upload bytes; no deploy/provider work."""
    root, out = Path(root).resolve(), Path(out).resolve()
    if query_id != QUERY or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', run_id):
        raise ValueError('This authorization is one fresh query case 053591.txt')
    if (out / 'PREPARATION.json').exists():
        return inspect_preparation(out, root)
    out.mkdir(parents=True, exist_ok=True)
    cfg = load_configuration(root, env_file=root / 'pipeline_v2/.env')
    snapshot = cfg.snapshot()
    if (snapshot['target']['workspace'], snapshot['target']['environment'], cfg.environment({}).get('MODAL_PROFILE')) != ('ducvan122006', 'main', 'ducvan122006'):
        raise RuntimeError('Expected the requested account and environment')
    if snapshot['models']['controller']['model'] != 'Qwen/Qwen3.8-27B-FP8':
        raise RuntimeError('Expected full-controller Qwen3.8')
    if [snapshot['policy'][key] for key in ('controller_requests', 'embedding_requests', 'reranker_requests')] != [1109, 46, 24]:
        raise RuntimeError('Expected existing finite allowances; no automatic increase')
    accepted = read_json(root / G1)
    if accepted['status'] != 'PASS_G1_PROTOCOL_WITH_PRESERVED_PREFIX' or accepted['protocol_probes_covered'] != 12:
        raise RuntimeError('Actual pinned G1 acceptance is required')
    observed = read_json(root / OBSERVATIONS)
    for role in ('controller', 'embedding', 'reranker'):
        if digest(root / configured.DEPLOYMENT_SOURCES[role]) != observed['roles'][role]['expected_source_sha256']:
            raise RuntimeError('Previously deployed helper/controller source changed: ' + role)
    if accepted['successor_run_id'] != 'g1-qwen38-ducvan122006-20261205-02':
        raise RuntimeError('Unexpected G1 source run')
    snapshot_path = freeze_deployment_snapshot(snapshot, out / 'deployment-snapshots')
    prepare_update(root, root / BASE, out / 'bundle', expected_base_sha256=BASE_SHA)
    manifest_path = out / 'bundle/manifest.json'
    manifest = read_json(manifest_path)
    source = archive_source(out / 'bundle')
    archive = Path(source) if not isinstance(source, dict) else Path(source['path'])
    # The account has changed: never assume an archive uploaded on another account.
    archive_record = _pin(archive, root)
    archive_record.update(remote_path='bundles/' + digest(manifest_path)[:24] + '/bundle.tar')
    current = configured.build_spec(root, manifest, digest(manifest_path), out / 'local-preflight', snapshot, query_id)
    if current['version'] != configured.VERSION or current['options'].get('query_source_context_policy') != 'writer_source_v1':
        raise RuntimeError('Fresh configured v2 writer context must be active')
    configured.validate_spec(current, manifest, root, out / 'local-preflight')
    write_once(out / 'LOCAL_SPEC.json', current)
    expected_sources = configured.expected_deployment_sources(manifest)
    pins = {name: digest(root / name) for name in manifest['code'] if (root / name).is_file()}
    pins[Path(__file__).resolve().relative_to(root).as_posix()] = digest(__file__)
    proof_files = {name: digest(root / name) for name in (G1, OBSERVATIONS)}
    base_manifest = root / BASE
    upload = [archive_record]
    for name in ('manifest.json', 'base-manifest.json', 'overlay.tar'):
        item = _pin(out / 'bundle' / name, root)
        item['remote_path'] = 'bundles/' + digest(manifest_path)[:24] + '/' + name
        upload.append(item)
    plan = {'version': VERSION, 'profile': 'ducvan122006', 'workspace': 'ducvan122006', 'environment': 'main',
            'query_id': query_id, 'run_id': run_id, 'stage': 'configured-fresh',
            'configured_version': configured.VERSION, 'configuration': snapshot,
            'configuration_sha256': sha256(canonical(snapshot)).hexdigest(),
            'deployment_snapshot': _pin(snapshot_path, root), 'manifest': _pin(manifest_path, root),
            'bundle_id': digest(manifest_path)[:24], 'base_manifest': _pin(base_manifest, root),
            'source_pins': pins, 'proof_pins': proof_files, 'expected_deployment_sources': expected_sources,
            'existing_targets': {role: observed['roles'][role]['function_id'] for role in ('controller', 'embedding', 'reranker')},
            'existing_target_provenance': 'G1 actual controller attestation; helper IDs read-only observed with AG deploy log/local source pins, not remote source hash attestation',
            'upload_items': upload, 'upload_bytes': sum(item['bytes'] for item in upload),
            'budgets': configured.budgets(snapshot), 'fresh_from_before_survey': True,
            'historical_state_imported': False, 'allowance_reset': False,
            'E1_paired_experiment': False, 'quality_upgrade_claim': False,
            'provider_execution_scope': 'one fresh query case, AG only',
            'deploy_roles': ['cpu'], 'automatic_retry': False, 'max_cpu_submissions': 1}
    write_once(out / 'PREPARATION.json', plan)
    return inspect_preparation(out, root)


def inspect_preparation(out, root, *, require_worktree=True):
    out, root = Path(out).resolve(), Path(root).resolve()
    plan = read_json(out / 'PREPARATION.json')
    if plan.get('version') != VERSION or plan.get('query_id') != QUERY or plan.get('configured_version') != configured.VERSION:
        raise RuntimeError('Unexpected configured query case preparation')
    if (plan.get('profile'), plan.get('workspace'), plan.get('environment')) != ('ducvan122006', 'ducvan122006', 'main'):
        raise RuntimeError('Prepared account differs')
    if not plan.get('fresh_from_before_survey') or plan.get('historical_state_imported') or plan.get('allowance_reset'):
        raise RuntimeError('Fresh run cannot import historical state or reset allowances')
    if plan['budgets'] != configured.budgets(plan['configuration']):
        raise RuntimeError('Prepared budgets differ')
    if plan['configuration_sha256'] != sha256(canonical(configured.snapshot_of(plan['configuration']))).hexdigest():
        raise RuntimeError('Prepared configuration differs')
    if require_worktree:
        for name, pin in {**plan['source_pins'], **plan['proof_pins']}.items():
            if digest(contained(root, name)) != pin:
                raise RuntimeError('Frozen source/proof changed; prepare a successor: ' + name)
    for field in ('manifest', 'base_manifest', 'deployment_snapshot'):
        item = plan[field]
        path = contained(root, item['path'])
        if path.stat().st_size != item['bytes'] or digest(path) != item['sha256']:
            raise RuntimeError('Prepared artifact changed: ' + item['path'])
    manifest = read_json(root / plan['manifest']['path'])
    if plan['bundle_id'] != plan['manifest']['sha256'][:24] or configured.expected_deployment_sources(manifest) != plan['expected_deployment_sources']:
        raise RuntimeError('Prepared bundle/source identity differs')
    for item in plan['upload_items']:
        safe_relative(item['remote_path'])
        path = contained(root, item['path'])
        if path.stat().st_size != item['bytes']:
            raise RuntimeError('Prepared upload size differs')
        # Large archive bytes are hashed at prepare and again before upload, not on every dry run.
        if path.name != 'bundle.tar' and digest(path) != item['sha256']:
            raise RuntimeError('Prepared upload differs')
    return plan


def client(plan):
    import modal
    from modal.config import _profile
    if _profile != plan['profile'] or modal.Workspace.from_context().hydrate().name != plan['workspace']:
        raise RuntimeError('Prepared SDK account differs')
    if modal.environments.Environment.from_name(plan['environment']).hydrate().name != plan['environment']:
        raise RuntimeError('Prepared environment differs')
    return modal


def _owners(modal, plan):
    return modal.Dict.from_name(plan['configuration']['target']['storage']['owners'], environment_name=plan['environment']).hydrate()


def _idle(owners):
    if owners.get('global-cpu-owner') is not None:
        raise RuntimeError('CPU owner held; do not clear it or replace its deployment')


def deploy_cpu(out, root, *, execute=False, preflight=None):
    plan = inspect_preparation(out, root)
    out, root = Path(out).resolve(), Path(root).resolve()
    directory = _directory(out)
    args = [sys.executable, '-B', '-m', 'modal', 'deploy', '-m', 'pipeline_v2.deployments.modal_cm4_runtime.app']
    if not execute:
        return {'mode': 'DRY_RUN', 'argv': args, 'roles': ['cpu'], 'model_calls': 0}
    modal = client(plan)
    (preflight or _idle)(_owners(modal, plan))
    if (directory / 'admission.json').exists():
        raise RuntimeError('Query case admitted; collect saved CPU call, never redeploy')
    receipt_path = directory / 'cpu-deployment.json'
    if receipt_path.exists():
        return read_json(receipt_path)
    admission_path = directory / 'cpu-deployment-admission.json'
    if admission_path.exists():
        raise RuntimeError('Previous CPU deployment outcome uncertain; preserve its log')
    write_once(admission_path, {'preparation_sha256': digest(out / 'PREPARATION.json'), 'argv': args})
    cfg = load_configuration(root, env_file=root / 'pipeline_v2/.env')
    if cfg.snapshot() != plan['configuration']:
        raise RuntimeError('Local config changed after preparation')
    env = cfg.environment(os.environ)
    env.update(COLIEE_DEPLOYMENT_SNAPSHOT=str(root / plan['deployment_snapshot']['path']),
               COLIEE_DEPLOYMENT_SNAPSHOT_SHA256=plan['deployment_snapshot']['sha256'])
    log = directory / 'cpu-deploy.log'
    with log.open('xb') as stream:
        completed = subprocess.run(args, cwd=root, env=env, stdout=stream, stderr=subprocess.STDOUT, check=False)
    if completed.returncode:
        raise RuntimeError('CPU deployment failed; inspect immutable cpu-deploy.log')
    inspect_preparation(out, root)
    target = plan['configuration']['target']['apps']['cpu']
    method = modal.Function.from_name(target['app'], target['method'], environment_name=plan['environment']).hydrate()
    if not re.fullmatch(r'fu-[A-Za-z0-9]+', method.object_id):
        raise RuntimeError('CPU deployment did not expose a valid function identity')
    receipt = {'workspace': plan['workspace'], 'environment': plan['environment'], **target,
               'function_id': method.object_id, 'source_sha256': plan['expected_deployment_sources']['cpu']}
    result = {'receipt': receipt, 'preparation_sha256': digest(out / 'PREPARATION.json'),
              'source_pins': plan['source_pins'], 'log_sha256': digest(log),
              'provenance': 'successful pinned CPU deploy subprocess and post-deploy actual method lookup; not remote source hash attestation',
              'model_calls': 0}
    write_once(receipt_path, result)
    return result


def bind_targets(out, root, *, preflight=None, launch_builder=None):
    plan = inspect_preparation(out, root)
    out, root = Path(out).resolve(), Path(root).resolve()
    directory = _directory(out)
    if (directory / 'admission.json').exists():
        raise RuntimeError('Already admitted; use collect')
    modal = client(plan)
    (preflight or _idle)(_owners(modal, plan))
    cpu_deploy = read_json(directory / 'cpu-deployment.json')
    if cpu_deploy['preparation_sha256'] != digest(out / 'PREPARATION.json') or cpu_deploy['log_sha256'] != digest(directory / 'cpu-deploy.log'):
        raise RuntimeError('CPU deployment receipt differs')
    receipts = {}
    for role, entry in plan['configuration']['target']['apps'].items():
        if role == 'cpu':
            method = modal.Function.from_name(entry['app'], entry['method'], environment_name=plan['environment']).hydrate()
            expected = cpu_deploy['receipt']['function_id']
        else:
            instance = modal.Cls.from_name(entry['app'], entry['class'], environment_name=plan['environment'])()
            method = getattr(instance, entry['method']).hydrate()
            expected = plan['existing_targets'][role]
        if method.object_id != expected:
            raise RuntimeError('Actual target changed: ' + role)
        receipts[role] = {'workspace': plan['workspace'], 'environment': plan['environment'], **entry,
                          'function_id': method.object_id, 'source_sha256': plan['expected_deployment_sources'][role]}
    validate_binding(plan['configuration'], receipts, expected_sources=plan['expected_deployment_sources'])
    launch = {'version': 'cm4-configured-launch-v1', 'manifest_sha256': plan['manifest']['sha256'],
              'target_run_id': plan['run_id'], 'configuration': plan['configuration'], 'deployment_receipts': receipts,
              'query_id': plan['query_id'], 'allow_provider_execution': True,
              'max_new_controller_calls': plan['budgets']['controller']['max_requests']}
    if launch_builder is not None:
        launch = launch_builder(launch)
    from pipeline_v2.deployments.modal_cm4_runtime.configured_service import validate_launch
    validate_launch(launch, plan['manifest']['sha256'], plan['run_id'], plan['configuration'])
    _put_same(out / 'launch.json', launch)
    bound = deepcopy(plan)
    bound['configuration']['target']['function_ids'] = {role: receipts[role]['function_id'] for role in receipts}
    bound['execution_target'] = configured.target_of(bound['configuration'])
    bound['launch_sha256'] = digest(out / 'launch.json')
    bound['config_relative'] = plan['run_id'] + '-' + bound['launch_sha256'][:16] + '.json'
    launch_item = _pin(out / 'launch.json', root)
    launch_item['remote_path'] = 'specs/' + bound['config_relative']
    bound['upload_items'].append(launch_item)
    bound['upload_bytes'] += launch_item['bytes']
    _put_same(out / 'BOUND_PLAN.json', bound)
    return bound


def _bound(out, root, *, require_worktree=True):
    original = inspect_preparation(out, root, require_worktree=require_worktree)
    plan = read_json(Path(out) / 'BOUND_PLAN.json')
    launch = read_json(Path(out) / 'launch.json')
    snapshot = deepcopy(plan['configuration'])
    snapshot['target']['function_ids'] = deepcopy(original['configuration']['target']['function_ids'])
    restored = deepcopy(plan)
    restored['configuration'] = snapshot
    for key in ('execution_target', 'launch_sha256', 'config_relative'):
        restored.pop(key)
    restored['upload_bytes'] -= restored['upload_items'][-1]['bytes']
    restored['upload_items'] = restored['upload_items'][:-1]
    if restored != original or digest(Path(out) / 'launch.json') != plan['launch_sha256']:
        raise RuntimeError('Bound execution differs from immutable preparation')
    validate_binding(plan['configuration'], launch['deployment_receipts'], expected_sources=plan['expected_deployment_sources'])
    if launch['configuration'] != original['configuration'] or launch['target_run_id'] != original['run_id']:
        raise RuntimeError('Launch target/configuration differs')
    from pipeline_v2.deployments.modal_cm4_runtime.configured_service import validate_launch
    validate_launch(launch, original['manifest']['sha256'], original['run_id'], original['configuration'])
    expected = deepcopy(original)
    expected['configuration']['target']['function_ids'] = {role: receipt['function_id'] for role, receipt in launch['deployment_receipts'].items()}
    expected['execution_target'] = configured.target_of(expected['configuration'])
    expected['launch_sha256'] = digest(Path(out) / 'launch.json')
    expected['config_relative'] = original['run_id'] + '-' + expected['launch_sha256'][:16] + '.json'
    launch_item = _pin(Path(out).resolve() / 'launch.json', Path(root).resolve())
    launch_item['remote_path'] = 'specs/' + expected['config_relative']
    expected['upload_items'].append(launch_item)
    expected['upload_bytes'] += launch_item['bytes']
    if plan != expected:
        raise RuntimeError('Bound execution target or upload scope differs')
    return plan


def _remote_identical(volume, item, modal):
    h, size = sha256(), 0
    missing = (FileNotFoundError, modal.exception.NotFoundError)
    try:
        for chunk in volume.read_file(item['remote_path']):
            size += len(chunk)
            if size > item['bytes']:
                raise RuntimeError('Existing remote bytes differ; never overwrite')
            h.update(chunk)
    except missing:
        return False
    if size != item['bytes'] or h.hexdigest() != item['sha256']:
        raise RuntimeError('Existing remote bytes differ; never overwrite')
    return True


def upload(out, root, *, preflight=None):
    plan = _bound(out, root)
    out, root = Path(out).resolve(), Path(root).resolve()
    directory = _directory(out)
    modal = client(plan)
    (preflight or _idle)(_owners(modal, plan))
    volume = modal.Volume.from_name(plan['configuration']['target']['storage']['inputs'], environment_name=plan['environment']).hydrate()
    for index, item in enumerate(plan['upload_items']):
        source = contained(root, item['path'])
        if source.stat().st_size != item['bytes'] or digest(source) != item['sha256']:
            raise RuntimeError('Local upload bytes changed')
        receipt = directory / f'upload-{index:04d}.json'
        admission = directory / f'upload-{index:04d}-admission.json'
        if receipt.exists() and read_json(receipt).get('item') != item:
            raise RuntimeError('Foreign upload receipt')
        if _remote_identical(volume, item, modal):
            _put_same(receipt, {'item': item, 'status': 'VERIFIED_REMOTE_BYTES', 'provider_calls': 0})
            continue
        if admission.exists() or receipt.exists():
            raise RuntimeError('Prior upload uncertain or remote bytes missing; never resend/overwrite')
        write_once(admission, {'item': item, 'provider_calls': 0})
        with volume.batch_upload(force=False) as batch:
            batch.put_file(str(source), '/' + item['remote_path'])
        if not _remote_identical(volume, item, modal):
            raise RuntimeError('Uploaded bytes unavailable for verification')
        write_once(receipt, {'item': item, 'status': 'VERIFIED_REMOTE_BYTES', 'provider_calls': 0})
    return {'status': 'VERIFIED_UPLOADS', 'files': len(plan['upload_items']), 'bytes': plan['upload_bytes'], 'provider_calls': 0}


def _admission(plan):
    return {'version': VERSION, 'run_id': plan['run_id'], 'bundle_id': plan['bundle_id'],
            'stage': plan['stage'], 'manifest_sha256': plan['manifest']['sha256'],
            'launch_sha256': plan['launch_sha256'], 'cpu_function_id': plan['execution_target']['function_ids']['cpu'],
            'max_cpu_submissions': 1, 'allowance_reset': False}


def _effect_fence(plan, admission):
    return {**_admission(plan), 'claim_nonce': admission['claim_nonce']}


def _verify_submission(out, plan):
    directory = _directory(out)
    admission = read_json(directory / 'admission.json')
    if set(admission) != set(_admission(plan)) | {'claim_nonce'} or any(admission[k] != v for k, v in _admission(plan).items()):
        raise RuntimeError('Saved query case admission differs')
    if not re.fullmatch(r'[a-f0-9]{32}', admission['claim_nonce']):
        raise RuntimeError('Saved admission nonce differs')
    submission = read_json(directory / 'submission.json')
    if set(submission) != {'call_id', 'admission_sha256', 'bound_plan_sha256'} or submission['admission_sha256'] != digest(directory / 'admission.json') or submission['bound_plan_sha256'] != digest(Path(out) / 'BOUND_PLAN.json') or not re.fullmatch(r'fc-[A-Za-z0-9_-]+', submission['call_id']):
        raise RuntimeError('Saved query case submission differs')
    return submission


def submit(out, root, *, preflight=None):
    plan = _bound(out, root)
    directory = _directory(out)
    if (directory / 'admission.json').exists() or (directory / 'submission.json').exists():
        raise RuntimeError('Already admitted or unknown; collect saved call, never resubmit')
    for index, item in enumerate(plan['upload_items']):
        if read_json(directory / f'upload-{index:04d}.json') != {'item': item, 'status': 'VERIFIED_REMOTE_BYTES', 'provider_calls': 0}:
            raise RuntimeError('Upload verification incomplete')
    modal = client(plan)
    owners = _owners(modal, plan)
    (preflight or _idle)(owners)
    function = configured.lookup(modal, plan['execution_target'], 'cpu')
    for role in ('controller', 'embedding', 'reranker'):
        configured.lookup(modal, plan['execution_target'], role)
    fence = 'configured-operator:' + plan['run_id']
    if owners.get(fence) is not None or owners.get('configured-run:' + plan['run_id']) is not None:
        raise RuntimeError('Query case remotely admitted; do not recreate or resend')
    admission = {**_admission(plan), 'claim_nonce': uuid.uuid4().hex}
    write_once(directory / 'admission.json', admission)
    if owners.put(fence, _effect_fence(plan, admission), skip_if_exists=True) is not True:
        raise RuntimeError('Operator fence already exists or uncertain; never resend')
    call = function.spawn(plan['bundle_id'], plan['run_id'], plan['stage'], plan['config_relative'])
    call_id = getattr(call, 'object_id', None)
    if not isinstance(call_id, str) or not re.fullmatch(r'fc-[A-Za-z0-9_-]+', call_id):
        raise RuntimeError('Unknown CPU spawn; preserve admission and fence, never resend')
    value = {'call_id': call_id, 'admission_sha256': digest(directory / 'admission.json'),
             'bound_plan_sha256': digest(Path(out) / 'BOUND_PLAN.json')}
    write_once(directory / 'submission.json', value)
    return value


def collect(out, root):
    plan = _bound(out, root, require_worktree=False)
    directory = _directory(out)
    submission = _verify_submission(out, plan)
    result_path = directory / 'result.json'
    if result_path.exists():
        value = read_json(result_path)
        if (value.get('submission_sha256') != digest(directory / 'submission.json')
                or value.get('bound_plan_sha256') != digest(Path(out) / 'BOUND_PLAN.json')
                or value.get('receipt', {}).get('call_id') != submission['call_id']
                or value.get('receipt', {}).get('request_id') != plan['run_id']
                or value.get('result', {}).get('query_id') != plan['query_id']):
            raise RuntimeError('Saved CPU result binding differs')
        saved_raw = read_json(directory / 'returned-raw.json')
        if (saved_raw.get('raw') != value['result'] or saved_raw.get('receipt') != value['receipt']
                or saved_raw.get('call_id') != submission['call_id']
                or saved_raw.get('bound_plan_sha256') != digest(Path(out) / 'BOUND_PLAN.json')):
            raise RuntimeError('Saved CPU result differs from returned raw')
        return value
    modal = client(plan)
    owners = _owners(modal, plan)
    if owners.get('configured-operator:' + plan['run_id']) != _effect_fence(plan, read_json(directory / 'admission.json')):
        raise RuntimeError('Operator remote fence differs; collect cannot authorize resend')
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    receipt = {'request_id': plan['run_id'], 'call_id': submission['call_id']}
    raw_path = directory / 'returned-raw.json'
    if raw_path.exists():
        saved = read_json(raw_path)
        if saved.get('call_id') != submission['call_id'] or saved.get('bound_plan_sha256') != digest(Path(out) / 'BOUND_PLAN.json'):
            raise RuntimeError('Saved returned raw binding differs')
        raw = saved['raw']
        receipt = saved['receipt']
    else:
        raw = ModalQwenTransport._wait_for_result(modal.FunctionCall.from_id(submission['call_id']), receipt,
                component='configured_query_case', poll_seconds=plan['configuration']['resources']['result_poll_seconds'],
                reconnect_seconds=plan['configuration']['resources']['result_reconnect_seconds'])
        write_once(raw_path, {'call_id': submission['call_id'], 'bound_plan_sha256': digest(Path(out) / 'BOUND_PLAN.json'),
                              'raw': raw, 'receipt': receipt})
    if receipt.get('call_id') != submission['call_id'] or receipt.get('request_id') != plan['run_id']:
        raise RuntimeError('Returned raw receipt belongs to another saved call or run')
    # The configured service returns native-result directly, not the legacy wrapper.
    if (not isinstance(raw, dict) or raw.get('query_id') != plan['query_id']
            or raw.get('status') not in ('complete', 'partial', 'failure', 'unknown')
            or (raw.get('prediction') is not None and
                (not isinstance(raw['prediction'], list) or any(not isinstance(value, str) for value in raw['prediction'])))):
        diagnostic = {'raw': raw, 'receipt': receipt, 'resend_authorized': False}
        _put_same(directory / 'unexpected-result.json', diagnostic)
        raise RuntimeError('Unexpected configured CPU result; preserve raw and saved call')
    value = {'result': raw, 'receipt': receipt, 'submission_sha256': digest(directory / 'submission.json'),
             'bound_plan_sha256': digest(Path(out) / 'BOUND_PLAN.json'), 'provider_calls_sent_by_collect': 0,
             'historical_runs_not_imported': True, 'quality_upgrade_claim': False}
    write_once(result_path, value)
    return value


def export_review(out, root):
    """Fetch the hash-bound final review after collection; no provider calls."""
    plan = _bound(out, root, require_worktree=False)
    envelope = collect(out, root)
    result = envelope['result']
    ref = result.get('terminal_review')
    if ref is None:
        return {'status': 'NO_TERMINAL_REVIEW', 'run_status': result['status'], 'provider_calls': 0}
    if (not isinstance(ref, dict) or ref.get('path') != 'work/terminal-review.json'
            or not isinstance(ref.get('sha256'), str) or not re.fullmatch(r'[a-f0-9]{64}', ref['sha256'])
            or type(ref.get('bytes')) is not int or not 0 < ref['bytes'] <= 512 * 1024**2):
        raise RuntimeError('Unexpected terminal review blob descriptor')
    path = _directory(out) / 'terminal-review.json'
    if path.exists():
        raw = path.read_bytes()
    else:
        modal = client(plan)
        volume = modal.Volume.from_name(plan['configuration']['target']['storage']['state'], environment_name=plan['environment']).hydrate()
        chunks, size = [], 0
        for chunk in volume.read_file('runs/' + plan['run_id'] + '/blobs/' + ref['sha256']):
            size += len(chunk)
            if size > ref['bytes']:
                raise RuntimeError('Terminal review exceeds the bound size')
            chunks.append(chunk)
        raw = b''.join(chunks)
    if len(raw) != ref['bytes'] or sha256(raw).hexdigest() != ref['sha256']:
        raise RuntimeError('Terminal review blob differs from collected CPU result')
    parsed = json.loads(raw)
    if parsed.get('query_id') != plan['query_id'] or parsed.get('gold_included') is not False or parsed.get('prediction') != result.get('prediction'):
        raise RuntimeError('Terminal review query case/prediction differs')
    if not path.exists():
        with path.open('xb') as stream:
            stream.write(raw)
    return {'status': 'EXPORTED_TERMINAL_REVIEW', 'path': str(path), 'sha256': ref['sha256'], 'provider_calls': 0}


def run(out, root, *, dry_run=False):
    plan = inspect_preparation(out, root, require_worktree=not (_directory(out) / 'submission.json').exists())
    directory = _directory(out)
    if (directory / 'submission.json').exists():
        return {'mode': 'COLLECT_SAVED_CALL', 'provider_calls': 0} if dry_run else collect(out, root)
    if (directory / 'admission.json').exists():
        raise RuntimeError('Admitted without saved call ID; unknown, never resend')
    if dry_run:
        return {'mode': 'DRY_RUN', 'run_id': plan['run_id'], 'query_id': plan['query_id'],
                'configured_version': plan['configured_version'], 'provider_calls': 0,
                'deploy': deploy_cpu(out, root), 'upload_bytes': plan['upload_bytes'],
                'budgets': plan['budgets'], 'fresh_from_before_survey': True,
                'steps': ['verify idle owner', 'deploy CPU only', 'bind actual targets', 'verify/upload exact bytes', 'submit once', 'collect same call']}
    deploy_cpu(out, root, execute=True)
    bind_targets(out, root)
    upload(out, root)
    submit(out, root)
    return collect(out, root)
