"""Process-local verification reuse scoped to a real SQLite writer lease.

This module has no global cache. Every session begins with a full validator.
Subsequent layers recheck identity metadata and the immutable ledger prefix;
the current ledger head may grow through ordinary admissions and actions.
"""
from copy import deepcopy
from contextlib import closing
from dataclasses import dataclass, field
import os
from pathlib import Path
import sqlite3
import threading

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from .windows_io import to_extended_path


@dataclass
class WriterLease:
    directory: Path
    connection: sqlite3.Connection
    owner_pid: int = field(default_factory=os.getpid)
    owner_thread: int = field(default_factory=threading.get_ident)
    active: bool = True

    def __post_init__(self):
        self.directory = Path(self.directory).resolve()
        main = next((row[2] for row in self.connection.execute('PRAGMA database_list') if row[1] == 'main'), None)
        if main is None or Path(main).resolve() != self.directory / 'local-writer.sqlite3':
            raise ValueError('Verification lease connection is not the target writer database')

    def assert_active(self):
        if (not self.active or self.owner_pid != os.getpid()
                or self.owner_thread != threading.get_ident()):
            raise ValueError('Verification lease is inactive or belongs to another process/thread')
        try:
            transaction = self.connection.in_transaction
        except sqlite3.Error as exc:
            raise ValueError('Verification writer connection is closed') from exc
        if not transaction:
            raise ValueError('Verification writer lease no longer holds its transaction')

    def release(self):
        self.active = False


def _signature(path):
    path = Path(path)
    stat = Path(to_extended_path(path)).stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_ino


class VerificationSession:
    def __init__(self, root, directory, manifest, lease, validator, *, identity_files=(),
                 require_fence=True):
        if not isinstance(lease, WriterLease):
            raise ValueError('Verification requires a live writer lease')
        self.root, self.directory = Path(root).resolve(), Path(directory).resolve()
        self.manifest = deepcopy(manifest)
        self.manifest_sha256 = fingerprint(manifest)
        self.lease = lease
        self.require_fence = bool(require_fence)
        self.active = True
        self.owner_pid, self.owner_thread = os.getpid(), threading.get_ident()
        descriptor = manifest.get('migration') or {}
        self.active_case = descriptor.get('active_case')
        self.event_count = descriptor.get('event_count', 0)
        self.recovered_event_count = self.event_count + (1 if descriptor.get('response_schema_recovery') else 0)
        if type(self.event_count) is not int or self.event_count < 0:
            raise ValueError('Invalid verification inherited event count')
        allowed = {self.directory}
        if self.active_case:
            allowed.add((self.directory / self.active_case).resolve())
        lease.assert_active()
        if lease.directory not in allowed:
            raise ValueError('Verification writer lease belongs to a different target or query case')
        pinned = {self.directory / 'RUN.json', self.directory / 'RUN.json.sha256'}
        for name in {**manifest.get('source_pins', {}), **manifest.get('input_pins', {})}:
            path = (self.root / name).resolve()
            if not path.is_relative_to(self.root):
                raise ValueError('Verification runtime pin escaped its root')
            pinned.add(path)
        for row in manifest.get('cases', []):
            path = (self.root / 'data/task1_train_files_2026/cases' / row['query_id']).resolve()
            if not path.is_relative_to(self.root):
                raise ValueError('Verification query case source escaped its root')
            pinned.add(path)
        if self.active_case:
            plan_path = self.directory / self.active_case / 'PLAN.json'
            pinned.update({self.directory / 'MIGRATION_IMPORTED.json', self.directory / 'MIGRATION_IMPORTED.json.sha256',
                           plan_path, plan_path.with_name('PLAN.json.sha256')})
        if descriptor.get('source_directory'):
            source_run = Path(descriptor['source_directory']) / 'RUN.json'
            pinned.update({source_run, source_run.with_name('RUN.json.sha256')})
        if require_fence:
            if not descriptor.get('source_directory'):
                raise ValueError('Fenced verification requires an exact source descriptor')
            fence = Path(descriptor['source_directory']) / 'SCHEMA_CONTINUATION_TARGET.json'
            pinned.update({fence, fence.with_name(fence.name + '.sha256'),
                           self.directory / 'MIGRATION_READY.json', self.directory / 'MIGRATION_READY.json.sha256'})
        self.identity_files = tuple(sorted({Path(path).resolve() for path in identity_files} | pinned, key=str))
        before = {path: _signature(path) for path in self.identity_files}
        # This is the only full validator call in this session. The caller
        # supplies the established import validator; no receipt is inferred.
        self.proof = deepcopy(validator())
        if self.proof != descriptor:
            raise ValueError('Full verification returned a different continuation descriptor')
        after = {path: _signature(path) for path in self.identity_files}
        if before != after:
            raise ValueError('Verification identity changed during its full validation')
        self.signatures = after
        self.prefix_sha256 = self._prefix()
        self.case_plan_sha256 = fingerprint(storage.read(self.directory / self.active_case / 'PLAN.json')) if self.active_case else None
        self.guard(root, directory, manifest=manifest, require_fence=require_fence)

    def _prefix(self):
        if not self.active_case:
            return fingerprint([])
        ledger = Ledger(self.directory / self.active_case / 'work/native/session')
        path = ledger.path / 'events.sqlite3'
        if not path.is_file():
            raise ValueError('Verification inherited ledger is missing')
        with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            native = ledger.read_after(0, db=db, through_seq=self.recovered_event_count)
        if len(native) != self.recovered_event_count:
            raise ValueError('Verification inherited ledger prefix is missing')
        return fingerprint(native)

    def guard(self, root, directory, *, manifest=None, case=None, plan=None, require_fence=True):
        if (not self.active or self.owner_pid != os.getpid()
                or self.owner_thread != threading.get_ident()):
            raise ValueError('Verification session is inactive or belongs to another process/thread')
        self.lease.assert_active()
        if Path(root).resolve() != self.root or Path(directory).resolve() != self.directory:
            raise ValueError('Verification session target identity differs')
        if require_fence and not self.require_fence:
            raise ValueError('Rehearsal verification cannot authorize a fenced runtime')
        if case is not None and (not self.active_case or Path(case).resolve() != (self.directory / self.active_case).resolve()):
            raise ValueError('Verification session belongs to a different query case')
        current = storage.read(self.directory / 'RUN.json')
        if fingerprint(current) != self.manifest_sha256 or (manifest is not None and fingerprint(manifest) != self.manifest_sha256):
            raise ValueError('Verification run, proof or pins changed')
        if plan is not None and (plan.get('history_source') != self.proof or fingerprint(plan) != self.case_plan_sha256):
            raise ValueError('Verification query case plan history differs')
        for path, expected in self.signatures.items():
            if _signature(path) != expected:
                raise ValueError('Verification immutable artifact or runtime pin changed: ' + str(path))
        if self._prefix() != self.prefix_sha256:
            raise ValueError('Verification inherited ledger prefix changed')
        if self.active_case:
            imported = storage.read(self.directory / 'MIGRATION_IMPORTED.json')
            if self.proof.get('response_schema_recovery'):
                from .migration import import_marker
                native = Ledger(self.directory / self.active_case / 'work/native/session').read_after(0, through_seq=self.recovered_event_count)
                expected_import = import_marker(self.proof, native)
            else:
                expected_import = {'descriptor_sha256': fingerprint(self.proof), 'prefix_sha256': self.prefix_sha256}
            if imported != expected_import:
                raise ValueError('Verification inherited import marker changed')
        if require_fence:
            fence = storage.read(Path(self.proof['source_directory']) / 'SCHEMA_CONTINUATION_TARGET.json')
            if fence != {'version': self.proof['version'], 'target_directory': str(self.directory),
                         'descriptor_sha256': fingerprint(self.proof)}:
                raise ValueError('Verification source fence changed')
            ready = storage.read(self.directory / 'MIGRATION_READY.json')
            if ready.get('status') != 'PASS_OFFLINE_READY' or ready.get('descriptor_sha256') != fingerprint(self.proof):
                raise ValueError('Verification readiness changed')
            if self.proof.get('response_schema_recovery') and (ready.get('recovered_head_count') != self.recovered_event_count
                    or ready.get('recovered_head_sha256') != self.prefix_sha256
                    or ready.get('source_prefix_count') != self.event_count):
                raise ValueError('Verification readiness recovered head changed')
        return deepcopy(self.proof)

    def close(self):
        self.active = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
