"""Read-only inventory and explicitly requested packaging of existing CM4 data.

No corpus embedding is computed, no old JSON/path/seal is rewritten, and labels
or credentials are never selected for the execution bundle.
"""
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import tarfile
import shutil
import sys
from time import perf_counter
from copy import deepcopy
import os
import re
from pipeline_v2.checkpoint_tracking import mutation,file_written

VERSION = 'cm4-modal-bundle-v1'
CHUNK = 8 * 1024**2


def safe_relative(value):
    if (not isinstance(value, str) or not value or '\\' in value or ':' in value
            or PureWindowsPath(value).drive):
        raise ValueError('Bundle paths must be portable relative POSIX paths')
    path = PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or path.as_posix() != value or value == '.':
        raise ValueError('Bundle path escaped its root')
    return path


def digest(path):
    result = sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(CHUNK), b''):
            result.update(chunk)
    return result.hexdigest()


def contained(root, relative):
    safe_relative(relative)
    root = Path(root).resolve()
    path = root / relative
    if path.is_symlink() or not path.resolve().is_relative_to(root):
        raise ValueError('Bundle symlink or escaped path')
    for parent in path.parents:
        if parent == root:
            break
        if parent.is_symlink():
            raise ValueError('Bundle symlink ancestor')
    return path


def read_json(path):
    return json.loads(Path(path).read_bytes())


def verified_source_digest(root,relative,expected,manifest):
    """Active sources must exist; only declared base compatibility may use archive."""
    compatibility=manifest.get('layer',{}).get('historical_compatibility_files',[])
    if relative in compatibility:
        from pipeline_v2.compatibility.cm4_sources import source_bytes
        # Pinned original base revision, not current extracted legacy bytes.
        return sha256(source_bytes(relative,expected)).hexdigest()
    return digest(contained(root,relative))


@mutation
def write_once(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')
    file_written(path)


def runtime_profile_file(name):
    return (isinstance(name, str) and name.endswith('.json') and
            name.startswith(('pipeline_v2/configs/runtime/', 'pipeline_v2/configs/models/',
                             'pipeline_v2/configs/policies/')) and safe_relative(name))


def controller_tokenizer_asset(name):
    """Only the two content-pinned renderer assets may extend a code overlay."""
    if not isinstance(name,str):return False
    path=safe_relative(name)
    return (len(path.parts)==4 and path.parts[:2]==('cache','tokenizers')
            and path.name in ('tokenizer.json','chat_template.jinja'))


def _configuration_profile(root, name):
    """Resolve local runtime wrappers to their declared configuration entry."""
    entry = read_json(contained(root, name))
    if entry.get('schema_version') in (
            'cm4-local-runtime-entry-v1', 'cm4-local-runtime-entry-v2',
            'cm4-local-runtime-entry-v3', 'cm4-local-runtime-entry-v4'):
        configuration = entry.get('configuration')
        if not runtime_profile_file(configuration) or not configuration.startswith('pipeline_v2/configs/runtime/'):
            raise ValueError('Invalid local runtime configuration profile')
        return configuration
    return name


def configured_tokenizer_assets(root, profiles):
    """Resolve declared model assets, never recursively include a tokenizer cache."""
    assets={}
    for name in sorted(profiles):
        if not name.startswith('pipeline_v2/configs/runtime/') or not name.endswith('.json'):continue
        entry=read_json(contained(root,_configuration_profile(root,name)))
        model=read_json(contained(root,entry['models']['controller']))
        if set(model['assets'])!={'tokenizer.json','chat_template.jinja'}:
            raise ValueError('Unexpected controller tokenizer assets')
        for filename,pin in model['assets'].items():
            relative=(PurePosixPath(model['tokenizer_dir'])/filename).as_posix()
            if not controller_tokenizer_asset(relative):raise ValueError('Unsafe controller tokenizer asset')
            path=contained(root,relative)
            if not path.is_file() or digest(path)!=pin:
                raise ValueError('Configured controller tokenizer asset differs: '+relative)
            if relative in assets and assets[relative]!=pin:raise ValueError('Conflicting tokenizer asset pins')
            assets[relative]=pin
    return assets


def overlay_source_allowed(name, *, configuration=False):
    return (_code_or_config(name) and name.endswith('.py')) or bool(configuration and
        (runtime_profile_file(name) or controller_tokenizer_asset(name)))


def selected_files(root):
    """Closed dependency roots for the accepted full train/sparse runtime only."""
    root = Path(root).resolve()
    artifact_names = (
        'm0_20261105_v2', 'm1_20261105_v2', 'm2_navigation_20261106_v3',
        'm2_passages_20261106_v1', 'm3_full_train_20261108_v1',
        'm3_sparse_20261110_v1', 'm3_opt_v2_index_20261108_v1',
        'm3_opt_v2_index_20261108_v1_runtime', 'm3_opt_v2_compat_20261108_v1',
        'm3_full_search_runtime_v1')
    roots = ['data/task1_train_files_2026/cases', 'pipeline_v2/configs',
             'pipeline_v2/vendor/qwen3_embedding_4b_tokenizer',
             'cache/tokenizers/qwen36_27b_fp8', 'cache/gw3', 'cache/c3full']
    roots.extend('pipeline_v2/artifacts/'+name for name in artifact_names)
    selected = set()
    for relative in roots:
        base = contained(root, relative)
        if not base.is_dir():
            raise ValueError('Required bundle directory missing: '+relative)
        for path in base.rglob('*'):
            if path.is_symlink():
                raise ValueError('Bundle cannot contain symlinks')
            if (path.is_file() and '__pycache__' not in path.parts and path.suffix not in ('.pyc', '.pyo')
                    and path.name != 'evaluator_metadata.json'
                    and not any('gold' in part.lower() or 'label' in part.lower()
                                for part in path.relative_to(root).parts)):
                selected.add(path.relative_to(root).as_posix())
    if any(runtime_profile_file(n) for n in selected):
        from pipeline_v2.configuration import profile_closure
        for name in sorted(selected.copy()):
            if name.startswith('pipeline_v2/configs/runtime/') and name.endswith('.json'):
                selected.update(profile_closure(root, _configuration_profile(root, name)))
        selected.update(configured_tokenizer_assets(root,selected))
    from .source_closure import source_closure
    selected.update(source_closure(root))
    selected.add('pipeline_v2/reviews/m3_full_ag_review_v1/step5_verify_stdout.json')
    # The accepted V2 compatibility index still revalidates its pilot manifest
    # and declared upstream files. Do not weaken that guard during relocation.
    index = read_json(root/'pipeline_v2/artifacts/m3_opt_v2_index_20261108_v1/manifest.json')
    selected.update(index['upstream_fingerprints'])
    selected.add(index['profile']['baseline_run']+'/pilot_manifest.json')
    selected.add(index['profile']['baseline_run']+'/manifest.sha256.json')
    # Only historical operational accounting, never evaluation labels/gold.
    for relative in (
        'pipeline_v2/reviews/cm4_gpu_wave_actual_20261129/audit.json',
        'pipeline_v2/reviews/cm4_citation_completion_interrupted_20261129/audit.json'):
        if contained(root, relative).is_file():
            selected.add(relative)
    for relative in sorted(selected):
        safe_relative(relative)
        parts = [part.lower() for part in PurePosixPath(relative).parts]
        if any(part == '.env' or part.startswith('.env.') or part in ('.git', '.aws') or 'credential' in part for part in parts):
            raise ValueError('Credential path forbidden in execution bundle')
        yield relative


def prepare_bundle(root, output, *, pack=False):
    root, output = Path(root).resolve(), Path(output).resolve()
    if output.exists():
        raise ValueError('Bundle requires a fresh output directory')
    paths = list(selected_files(root))
    sizes = {name: contained(root, name).stat().st_size for name in paths}
    if pack:
        parent = output.parent
        while not parent.exists():
            parent = parent.parent
        if shutil.disk_usage(parent).free < sum(sizes.values()) + 512*1024**2:
            raise ValueError('Insufficient local space for archive plus 512 MiB margin')
    started = perf_counter()
    files = {}
    completed_bytes = 0
    for number, name in enumerate(paths, 1):
        path = contained(root, name)
        before = path.stat()
        value = digest(path)
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('Source changed while inventorying: '+name)
        files[name] = {'sha256': value, 'bytes': after.st_size}
        completed_bytes += after.st_size
        if number == 1 or number % 2000 == 0 or number == len(paths):
            print(json.dumps({'phase': 'bundle_hashing', 'files_done': number, 'files_total': len(paths),
                              'bytes_done': completed_bytes, 'elapsed_seconds': perf_counter()-started}),
                  file=sys.stderr, flush=True)
    parent_spec = next(name for name in paths if name.startswith('cache/c3full/jobs/') and name.endswith('/spec.json'))
    spec = read_json(root/parent_spec)
    full = read_json(root/'pipeline_v2/artifacts/m3_full_train_20261108_v1/manifest.json')
    audit = read_json(root/'pipeline_v2/reviews/cm4_gpu_wave_actual_20261129/audit.json')
    campaign = audit['campaign']
    # Extract the uncompleted search from the immutable parent ledger.
    import sqlite3
    ledger_relative = parent_spec.rsplit('/', 1)[0]+'/native/session/events.sqlite3'
    db = sqlite3.connect(contained(root, ledger_relative).as_uri()+'?mode=ro', uri=True)
    try:
        events = [json.loads(row[0]) for row in db.execute('SELECT record FROM events ORDER BY seq')]
    finally:
        db.close()
    from pipeline_v2.agent_harness.ledger import RunState
    state = RunState(events)
    usage = state.usage()
    wave = read_json(root/'cache/gw3/plan.json')
    wave_usage = read_json(root/'cache/gw3/runs/0001.json')['usage']
    remaining_budgets = {
        'controller': {**spec['controller_budget'],
                       'max_requests': spec['controller_budget']['max_requests']-usage['requests'],
                       'max_actions': spec['controller_budget']['max_actions']-usage['actions'],
                       'max_input_tokens': spec['controller_budget']['max_input_tokens']-usage['charged_input_tokens'],
                       'max_total_tokens': spec['controller_budget']['max_total_tokens']-usage['charged_input_tokens']-usage['charged_output_tokens']},
        'embedding': {'max_requests': campaign['remaining_child_allowance']['embedding'],
                      'max_input_tokens': wave['runtime']['remaining_parent_allowance']['embedding']['max_input_tokens']-wave_usage['embedding']['reserved_input_tokens']},
        'reranker': {'max_requests': campaign['remaining_child_allowance']['reranker'],
                     'max_reserved_tokens': wave['runtime']['remaining_parent_allowance']['reranker']['max_reserved_tokens']-wave_usage['reranker']['reserved_pair_tokens']}}
    blocked = []
    for pending in (state.active_action, state.pending_action):
        if pending:
            query = pending.get('action', {}).get('args', {}).get('text')
            if query:
                from pipeline_v2.retrieval.runtime import render_query
                blocked.append({'query_sha256': sha256(query.encode()).hexdigest(),
                                'rendered_input_sha256': sha256(render_query(query, full['profile']).encode()).hexdigest(),
                                'reason': 'parent_active_or_unknown_embedding; no resend'})
    manifest = {'version': VERSION, 'origin_root': str(root), 'files': files,
                'total_bytes': sum(v['bytes'] for v in files.values()), 'file_count': len(files),
                'code': {p: v['sha256'] for p, v in files.items() if p.startswith('pipeline_v2/')
                         and p.endswith('.py') and '/reviews/' not in p and '/artifacts/' not in p},
                'retrieval': {'collection': full['collection'], 'points': full['passages'],
                              'embedding_fingerprint': full['embedding_fingerprint'],
                              'full_run': 'pipeline_v2/artifacts/m3_full_train_20261108_v1',
                              'expected_snapshot': spec['expected_snapshot']},
                'recorded_run': 'cache/gw3', 'parent_spec': parent_spec,
                'blocked_queries': blocked, 'campaign': campaign, 'remaining_budgets': remaining_budgets,
                'provider_execution_authorized': False, 'old_unknowns_retained': True,
                'labels_included': False, 'archive': 'bundle.tar'}
    output.mkdir(parents=True)
    write_once(output/'manifest.json', manifest)
    if pack:
        with tarfile.open(output/'bundle.tar', 'w') as archive:
            for number, (relative, expected) in enumerate(files.items(), 1):
                path = contained(root, relative)
                if path.stat().st_size != expected['bytes'] or digest(path) != expected['sha256']:
                    raise ValueError('Source changed while packing: '+relative)
                info = archive.gettarinfo(str(path), arcname=relative)
                if not info.isfile():
                    raise ValueError('Only regular bundle files may be archived')
                with path.open('rb') as stream:
                    archive.addfile(info, stream)
                if number % 2000 == 0 or number == len(files):
                    print(json.dumps({'phase': 'bundle_packing', 'files_done': number,
                                      'files_total': len(files), 'elapsed_seconds': perf_counter()-started}),
                          file=sys.stderr, flush=True)
    return {'status': 'packed' if pack else 'planned', 'manifest': str(output/'manifest.json'),
            'files': len(files), 'bytes': manifest['total_bytes'], 'provider_calls': 0}


def _code_or_config(relative):
    return (controller_tokenizer_asset(relative) or relative.startswith('pipeline_v2/configs/') or
            relative.startswith('pipeline_v2/') and relative.endswith('.py')
            and not {'tests', 'reviews', 'artifacts', '__pycache__'} & set(PurePosixPath(relative).parts))


def prepare_update(root, base_manifest_path, output, *, expected_base_sha256=None):
    """Pack only updated code/config over a read-only previously packed base.

    Unchanged data hashes are inherited, NOT freshly verified. Cloud extraction
    verifies every inherited file before any runtime or provider stage may run.
    """
    root, base_manifest_path, output = map(lambda p: Path(p).resolve(),
                                         (root, base_manifest_path, output))
    if output.exists():
        raise ValueError('Bundle update requires a fresh output directory')
    original_manifest = base_manifest_path.read_bytes()
    base_sha = sha256(original_manifest).hexdigest()
    if expected_base_sha256 is not None and base_sha != expected_base_sha256:
        raise ValueError('Base manifest does not match the explicit expected hash')
    base = json.loads(original_manifest)
    if (base.get('version') != VERSION or base.get('layer') is not None
            or base.get('archive') != 'bundle.tar' or base.get('provider_execution_authorized') is not False
            or base.get('labels_included') is not False):
        raise ValueError('An unlayered, inference-free execution base is required')
    archive = base_manifest_path.parent/'bundle.tar'
    if not archive.is_file() or archive.is_symlink():
        raise ValueError('Packed base archive is missing or is a symlink')
    archive_stat = archive.stat()
    paths = set(selected_files(root))
    old_paths = set(base['files'])
    compatibility_paths=old_paths-paths
    paths.update(compatibility_paths)
    added = paths-old_paths
    if any(not overlay_source_allowed(name, configuration=True) for name in added):
        raise ValueError('Only new production Python modules may be added by a layered update')
    files, changed = {}, []
    for name in sorted(paths):
        safe_relative(name)
        path = contained(root, name)
        if name in compatibility_paths:
            files[name]=deepcopy(base['files'][name])
            continue
        before = path.stat()
        if _code_or_config(name):
            value = {'sha256': digest(path), 'bytes': before.st_size}
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError('Code/config changed during layered inventory: '+name)
            if value != base['files'].get(name):
                if name.startswith('pipeline_v2/configs/') and not runtime_profile_file(name):
                    raise ValueError('Layered runtime fix cannot change pinned configuration: '+name)
                changed.append(name)
            files[name] = value
        else:
            expected = base['files'][name]
            if before.st_size != expected['bytes']:
                raise ValueError('Base data size changed; explicit full bundle review required: '+name)
            files[name] = deepcopy(expected)
    if not changed:
        raise ValueError('No code/config changes to pack')
    manifest = deepcopy(base)
    manifest.update(files=files, file_count=len(files), total_bytes=sum(v['bytes'] for v in files.values()),
                    code={name: value['sha256'] for name, value in files.items()
                          if name.startswith('pipeline_v2/') and name.endswith('.py')
                          and '/reviews/' not in name and '/artifacts/' not in name})
    manifest['layer'] = {'version': ('cm4-modal-config-overlay-v2' if any(runtime_profile_file(n) or controller_tokenizer_asset(n) for n in changed) else 'cm4-modal-code-overlay-v1'), 'base_manifest': 'base-manifest.json',
                         'base_manifest_sha256': base_sha, 'overlay_archive': 'overlay.tar',
                         'overlay_files': changed,
                         'historical_compatibility_files': sorted(compatibility_paths),
                         'data_verification': 'Inherited base hashes; size-only local checks; full cloud verification required'}
    margin = 64*1024**2
    parent = output.parent
    while not parent.exists():
        parent = parent.parent
    if shutil.disk_usage(parent).free < sum(files[p]['bytes']+2048 for p in changed)+margin:
        raise ValueError('Insufficient space for small overlay plus 64 MiB margin')
    output.mkdir(parents=True)
    # Exact historical bytes, not a reserialization or reseal of the old manifest.
    with (output/'base-manifest.json').open('xb') as stream:
        stream.write(original_manifest)
    with tarfile.open(output/'overlay.tar', 'w') as overlay:
        for name in changed:
            path = contained(root, name)
            raw = path.read_bytes()
            if len(raw) != files[name]['bytes'] or sha256(raw).hexdigest() != files[name]['sha256']:
                raise ValueError('Code/config changed while packing overlay: '+name)
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(raw), 0o644
            from io import BytesIO
            overlay.addfile(info, BytesIO(raw))
    manifest['layer']['overlay_sha256'] = digest(output/'overlay.tar')
    manifest['layer']['overlay_bytes'] = (output/'overlay.tar').stat().st_size
    manifest['layer']['base_archive_bytes'] = archive_stat.st_size
    write_once(output/'manifest.json', manifest)
    write_once(output/'archive-source.json', {
        'version': 'cm4-modal-readonly-base-archive-v1', 'path': str(archive),
        'bytes': archive_stat.st_size, 'mtime_ns': archive_stat.st_mtime_ns,
        'base_manifest_sha256': base_sha, 'copy_created': False,
        'archive_content_hash': None,
        'integrity': 'Each extracted file is verified against the immutable base manifest on cloud'})
    final_archive_stat = archive.stat()
    if (base_manifest_path.read_bytes() != original_manifest
            or (final_archive_stat.st_size, final_archive_stat.st_mtime_ns)
            != (archive_stat.st_size, archive_stat.st_mtime_ns)):
        raise ValueError('Base changed during update preparation')
    return {'status': 'layered_packed', 'manifest': str(output/'manifest.json'),
            'base_manifest_sha256': base_sha, 'changed_files': changed,
            'overlay_bytes': (output/'overlay.tar').stat().st_size,
            'reused_archive_bytes': archive_stat.st_size, 'files': len(files),
            'provider_calls': 0, 'base_archive_copied': False}


def archive_source(bundle):
    """Resolve a local upload source without copying the multi-GB archive."""
    bundle = Path(bundle).resolve()
    manifest = read_json(bundle/'manifest.json')
    if not manifest.get('layer'):
        path = bundle/'bundle.tar'
        if not path.is_file() or path.is_symlink():
            raise ValueError('Packed bundle archive is missing')
        return path
    layer = manifest['layer']
    if digest(bundle/'base-manifest.json') != layer['base_manifest_sha256']:
        raise ValueError('Layer base manifest hash differs')
    if digest(bundle/'overlay.tar') != layer['overlay_sha256']:
        raise ValueError('Layer overlay hash differs')
    source = read_json(bundle/'archive-source.json')
    path = Path(source['path'])
    if (not path.is_absolute() or not path.is_file() or path.is_symlink()
            or path.stat().st_size != source['bytes'] or path.stat().st_mtime_ns != source['mtime_ns']
            or source['base_manifest_sha256'] != layer['base_manifest_sha256']
            or digest(path.parent/'manifest.json') != layer['base_manifest_sha256']):
        raise ValueError('Read-only base archive source changed')
    return path


def verify_bundle(root, manifest_path):
    manifest = read_json(manifest_path)
    if manifest.get('version') != VERSION or not isinstance(manifest.get('files'), dict):
        raise ValueError('Unsupported bundle manifest')
    if manifest.get('provider_execution_authorized') is not False or manifest.get('labels_included') is not False:
        raise ValueError('Execution bundle must be inference-free and label-free')
    total = 0
    for relative, expected in manifest['files'].items():
        path = contained(root, relative)
        if not path.is_file() or path.stat().st_size != expected['bytes'] or digest(path) != expected['sha256']:
            raise ValueError('Bundle file changed: '+relative)
        total += expected['bytes']
    if total != manifest['total_bytes'] or len(manifest['files']) != manifest['file_count']:
        raise ValueError('Bundle size inventory differs')
    changed_assets={n for n in manifest.get('layer',{}).get('overlay_files',[])if controller_tokenizer_asset(n)}
    if changed_assets:
        declared=configured_tokenizer_assets(root,manifest['files'])
        if not changed_assets<=declared.keys():raise ValueError('Overlay tokenizer asset is not declared by a model profile')
    return {'status': 'PASS_BUNDLE_HASHES', 'files': manifest['file_count'], 'bytes': total,
            'manifest_sha256': digest(manifest_path), 'provider_calls': 0}


def extract_bundle(archive_path, destination, manifest_path):
    manifest = read_json(manifest_path)
    if manifest.get('version') != VERSION:
        raise ValueError('Unsupported bundle manifest')
    if manifest.get('layer'):
        return _extract_layered(archive_path, destination, manifest_path, manifest)
    destination = Path(destination).resolve()
    if destination.exists():
        raise ValueError('Extraction requires a fresh destination')
    destination.mkdir(parents=True)
    seen = set()
    with tarfile.open(archive_path, 'r:') as archive:
        for member in archive:
            safe_relative(member.name)
            if (not member.isfile() or member.name in seen or member.name not in manifest['files']
                    or member.size != manifest['files'][member.name]['bytes']):
                raise ValueError('Unexpected/non-regular/duplicate archive member')
            target = contained(destination, member.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            stream = archive.extractfile(member)
            with target.open('xb') as output:
                remaining = member.size
                while remaining:
                    chunk = stream.read(min(CHUNK, remaining))
                    if not chunk:
                        raise ValueError('Truncated bundle member')
                    output.write(chunk)
                    remaining -= len(chunk)
            seen.add(member.name)
    if seen != set(manifest['files']):
        raise ValueError('Archive missing manifest files')
    verify_bundle(destination, manifest_path)
    return destination


def _extract_layered(archive_path, destination, manifest_path, manifest):
    """Verify the complete historical base, apply only declared code, verify again."""
    layer = manifest['layer']
    if (layer.get('version') not in ('cm4-modal-code-overlay-v1','cm4-modal-config-overlay-v2')
            or layer.get('base_manifest') != 'base-manifest.json'
            or layer.get('overlay_archive') != 'overlay.tar'):
        raise ValueError('Unsupported layered bundle layout')
    if (any(not isinstance(layer.get(key), str) or re.fullmatch('[0-9a-f]{64}', layer[key]) is None
            for key in ('base_manifest_sha256', 'overlay_sha256'))
            or any(type(layer.get(key)) is not int or layer[key] < 0
                   for key in ('base_archive_bytes', 'overlay_bytes'))):
        raise ValueError('Invalid layered archive hash/size descriptors')
    directory = Path(manifest_path).resolve().parent
    base_path, overlay_path = directory/'base-manifest.json', directory/'overlay.tar'
    if (base_path.is_symlink() or overlay_path.is_symlink()
            or digest(base_path) != layer['base_manifest_sha256']
            or digest(overlay_path) != layer['overlay_sha256']
            or overlay_path.stat().st_size != layer['overlay_bytes']
            or Path(archive_path).stat().st_size != layer['base_archive_bytes']):
        raise ValueError('Layered archive or base manifest changed')
    base = read_json(base_path)
    if base.get('layer') or base.get('version') != VERSION:
        raise ValueError('Layered base must be an original unlayered bundle')
    base_files, final_files = base['files'], manifest['files']
    expected_code = {name: value['sha256'] for name, value in final_files.items()
                     if name.startswith('pipeline_v2/') and name.endswith('.py')
                     and '/reviews/' not in name and '/artifacts/' not in name}
    if manifest.get('code') != expected_code:
        raise ValueError('Layered code binding does not cover the exact final Python inventory')
    changed = layer['overlay_files']
    if not isinstance(changed, list) or not changed or len(changed) != len(set(changed)):
        raise ValueError('Overlay file list must be nonempty and unique')
    if set(base_files)-set(final_files):
        raise ValueError('Overlay cannot remove inherited files')
    actual_changes = {name for name, expected in final_files.items() if base_files.get(name) != expected}
    if actual_changes != set(changed):
        raise ValueError('Overlay declarations do not cover exactly the changed files')
    for name in changed:
        safe_relative(name)
        if not overlay_source_allowed(name, configuration=layer['version']=='cm4-modal-config-overlay-v2'):
            raise ValueError('Overlay source is outside its versioned allowlist')
    # Preserve all semantic data/model/campaign/unknown metadata verbatim.
    ignored = {'files', 'file_count', 'total_bytes', 'code', 'layer'}
    if {k:v for k,v in base.items() if k not in ignored} != {k:v for k,v in manifest.items() if k not in ignored}:
        raise ValueError('Overlay modified inherited runtime or campaign metadata')
    destination = extract_bundle(archive_path, destination, base_path)
    seen = set()
    with tarfile.open(overlay_path, 'r:') as archive:
        for member in archive:
            safe_relative(member.name)
            expected = final_files.get(member.name)
            if (not member.isfile() or member.name in seen or member.name not in actual_changes
                    or member.size != expected['bytes']):
                raise ValueError('Unexpected, duplicate or non-regular overlay member')
            target = contained(destination, member.name)
            target.parent.mkdir(parents=True, exist_ok=True)
            staged = target.with_name(target.name+'.cm4-overlay-staged')
            if staged.exists() or staged.is_symlink():
                raise ValueError('Overlay staging path already exists')
            checksum, remaining = sha256(), member.size
            with archive.extractfile(member) as source, staged.open('xb') as output:
                while remaining:
                    chunk = source.read(min(CHUNK, remaining))
                    if not chunk:
                        raise ValueError('Truncated overlay member')
                    output.write(chunk)
                    checksum.update(chunk)
                    remaining -= len(chunk)
            if checksum.hexdigest() != expected['sha256']:
                raise ValueError('Overlay member content hash differs')
            os.replace(staged, target)
            seen.add(member.name)
    if seen != actual_changes:
        raise ValueError('Overlay is missing declared changed files')
    verify_bundle(destination, manifest_path)
    return destination


def project_origin_path(value, manifest, root):
    """Project one declared old absolute file path, never replace JSON text globally."""
    if not isinstance(value, str):
        raise ValueError('Origin path must be a string')
    old = PureWindowsPath(manifest['origin_root'])
    candidate = PureWindowsPath(value)
    try:
        relative = candidate.relative_to(old).as_posix()
    except ValueError:
        # POSIX-origin bundles are also allowed for repeatability tests.
        relative = PurePosixPath(value).relative_to(PurePosixPath(manifest['origin_root'])).as_posix()
    if relative not in manifest['files']:
        raise ValueError('Projected origin path is not in the sealed inventory')
    return contained(root, relative)
