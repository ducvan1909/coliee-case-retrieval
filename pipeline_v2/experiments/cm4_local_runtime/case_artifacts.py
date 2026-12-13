"""Read-only resolution of sealed terminal query case artifacts.

References name physical owners below the managed runs directory. They never
act as filesystem links or as destinations for status, pause, cache or ledger
writes. Mutable query cases retain ordinary child-local paths.
"""
from dataclasses import dataclass
import os
from pathlib import Path

from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from .windows_io import to_extended_path

REFERENCE_VERSION = 'cm4-terminal-case-reference-v1'
REQUIRED_FILES = {'PLAN.json', 'PLAN.json.sha256', 'RESULT.json', 'RESULT.json.sha256',
                  'work/native/session/events.sqlite3'}


def _leaf(path):
    return Path(to_extended_path(path))


def _tree_root(path):
    # scandir receives descendants of this root. Prefix even a short root so
    # enumeration does not silently omit directories crossing MAX_PATH later.
    raw = str(Path(path).resolve())
    if os.name == 'nt' and not raw.startswith('\\\\?\\'):
        raw = '\\\\?\\UNC\\' + raw[2:] if raw.startswith('\\\\') else '\\\\?\\' + raw
    return Path(raw)


def contained(directory, relative):
    """Resolve a canonical relative path without symlinks or junctions."""
    directory, relative = Path(directory).resolve(), Path(relative)
    if (relative.is_absolute() or relative.drive or not relative.parts
            or any(part in ('.', '..') for part in relative.parts)):
        raise ValueError('Artifact locator must be a managed relative path')
    path = directory
    for part in relative.parts:
        path = path / part
        leaf = _leaf(path)
        if leaf.is_symlink() or (hasattr(leaf, 'is_junction') and leaf.is_junction()):
            raise ValueError('Artifact locator cannot traverse a filesystem link: ' + str(path))
    result = path.resolve()
    if not result.is_relative_to(directory):
        raise ValueError('Artifact locator escaped its managed directory')
    return result


def _valid_digest(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def _check_record(name, record):
    # Every referenced file is immutable. Writer files and SQLite sidecars are
    # excluded when sealing and are never legal reference payloads.
    if (not isinstance(record, dict) or set(record) != {'sha256', 'bytes'}
            or not _valid_digest(record['sha256']) or type(record['bytes']) is not int or record['bytes'] < 0
            or Path(name).name in ('writer.sqlite3', 'local-writer.sqlite3')
            or any(Path(name).name.startswith(base + '-') for base in ('writer.sqlite3', 'local-writer.sqlite3', 'events.sqlite3'))):
        raise ValueError('Invalid terminal artifact inventory record: ' + name)


def validate_terminal_state(row, result, state):
    """Require one terminal outcome and usage in the result and native ledger."""
    from .campaign import summarize_case
    saved = summarize_case(row, result)
    native = summarize_case(row, {'state': {'final': state.final}}) if state.final is not None else {'status': 'INCOMPLETE'}
    if (saved['status'] not in ('COMPLETE', 'ACCEPTED_PARTIAL') or native['status'] != saved['status']
            or native.get('accepted_outcome') != saved.get('accepted_outcome')
            or state.in_flight or state.pending_action or state.active_action
            or state.usage() != result.get('state', {}).get('usage')):
        raise ValueError('Terminal native outcome or usage differs from the saved result: ' + row['query_id'])
    recorded_final = result['state'].get('final') or result['state']
    if any(key not in recorded_final or recorded_final[key] != value for key, value in state.final.items()):
        raise ValueError('Terminal result differs from the native final state: ' + row['query_id'])
    return saved


@dataclass(frozen=True)
class ResolvedCase:
    directory: Path
    row: dict
    reference: dict | None = None

    def path(self, relative, *, required=True, verify=True):
        name = Path(relative).as_posix()
        path = contained(self.directory, relative)
        leaf = _leaf(path)
        if self.reference is not None:
            record = self.reference['files'].get(name)
            if record is None:
                raise ValueError('Referenced terminal file is not in its sealed inventory: ' + name)
            _check_record(name, record)
            if (not leaf.is_file() or leaf.stat().st_size != record['bytes']
                    or (verify and storage.digest(leaf) != record['sha256'])):
                raise ValueError('Referenced terminal artifact is missing or differs: ' + str(path))
        elif required and not leaf.is_file():
            raise FileNotFoundError(path)
        return path

    def read_bytes(self, relative):
        return _leaf(self.path(relative)).read_bytes()

    def read_json(self, relative):
        return storage.read(_leaf(self.path(relative)))

    def validate(self, *, verifier=None):
        if self.reference is None:
            return self
        for name in self.reference['files']:
            path = self.path(name, verify=verifier is None)
            if verifier is not None:
                verifier(path, self.reference['files'][name]['sha256'])
        _settled_sqlite(self.directory)
        plan = self.read_json('PLAN.json')
        result = self.read_json('RESULT.json')
        if plan.get('query_id') != self.row['query_id'] or plan.get('source_sha256') != self.row['source_sha256']:
            raise ValueError('Referenced terminal plan belongs to a different query case source')
        recorded = result.get('state', {}).get('config', {}).get('cm23', {}).get('run_binding', {}).get('local_plan')
        if recorded != plan:
            raise ValueError('Referenced terminal result differs from its original query case plan')
        native = Ledger(self.directory / 'work/native/session').read()
        if (not native or native[0].get('kind') != 'run_created'
                or any(event.get('seq') != index for index, event in enumerate(native, 1))
                or sum(event.get('kind') == 'run_created' for event in native) != 1
                or native[0]['config']['cm23']['run_binding']['local_plan'] != plan):
            raise ValueError('Referenced terminal ledger differs from its plan or event sequence')
        identity = native[0]['config'].get('identity', {})
        if identity.get('query_id') != self.row['query_id'] or identity.get('query_source_hash') != self.row['source_sha256']:
            raise ValueError('Referenced terminal ledger belongs to a different query case source')
        state = RunState(native)
        validate_terminal_state(self.row, result, state)
        return self


def _settled_sqlite(directory):
    for suffix in ('-wal', '-journal'):
        path = directory / ('work/native/session/events.sqlite3' + suffix)
        if path.exists() and path.stat().st_size:
            raise ValueError('Referenced terminal ledger has a nonempty SQLite sidecar: ' + str(path))


def resolve_case(directory, row, manifest=None, *, validate=False):
    directory = Path(directory).resolve()
    if manifest is None:
        path = directory / 'RUN.json'
        manifest = storage.read(path) if path.is_file() else {}
    references = (manifest.get('migration') or {}).get('completed_references', {})
    reference = references.get(row['run_relative'])
    if reference is None:
        return ResolvedCase(contained(directory, row['run_relative']), row)
    if row['run_relative'] not in manifest['migration']['completed_plans']:
        raise ValueError('Artifact references may only name completed query cases')
    if (reference.get('version') != REFERENCE_VERSION
            or not _valid_digest(reference.get('source_run_sha256'))
            or not isinstance(reference.get('files'), dict) or not REQUIRED_FILES <= set(reference['files'])):
        raise ValueError('Invalid terminal query case artifact reference')
    # No child-local path is a fallback for a missing reference. A directory of
    # copied artifacts would hide ownership mistakes, so reject it explicitly.
    local = contained(directory, row['run_relative'])
    if local.exists() and any(local.iterdir()):
        raise ValueError('Referenced query case has unexpected child-local artifacts: ' + str(local))
    root = Path(manifest['root']).resolve()
    source_relative = Path(reference['source_run'])
    if len(source_relative.parts) != 3 or source_relative.parts[:2] != ('cache', 'cm4-runs'):
        raise ValueError('Terminal reference owner must be a managed named run')
    owner = contained(root, source_relative)
    from .train_run import read_run, run_path
    if run_path(root, owner) != owner or owner == directory:
        raise ValueError('Terminal reference owner is invalid or cyclic')
    if storage.digest(owner / 'RUN.json') != reference['source_run_sha256']:
        raise ValueError('Referenced owner run manifest differs')
    original = read_run(owner, validate_plans=False)
    if original.get('root') != str(root):
        raise ValueError('Referenced owner run belongs to a different managed root')
    owner_row = next((value for value in original['cases'] if value['run_relative'] == reference['case_relative']), None)
    if (owner_row is None or owner_row['query_id'] != row['query_id']
            or owner_row['source_sha256'] != row['source_sha256'] or owner_row['bytes'] != row['bytes']):
        raise ValueError('Referenced query case identity differs from its physical owner')
    if reference['case_relative'] in (original.get('migration') or {}).get('completed_references', {}):
        raise ValueError('Terminal artifact references must be flattened to a physical owner')
    physical = contained(owner, reference['case_relative'])
    if not physical.is_dir():
        raise ValueError('Referenced terminal query case directory is missing: ' + str(physical))
    _settled_sqlite(physical)
    for name, record in reference['files'].items():
        contained(physical, name)
        _check_record(name, record)
    resolved = ResolvedCase(physical, row, reference)
    return resolved.validate() if validate else resolved


def make_reference(root, source_directory, row, manifest=None):
    """Pin an already sealed terminal case, flattening previous references."""
    root, source_directory = Path(root).resolve(), Path(source_directory).resolve()
    manifest = manifest or storage.read(source_directory / 'RUN.json')
    resolved = resolve_case(source_directory, row, manifest, validate=True)
    if resolved.reference is not None:
        # A value copy avoids sharing mutable descriptor dictionaries with a
        # later builder. Validation above has checked the physical owner.
        from copy import deepcopy
        return deepcopy(resolved.reference)
    _settled_sqlite(resolved.directory)
    files = {}
    leaf_directory = _tree_root(resolved.directory)
    for path in sorted(leaf_directory.rglob('*')):
        relative = path.relative_to(leaf_directory).as_posix()
        contained(resolved.directory, relative)
        if not path.is_file() or path.name in ('writer.sqlite3', 'local-writer.sqlite3'):
            continue
        if any(path.name.startswith(base + '-') for base in ('writer.sqlite3', 'local-writer.sqlite3', 'events.sqlite3')):
            continue
        files[relative] = {'sha256': storage.digest(path), 'bytes': path.stat().st_size}
    reference = {'version': REFERENCE_VERSION, 'source_run': source_directory.relative_to(root).as_posix(),
                 'source_run_sha256': storage.digest(source_directory / 'RUN.json'),
                 'case_relative': row['run_relative'], 'files': files}
    if not REQUIRED_FILES <= set(files):
        raise ValueError('Terminal query case is missing required sealed artifacts')
    # Validate terminal semantics even for a local, newly referenced owner.
    ResolvedCase(resolved.directory, row, reference).validate()
    return reference


def dependencies(manifest):
    references = (manifest.get('migration') or {}).get('completed_references', {})
    return sorted({reference['source_run'] for reference in references.values()})


def required_runs(directory, manifest=None):
    """All retained ancestors and physical owners, not only reference owners."""
    directory = Path(directory).resolve()
    manifest = manifest or storage.read(directory / 'RUN.json')
    root = Path(manifest['root']).resolve()
    pending, seen, retained = [(directory, manifest)], {directory}, set()
    from .train_run import read_run, run_path
    while pending:
        current, value = pending.pop()
        bindings = []
        history = value.get('migration') or value.get('source_context_recovery') or value.get('schema_recovery')
        if history:
            bindings.append((Path(history['source_directory']), history['source_run_sha256']))
        for reference in (value.get('migration') or {}).get('completed_references', {}).values():
            bindings.append((contained(root, reference['source_run']), reference['source_run_sha256']))
        for owner, expected in bindings:
            owner = run_path(root, owner)
            retained.add(owner.relative_to(root).as_posix())
            if owner in seen:
                continue
            seen.add(owner)
            if storage.digest(owner / 'RUN.json') != expected:
                raise ValueError('Retained lineage run identity differs: ' + str(owner))
            pending.append((owner, read_run(owner, validate_plans=False)))
    return sorted(retained)


def artifact_path(directory, relative, manifest=None, *, verify=True):
    """Map one logical run artifact to its owner; validators may hash it once.

    ``verify=False`` only avoids the duplicate payload hash when an enclosing
    validator compares the returned file with its own pinned inventory. Owner
    identity, path containment, file existence and byte length still apply.
    """
    return RunArtifacts(directory, manifest).path(relative, verify=verify)


class RunArtifacts:
    """One read operation's owner resolution, without caching payload hashes."""
    def __init__(self, directory, manifest=None):
        self.directory = Path(directory).resolve()
        self.manifest = manifest or storage.read(self.directory / 'RUN.json')
        self.resolved = {}

    def case(self, row):
        relative = row['run_relative']
        if relative not in self.resolved:
            self.resolved[relative] = resolve_case(self.directory, row, self.manifest)
        return self.resolved[relative]

    def path(self, relative, *, verify=True):
        parts = Path(relative).parts
        for row in self.manifest['cases']:
            prefix = Path(row['run_relative']).parts
            if len(parts) > len(prefix) and parts[:len(prefix)] == prefix:
                return self.case(row).path(Path(*parts[len(prefix):]), verify=verify)
        return contained(self.directory, relative)
