"""AG successor for the verified pre-provider gate failure; no owner reset."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from pipeline_v2.deployments.modal_cm4_runtime import configured_preprovider_recovery as service
from pipeline_v2.experiments.cm4_modal_runtime import configured_operator as base
from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest, contained


def verify_local_proof(proof, directory, root):
    from pipeline_v2.agent_harness.contracts import fingerprint
    service.require(fingerprint(proof) == service.PROOF_SHA, 'predecessor proof changed')
    for name, pin in proof['local_artifact_pins'].items():
        service.require(digest(contained(root, name)) == pin, 'old local artifact changed: ' + name)
    state = Path(directory) / 'predecessor-state'
    files = {p.relative_to(state).as_posix(): {'sha256': digest(p), 'bytes': p.stat().st_size}
             for p in state.rglob('*') if p.is_file()}
    service.require(files == proof['files'], 'exported predecessor state changed')
    generation = read_json(state / 'generations/00000000000000000001.json')
    raw = (state / 'generations/00000000000000000001.json').read_bytes()
    service.require((state / 'generations/00000000000000000001.sha256').read_text().strip() == sha256(raw).hexdigest(),
                    'generation seal differs')
    old = proof['source_launch']
    service.require(generation['binding'] == {'bundle_sha256': old['manifest_sha256'], 'run_id': service.OLD_RUN}
                    and generation['reason'] == 'configured_initialized_before_provider'
                    and generation['ordinal'] == 1 and generation['kind'] == 'base'
                    and generation['parent_sha256'] is None
                    and set(generation['files']) == {'work/configured-spec.json'}
                    and all(generation[k] == {} for k in ('stores', 'store_snapshots', 'tails')),
                    'checkpoint is not the exact pre-provider cut')
    record = generation['files']['work/configured-spec.json']
    spec_path = state / 'blobs' / record['sha256']
    service.require(spec_path.stat().st_size == record['bytes'] and digest(spec_path) == record['sha256'],
                    'old configured spec blob differs')
    spec = read_json(spec_path)
    service.require(spec['version'] == 'cm4-configured-fresh-v2' and spec['allow_provider_execution'] is True
                    and spec['query_id'] == '053591.txt' and spec['manifest_sha256'] == old['manifest_sha256']
                    and spec['inherited_parent_state'] is False,
                    'unexpected failed configured spec')
    return {'status': 'VERIFIED_LOCAL_ZERO_PROVIDER_PREFIX', 'provider_calls': 0}


def prepare(root, out):
    root, out = Path(root).resolve(), Path(out).resolve()
    proof = read_json(out / 'PREDECESSOR.json')
    verify_local_proof(proof, out, root)
    if (out / 'PREPARATION.json').exists():
        return base.inspect_preparation(out, root)
    draft = out / 'local-preparation'
    initial = base.prepare(root, draft, run_id=service.RUN)
    plan = deepcopy(initial)
    plan['stage'] = service.STAGE
    plan['predecessor_proof'] = {'path': (out / 'PREDECESSOR.json').relative_to(root).as_posix(),
                                 'sha256': digest(out / 'PREDECESSOR.json')}
    plan['retained_predecessor_owner'] = True
    plan['provider_allowance_scope'] = 'unchanged 1109/46/24 minus proven zero used by predecessor; no reset'
    manifest_path = root / plan['manifest']['path']
    manifest = read_json(manifest_path)
    old_bundle = proof['source_launch']['manifest_sha256'][:24]
    pointer = manifest_path.parent / 'archive-reference.json'
    write_once(pointer, reference(manifest, old_bundle))
    # The verified archive is already on this same account. Extraction still
    # verifies all inherited files; never upload or copy the base a second time.
    removed = plan['upload_items'].pop(0)
    plan['reused_archive'] = {**removed, 'remote_path': 'bundles/' + old_bundle + '/bundle.tar'}
    plan['upload_bytes'] -= removed['bytes']
    pointer_item = base._pin(pointer, root)
    pointer_item['remote_path'] = 'bundles/' + plan['bundle_id'] + '/archive-reference.json'
    plan['upload_items'].append(pointer_item)
    for path in [Path(__file__).resolve(), Path(service.__file__).resolve()]:
        plan['source_pins'][path.relative_to(root).as_posix()] = digest(path)
    plan['proof_pins'][plan['predecessor_proof']['path']] = plan['predecessor_proof']['sha256']
    for path in (out / 'predecessor-state').rglob('*'):
        if path.is_file():
            plan['proof_pins'][path.relative_to(root).as_posix()] = digest(path)
    write_once(out / 'PREPARATION.json', plan)
    return base.inspect_preparation(out, root)


def _preflight(plan, root, out):
    proof = read_json(Path(root) / plan['predecessor_proof']['path'])
    def check(owners):
        verify_local_proof(proof, out, root)
        service.require(owners.get(service.FENCE) is None
                        and owners.get('configured-operator:' + service.RUN) is None,
                        'successor already remotely admitted; collect saved call and never redeploy')
        modal = base.client(plan)
        volume = modal.Volume.from_name(plan['configuration']['target']['storage']['state'],
                                       environment_name=plan['environment']).hydrate()
        try:
            existing = list(volume.iterdir('runs/' + service.RUN, recursive=True))
        except (FileNotFoundError, modal.exception.NotFoundError):
            existing = []
        service.require(not existing, 'successor state already exists; do not deploy or submit again')
        def load_state():
            prefix = 'runs/' + service.OLD_RUN
            files = {}
            for item in volume.iterdir(prefix, recursive=True):
                if getattr(getattr(item, 'type', None), 'name', None) == 'DIRECTORY':
                    continue
                name = str(item.path).lstrip('/')
                service.require(name.startswith(prefix + '/'), 'unexpected predecessor remote path')
                relative = name[len(prefix) + 1:]
                service.require(relative in proof['files'], 'unexpected predecessor state file')
                expected = proof['files'][relative]
                h, size = sha256(), 0
                for chunk in volume.read_file(name):
                    size += len(chunk)
                    service.require(size <= expected['bytes'], 'predecessor remote size grew')
                    h.update(chunk)
                files[relative] = {'sha256': h.hexdigest(), 'bytes': size}
            return files
        return service.inspect_proof(proof, owners, load_state=load_state)
    return check


def run(out, root, *, dry_run=False, collect_only=False):
    out, root = Path(out).resolve(), Path(root).resolve()
    folder = base._directory(out)
    saved_call = (folder / 'submission.json').exists()
    plan = base.inspect_preparation(out, root, require_worktree=not (saved_call or collect_only))
    if saved_call or collect_only:
        return {'mode': 'COLLECT_SAVED_CALL', 'provider_calls': 0} if dry_run else base.collect(out, root)
    if (folder / 'admission.json').exists():
        raise RuntimeError('Unknown admitted CPU spawn; preserve fences and never resend')
    proof = read_json(root / plan['predecessor_proof']['path'])
    verify_local_proof(proof, out, root)
    if dry_run:
        return {'mode': 'DRY_RUN', 'run_id': service.RUN, 'query_case': '053591.txt',
                'provider_calls': 0, 'deploy_calls': 0, 'deploy': base.deploy_cpu(out, root),
                'upload_bytes': plan['upload_bytes'], 'archive_upload_reused': True,
                'owner_cleared': False, 'budgets': plan['budgets'],
                'prior_provider_calls': 0, 'prior_CPU_billing': None}
    check = _preflight(plan, root, out)
    base.deploy_cpu(out, root, execute=True, preflight=check)
    def launch_builder(normal):
        launch = {**normal, 'version': service.VERSION, 'predecessor_proof': proof}
        service.validate_launch(launch, plan['manifest']['sha256'], service.RUN, plan['configuration'])
        return launch
    base.bind_targets(out, root, preflight=check, launch_builder=launch_builder)
    base.upload(out, root, preflight=check)
    base.submit(out, root, preflight=check)
    return base.collect(out, root)
