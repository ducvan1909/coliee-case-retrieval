"""One fresh configured v3 query case; no RPC at import or preparation."""
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import json

from pipeline_v2.experiments.cm4_modal_runtime import configured_operator as base
from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, digest, read_json, write_once

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
RUN = 'cpu-qwen38-053591-paired-20261205-01'
QUERY = '053591.txt'
CONFIGURED = 'cm4-configured-fresh-v3'
OLD = 'pipeline_v2/reviews/cm4_qwen38_case_053591_20261205'
MONITOR_POLICY = {'version': 'cm4-ag-loop-monitor-v1', 'mode': 'AG_supervision',
    'runtime_guard_mode': 'warn', 'cycle_limit': 3, 'no_progress_limit': 6,
    'confirm_controller_turns_after_threshold': 2, 'automatic_candidate_transition': False}


def _same(path, value):
    return base._put_same(path, value)


def _policy(plan, root):
    if (plan.get('run_id') != RUN or plan.get('query_id') != QUERY
            or plan.get('configured_version') != CONFIGURED
            or plan.get('monitor_policy') != MONITOR_POLICY
            or plan.get('stage') != 'configured-fresh'):
        raise RuntimeError('Fresh paired-source run scope differs')
    local = read_json(Path(root) / plan['local_spec']['path'])
    if (local.get('version') != CONFIGURED or local['options'].get('evidence_continuity_policy') != 'paired_source_v1'
            or local['options'].get('query_source_context_policy') != 'writer_source_v1'
            or local.get('inherited_parent_state') is not False or local.get('allow_provider_execution') is not False):
        raise RuntimeError('Fresh v3 paired/writer policies must be active without old state')
    if [plan['budgets'][key]['max_requests'] for key in ('controller', 'embedding', 'reranker')] != [1109, 46, 24]:
        raise RuntimeError('Fresh allowance changed')
    return plan


def prepare(root=ROOT, out=OUT):
    root, out = Path(root).resolve(), Path(out).resolve()
    if (out / 'PREPARATION.json').exists():
        return inspect(out, root)
    initial = base.prepare(root, out / 'local-preparation', query_id=QUERY, run_id=RUN)
    plan = deepcopy(initial)
    local_spec = out / 'local-preparation/LOCAL_SPEC.json'
    plan['local_spec'] = base._pin(local_spec, root)
    plan['monitor_policy'] = deepcopy(MONITOR_POLICY)
    # A same-account verified upload is a source reference, never old run state.
    old_plan = read_json(root / OLD / 'PREPARATION.json')
    old_receipt = read_json(root / OLD / 'execution/upload-0000.json')
    old_bound = read_json(root / OLD / 'BOUND_PLAN.json')
    if (old_plan['workspace'] != plan['workspace'] or old_plan['environment'] != plan['environment']
            or old_plan['base_manifest']['sha256'] != plan['base_manifest']['sha256']
            or old_receipt != {'item': old_plan['upload_items'][0], 'provider_calls': 0,
                               'status': 'VERIFIED_REMOTE_BYTES'}
            or old_bound['manifest'] != old_plan['manifest']):
        raise RuntimeError('Same-account archive upload proof differs')
    manifest = read_json(root / plan['manifest']['path'])
    pointer = Path(root / plan['manifest']['path']).parent / 'archive-reference.json'
    write_once(pointer, reference(manifest, old_plan['bundle_id']))
    removed = plan['upload_items'].pop(0)
    if (removed['sha256'], removed['bytes']) != (old_receipt['item']['sha256'], old_receipt['item']['bytes']):
        raise RuntimeError('Verified base archive differs from fresh inherited archive')
    plan['upload_bytes'] -= removed['bytes']
    pointer_item = base._pin(pointer, root)
    pointer_item['remote_path'] = 'bundles/' + plan['bundle_id'] + '/archive-reference.json'
    plan['upload_items'].append(pointer_item)
    plan['archive_reuse'] = {'source_bundle_id': old_plan['bundle_id'],
        'source_manifest': old_plan['manifest'], 'base_manifest': old_plan['base_manifest'],
        'archive': old_receipt['item'], 'scope': 'verified same-account input bytes, no checkpoint import',
        'remote_revalidation_required': True}
    for relative in (OLD + '/PREPARATION.json', OLD + '/BOUND_PLAN.json', OLD + '/execution/upload-0000.json',
                     'pipeline_v2/docs/CM4_AG_MONITORING.md'):
        plan['proof_pins'][relative] = digest(root / relative)
    for name in ('package.py', 'run_ag.py', 'prepare.py', 'monitoring.py'):
        path = out / name
        plan['source_pins'][path.relative_to(root).as_posix()] = digest(path)
    plan['proof_pins'][plan['local_spec']['path']] = plan['local_spec']['sha256']
    write_once(out / 'PREPARATION.json', plan)
    return inspect(out, root)


def inspect(out=OUT, root=ROOT, *, require_worktree=True):
    plan = base.inspect_preparation(out, root, require_worktree=require_worktree)
    _policy(plan, root)
    item = plan['local_spec']
    if digest(contained(root, item['path'])) != item['sha256']:
        raise RuntimeError('Frozen local v3 spec differs')
    manifest = read_json(Path(root) / plan['manifest']['path'])
    pointer = Path(root) / plan['manifest']['path']
    pointer = pointer.parent / 'archive-reference.json'
    if read_json(pointer) != reference(manifest, plan['archive_reuse']['source_bundle_id']):
        raise RuntimeError('Archive reuse pointer differs')
    return plan


def _entries(volume, path, modal):
    try:
        return list(volume.iterdir(path, recursive=True))
    except (FileNotFoundError, modal.exception.NotFoundError):
        return []


def preflight(plan, root, out):
    """Read-only gates before any deploy/upload/admission. Never releases an owner."""
    def check(owners):
        base._idle(owners)
        if (owners.get('configured-operator:' + RUN) is not None
                or owners.get('configured-run:' + RUN) is not None):
            raise RuntimeError('Remote fresh run fence exists; preserve it and collect saved call')
        modal = base.client(plan)
        state = modal.Volume.from_name(plan['configuration']['target']['storage']['state'],
                                       environment_name=plan['environment']).hydrate()
        if _entries(state, 'runs/' + RUN, modal):
            raise RuntimeError('Remote fresh run state exists; never redeploy or resubmit')
        volume = modal.Volume.from_name(plan['configuration']['target']['storage']['inputs'],
                                        environment_name=plan['environment']).hydrate()
        source = plan['archive_reuse']
        prefix = 'bundles/' + source['source_bundle_id']
        for name, item in (('manifest.json', source['source_manifest']), ('base-manifest.json', source['base_manifest'])):
            expected = {**item, 'remote_path': prefix + '/' + name}
            if not base._remote_identical(volume, expected, modal):
                raise RuntimeError('Verified remote archive manifest is missing')
        entries = [entry for entry in _entries(volume, prefix, modal)
                   if str(getattr(entry, 'path', '')).lstrip('/') == prefix + '/bundle.tar']
        if len(entries) != 1 or getattr(entries[0], 'size', None) != source['archive']['bytes']:
            raise RuntimeError('Verified remote base archive is missing or changed size')
        return {'status': 'IDLE_AND_VERIFIED_ARCHIVE', 'provider_calls': 0}
    return check


def start(out=OUT, root=ROOT, *, dry_run=False):
    out, root = Path(out).resolve(), Path(root).resolve()
    saved = (out / 'execution/submission.json').exists()
    plan = inspect(out, root, require_worktree=not saved)
    if saved:
        base._verify_submission(out, base._bound(out, root, require_worktree=False))
        return {'mode': 'SAVED_CALL_ONLY', 'submission': read_json(out / 'execution/submission.json'),
                'provider_calls': 0, 'next': '--monitor-once or --collect-only; no redeploy/resubmit'}
    if (out / 'execution/admission.json').exists():
        raise RuntimeError('CPU admission has no saved call ID: unknown, never resend')
    if (out / 'execution/stop-request.json').exists():
        raise RuntimeError('Stop requested; this package cannot start another call')
    if dry_run:
        return {'mode': 'DRY_RUN', 'run_id': RUN, 'query_case': QUERY, 'configured_version': CONFIGURED,
                'provider_calls': 0, 'deploy_calls': 0, 'network_requests': 0,
                'deploy_roles': ['cpu'], 'archive_upload_reused': True, 'upload_bytes': plan['upload_bytes'],
                'budgets': plan['budgets'], 'fresh_from_before_survey': True,
                'monitor_policy': plan['monitor_policy'], 'owner_release_authorized': False,
                'steps': ['verify owner idle and empty fresh namespace', 'verify same-account source archive',
                          'deploy CPU only', 'bind actual targets', 'upload small overlay/spec', 'submit once',
                          'return saved call for AG monitoring; collect separately']}
    modal = base.client(plan)
    check = preflight(plan, root, out)
    check(base._owners(modal, plan))
    directory = base._directory(out)
    scope_path = directory / 'operator-scope.json'
    fixed_scope = {'run_id': RUN, 'manifest_sha256': plan['manifest']['sha256'], 'monitor_policy': plan['monitor_policy']}
    if scope_path.exists():
        scope = read_json(scope_path)
        if set(scope) != set(fixed_scope) | {'started_at_utc'} or any(scope[k] != v for k, v in fixed_scope.items()):
            raise RuntimeError('Saved operator scope differs')
    else:
        write_once(scope_path, {**fixed_scope, 'started_at_utc': datetime.now(timezone.utc).isoformat()})
    base.deploy_cpu(out, root, execute=True, preflight=check)
    base.bind_targets(out, root, preflight=check)
    base.upload(out, root, preflight=check)
    submission = base.submit(out, root, preflight=check)
    return {'mode': 'SUBMITTED_ONCE_MONITOR_NOW', 'submission': submission,
            'next': '--monitor-once repeatedly; stop confirmed loops; --collect-only only for this call'}


def collect(out=OUT, root=ROOT):
    inspect(out, root, require_worktree=False)
    result = base.collect(out, root)
    return {'result': result, 'review': base.export_review(out, root)}


def saved(out=OUT, root=ROOT):
    plan = inspect(out, root, require_worktree=False)
    bound = base._bound(out, root, require_worktree=False)
    submission = base._verify_submission(out, bound)
    modal = base.client(plan)
    owners = base._owners(modal, plan)
    if owners.get('configured-operator:' + RUN) != base._effect_fence(bound, read_json(Path(out) / 'execution/admission.json')):
        raise RuntimeError('Saved run remote operator fence differs')
    return bound, submission, modal
