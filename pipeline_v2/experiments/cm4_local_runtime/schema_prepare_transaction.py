"""Journaled standalone preparation for the reviewed schema continuation.

The adapter runs in one offline process. The transaction lock serializes this
entry point, and the original prepare function retains its source/target locks.
Every intended sealed value is committed before its files are published.
"""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4
from datetime import datetime, timezone

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from . import runner, schema_recovery, train_run, windows_io


VERSION = 'cm4-schema-prepare-transaction-v1'


class PreparationJournal:
    def __init__(self, directory, source, target, descriptor, *, allowed_copy_roots=()):
        self.directory = Path(directory)
        self.source, self.target = Path(source).resolve(), Path(target).resolve()
        self.copy_roots = tuple(sorted({self.source, *(Path(path).resolve() for path in allowed_copy_roots)}, key=str))
        self.db = sqlite3.connect(self.directory / 'intents.sqlite3')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute('CREATE TABLE IF NOT EXISTS identity(value TEXT NOT NULL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS writes(path TEXT PRIMARY KEY, kind TEXT, raw BLOB)')
        self.db.execute('CREATE TABLE IF NOT EXISTS copies(path TEXT PRIMARY KEY, source TEXT, size INTEGER, digest TEXT)')
        identity_value = {'version': VERSION, 'source': str(self.source),
                          'target': str(self.target), 'proof': fingerprint(descriptor)}
        if allowed_copy_roots:
            identity_value['copy_roots'] = [str(path) for path in self.copy_roots]
        identity = json.dumps(identity_value, sort_keys=True)
        prior = self.db.execute('SELECT value FROM identity').fetchall()
        if prior and prior != [(identity,)]:
            self.db.close()
            raise ValueError('Preparation transaction source proof or target changed')
        with self.db:
            if not prior:
                self.db.execute('INSERT INTO identity VALUES (?)', (identity,))
        # Progress is advisory metadata. Read only the small locator table;
        # never touch the potentially large legacy writes.raw BLOB column.
        self.copy_count, self.copy_bytes = self.db.execute('SELECT COUNT(*),COALESCE(SUM(size),0) FROM copies').fetchone()
        self.progress_value = {'phase': 'preparing', 'copy_files': self.copy_count, 'copy_bytes': self.copy_bytes}
        self.progress()

    def close(self):
        self.db.close()

    def progress(self, **fields):
        self.progress_value.update(fields, updated_at_utc=datetime.now(timezone.utc).isoformat())
        temporary = self.directory / 'progress.json.tmp'
        temporary.write_bytes(json.dumps(self.progress_value, ensure_ascii=False).encode('utf-8'))
        os.replace(temporary, self.directory / 'progress.json')

    def copy_from(self, path, source, digest):
        """Record a verified source locator, without duplicating its payload."""
        path, source = self._path(path), Path(source).resolve()
        if not any(source.is_relative_to(root) for root in self.copy_roots) or source.is_symlink():
            raise ValueError('Copy source escaped its immutable source run')
        size = source.stat().st_size
        intent = (str(source), size, digest)
        previous = self.db.execute('SELECT source,size,digest FROM copies WHERE path=?', (str(path),)).fetchone()
        if previous is not None and previous != intent:
            raise ValueError('Copy locator changed ' + str(path))
        if previous is None:
            with self.db:
                self.db.execute('INSERT INTO copies VALUES (?,?,?,?)', (str(path), *intent))
        raw = source.read_bytes()
        if len(raw) != size or sha256(raw).hexdigest() != digest:
            raise ValueError('Copy source differs from its recorded digest ' + str(source))
        if path.exists() and path.name in ('checkpoints.jsonl', 'trace.jsonl'):
            with path.open('rb') as stream:
                if stream.read(len(raw)) == raw:
                    return
        self._publish(path, raw)
        if previous is None:
            self.copy_count += 1
            self.copy_bytes += size
        self.progress(phase='copying', copy_files=self.copy_count, copy_bytes=self.copy_bytes,
                      current_artifact=str(path), source_artifact=str(source))

    def _path(self, path):
        path = Path(path).resolve()
        if not (path.is_relative_to(self.target) or path == self.source / schema_recovery.FENCE):
            raise ValueError('Preparation write escaped its reviewed target')
        return path

    def remember(self, path, raw, kind):
        path = self._path(path)
        prior = self.db.execute('SELECT kind,raw FROM writes WHERE path=?', (str(path),)).fetchone()
        if prior and prior != (kind, raw):
            if prior == ('sealed', raw) and kind == 'copy':
                return path
            if prior == ('copy', raw) and kind == 'sealed':
                with self.db:
                    self.db.execute('UPDATE writes SET kind=? WHERE path=?', (kind, str(path)))
            else:
                raise ValueError('Preparation intent changed ' + str(path))
        if not prior:
            with self.db:
                self.db.execute('INSERT INTO writes VALUES (?,?,?)', (str(path), kind, raw))
        return path

    def _publish(self, path, raw):
        if path.exists():
            actual = path.read_bytes()
            if actual == raw:
                return
            if not raw.startswith(actual):
                raise ValueError('Existing preparation bytes conflict with recorded intent ' + str(path))
            evidence = self.directory / 'interrupted' / sha256(str(path).encode()).hexdigest()
            evidence.mkdir(parents=True, exist_ok=True)
            preserved = evidence / sha256(actual).hexdigest()
            if preserved.exists() and preserved.read_bytes() != actual:
                raise ValueError('Interrupted evidence conflicts with its content hash')
            if not preserved.exists():
                staged_evidence = preserved.with_suffix('.staged')
                with staged_evidence.open('wb') as stream:
                    stream.write(actual)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(staged_evidence, preserved)
        path.parent.mkdir(parents=True, exist_ok=True)
        staged = path.with_name(path.name + '.prepare-staged')
        with staged.open('wb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(staged, path)

    def _sealed(self, path, raw):
        seal = path.with_name(path.name + '.sha256')
        expected = sha256(raw).hexdigest().encode('ascii')
        if path.exists() and seal.exists():
            actual = path.read_bytes()
            actual_seal = seal.read_bytes()
            if actual_seal == sha256(actual).hexdigest().encode('ascii'):
                if actual == raw:
                    return
                raise ValueError('Existing sealed preparation artifact differs ' + str(path))
        if seal.exists() and not expected.startswith(seal.read_bytes()):
            raise ValueError('Existing preparation seal differs from recorded intent ' + str(path))
        self._publish(path, raw)
        self._publish(seal, expected)

    def write(self, path, value):
        path = self._path(path)
        raw = storage.encode(value)
        if not self.db.execute('SELECT 1 FROM writes WHERE path=?', (str(path),)).fetchone():
            if path.exists() or path.with_name(path.name + '.sha256').exists():
                if storage.read(path) != value:
                    raise ValueError('Existing artifact differs from preparation intent ' + str(path))
                return
        self.remember(path, raw, 'sealed')
        self._sealed(path, raw)

    def recover(self):
        for name, kind, raw in self.db.execute('SELECT path,kind,raw FROM writes ORDER BY rowid').fetchall():
            path = self._path(name)
            if kind == 'sealed':
                self._sealed(path, raw)
            elif path.exists():
                self._publish(path, raw)
        for name, source, size, digest in self.db.execute('SELECT path,source,size,digest FROM copies ORDER BY rowid').fetchall():
            if Path(source).stat().st_size != size:
                raise ValueError('Copy source size changed ' + source)
            self.copy_from(name, source, digest)


@contextmanager
def journaled_writes(journal):
    original = storage.write
    storage.write = journal.write
    try:
        yield
    finally:
        storage.write = original


def prepare(root, parent_run, name):
    root = Path(root).resolve()
    source, target = train_run.run_path(root, parent_run), train_run.run_path(root, name)
    if source == target:
        raise ValueError('Recovery requires a new named run')
    transaction = root / 'cache/cm4-prepare-transactions' / target.name
    with runner.writer_lock(transaction), windows_io.extended_path_io():
        with runner.writer_lock(source), runner.writer_lock(source / schema_recovery.FIRST_CASE):
            fence = source / schema_recovery.FENCE
            torn_fence = False
            if fence.exists() or fence.with_name(fence.name + '.sha256').exists():
                try:
                    saved_fence = storage.read(fence)
                except (OSError, ValueError, HarnessError):
                    torn_fence = True
                else:
                    if saved_fence['target_directory'] != str(target):
                        raise ValueError('Source already belongs to another continuation')
            _, source_events, proof = schema_recovery.inspect_source(root, source)
            descriptor = {'version': schema_recovery.VERSION, 'target_directory': str(target), **proof}
            journal = PreparationJournal(transaction, source, target, descriptor)
            try:
                if torn_fence:
                    intent = journal.db.execute(
                        'SELECT raw FROM writes WHERE path=? AND kind=?',
                        (str(fence), 'sealed')).fetchone()
                    if not intent:
                        raise ValueError('Torn source fence has no recorded preparation intent')
                    journal._sealed(fence, intent[0])
                if target.exists():
                    with runner.writer_lock(target):
                        run_path = target / 'RUN.json'
                        run_intent = journal.db.execute(
                            'SELECT raw FROM writes WHERE path=? AND kind=?',
                            (str(run_path), 'sealed')).fetchone()
                        if run_intent:
                            journal._sealed(run_path, run_intent[0])
                        if run_path.exists():
                            saved = train_run.read_run(target, validate_plans=False)
                            if saved.get('schema_recovery') != descriptor:
                                raise ValueError('Existing target has a different recovery proof')
                            events = schema_recovery._events(target / schema_recovery.FIRST_CASE)
                            if (len(events) > schema_recovery.incident(descriptor)['event_count']
                                    or events[1:] != source_events[1:len(events)]):
                                raise ValueError('Prepared target has new or conflicting native effects')
                        elif any(path.name != 'local-writer.sqlite3' for path in target.iterdir()):
                            raise ValueError('Unjournaled preparation target has unknown artifacts')
                    if not run_path.exists():
                        # Preserve the abandoned empty directory after releasing
                        # its lock. The original creator needs an absent path.
                        empty = transaction / ('empty-target-' + uuid4().hex)
                        target.rename(empty)
                # Seed copy intents before the original prepare can open a copy.
                for relative, expected in descriptor['copied_files'].items():
                    original = source / schema_recovery.FIRST_CASE / relative
                    raw = original.read_bytes()
                    if sha256(raw).hexdigest() != expected:
                        raise ValueError('Copy source differs from reviewed proof ' + relative)
                    journal.remember(target / schema_recovery.FIRST_CASE / relative, raw, 'copy')
                # Lock existing target during replay. Avoid creating an empty
                # target before create_run performs its identity checks.
                if target.exists():
                    with runner.writer_lock(target):
                        journal.recover()
                else:
                    journal.recover()
            except BaseException:
                journal.close()
                raise
        try:
            with journaled_writes(journal):
                return schema_recovery.prepare(root, parent_run, name)
        finally:
            journal.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--source-run', required=True)
    parser.add_argument('--name', required=True)
    args = parser.parse_args(argv)
    print(json.dumps(prepare(args.root, args.source_run, args.name), ensure_ascii=False))


if __name__ == '__main__':
    main()
