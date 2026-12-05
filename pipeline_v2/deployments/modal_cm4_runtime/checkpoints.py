"""Single-owner, immutable checkpoints; active SQLite databases stay on local disk."""
from hashlib import sha256
from contextlib import closing
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import shutil
import sqlite3
import re
from tempfile import TemporaryDirectory


VERSION = 'cm4-cloud-checkpoint-v1'
LOCK_NAMES = {'worker_lock.sqlite3', 'writer.sqlite3', 'context_writer.sqlite3'}
APPEND_ONLY_TELEMETRY = {'work/native/trace.jsonl', 'work/native.stdout.log', 'work/native.stderr.log'}


def safe_relative(name):
    if not isinstance(name, str):
        raise ValueError('Expected a contained canonical relative path')
    p = PurePosixPath(name)
    if (not name or '\\' in name or ':' in name
            or PureWindowsPath(name).drive or p.is_absolute() or '..' in p.parts
            or p.as_posix() != name or not p.parts):
        raise ValueError('Expected a contained canonical relative path')
    return p


def digest(path):
    value = sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''):
            value.update(block)
    return value.hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()


def _telemetry_prefix(source, target, context):
    """Copy a fixed existing prefix; a heartbeat may append during this copy.

    Only the three explicit telemetry paths use this policy. A shortened,
    replaced or changed existing prefix still fails rather than silently sealing
    mixed bytes. Source evidence and SQLite retain the strict policy below.
    """
    context['phase'] = 'telemetry_prefix_snapshot'
    with source.open('rb') as stream:
        before = os.fstat(stream.fileno())
        remaining = before.st_size
        with target.open('xb') as out:
            while remaining:
                block = stream.read(min(1024**2, remaining))
                if not block:
                    context['code'] = 'telemetry_shortened'
                    raise ValueError('Telemetry shortened during prefix snapshot')
                out.write(block)
                remaining -= len(block)
    after = source.stat()
    if after.st_size < before.st_size or (after.st_dev, after.st_ino) != (before.st_dev, before.st_ino):
        context['code'] = 'telemetry_shortened_or_replaced'
        raise ValueError('Telemetry shortened or replaced during prefix snapshot')
    prefix_hash, remaining = sha256(), before.st_size
    with source.open('rb') as stream:
        while remaining:
            block = stream.read(min(1024**2, remaining))
            if not block:
                context['code'] = 'telemetry_shortened'
                raise ValueError('Telemetry shortened during prefix validation')
            prefix_hash.update(block)
            remaining -= len(block)
    final = source.stat()
    if (final.st_size < before.st_size or (final.st_dev, final.st_ino) != (before.st_dev, before.st_ino)
            or prefix_hash.hexdigest() != digest(target)):
        context['code'] = 'telemetry_prefix_changed'
        raise ValueError('Telemetry existing prefix changed during snapshot')
    return {'mode': 'bounded_prefix', 'source_bytes_at_capture': before.st_size}


class Checkpoints:
    """Caller must own the external lease before constructing or restoring.

    Generation files are complete manifests of content-addressed blobs. There is
    no authoritative LATEST pointer: restoration scans sealed generations, so a
    crash after a successful commit cannot hide an admission behind a stale tip.
    A commit failure propagates to the caller before any provider invocation.
    """
    def __init__(self, destination, roots, commit, binding):
        self.destination = Path(destination)
        if self.destination.is_symlink():
            raise ValueError('Checkpoint destination cannot be a symlink')
        if any(Path(path).is_symlink() for path in roots.values()):
            raise ValueError('Checkpoint roots cannot be symlinks')
        self.roots = {name: Path(path).resolve() for name, path in roots.items()}
        for name in self.roots:
            safe_relative(name)
            if '/' in name:
                raise ValueError('Checkpoint root names must be single components')
        self.commit = commit
        self.binding = binding
        self.destination.mkdir(parents=True, exist_ok=True)

    def _generations(self):
        for path in (self.destination, self.destination/'blobs', self.destination/'generations'):
            if path.is_symlink():
                raise ValueError('Checkpoint directories cannot be symlinks')
        return sorted((self.destination/'generations').glob('*.json'))

    def write(self, reason):
        context = {'phase': 'scan_generations', 'source_relative': None}
        try:
            return self._write(reason, context)
        except BaseException as exc:
            # Preserve the original exception class and traceback. The parent
            # IPC records only these controlled fields, never str(exc)/locals.
            try:
                exc.checkpoint_context = dict(context)
            except BaseException:
                pass
            raise

    def _write(self, reason, context):
        self._generations()
        files = {}
        telemetry = {}
        blobs = self.destination/'blobs'
        context['phase'] = 'prepare_blobs'
        blobs.mkdir(exist_ok=True)
        with TemporaryDirectory(prefix='cm4-checkpoint-') as directory:
            for label, root in self.roots.items():
                context.update(phase='scan_root', source_relative=label)
                if not root.exists():
                    continue
                for source in sorted(root.rglob('*')):
                    context.update(phase='validate_source', source_relative=label+'/'+source.relative_to(root).as_posix())
                    if source.is_symlink():
                        raise ValueError('Symlinks are forbidden in mutable runtime state')
                    if not source.is_file():
                        continue
                    if (source.name in LOCK_NAMES or source.name.endswith(('-wal', '-shm', '-journal'))):
                        continue
                    rel = source.relative_to(root).as_posix()
                    safe_relative(rel)
                    if label+'/'+rel in APPEND_ONLY_TELEMETRY:
                        target = Path(directory)/'telemetry-prefix'
                        if target.exists():
                            target.unlink()
                        telemetry[label+'/'+rel] = _telemetry_prefix(source, target, context)
                        raw_source = target
                    elif source.suffix in ('.sqlite3', '.db'):
                        context['phase'] = 'sqlite_backup'
                        target = Path(directory)/'sqlite-backup'
                        if target.exists():
                            target.unlink()
                        with closing(sqlite3.connect(source.resolve().as_uri()+'?mode=ro', uri=True)) as src:
                            with closing(sqlite3.connect(target)) as dst:
                                src.backup(dst)
                        raw_source = target
                    else:
                        raw_source = source
                    context['phase'] = 'hash_source'
                    before = raw_source.stat()
                    content_hash = digest(raw_source)
                    blob = blobs/content_hash
                    context['phase'] = 'copy_blob'
                    if not blob.exists():
                        shutil.copyfile(raw_source, blob)
                    context['phase'] = 'verify_blob'
                    if digest(blob) != content_hash:
                        context['code'] = 'blob_content_differs'
                        raise ValueError('Checkpoint blob content differs')
                    context['phase'] = 'verify_source_stability'
                    after = raw_source.stat()
                    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                        context['code'] = 'runtime_file_changed'
                        raise ValueError('Runtime changed while checkpointing')
                    files[label+'/'+rel] = {'sha256': content_hash, 'bytes': after.st_size}
            context.update(phase='scan_generations', source_relative=None)
            generations = self._generations()
            ordinal = int(generations[-1].stem)+1 if generations else 1
            value = {'version': VERSION, 'ordinal': ordinal, 'binding': self.binding,
                     'reason': str(reason)[:240], 'files': files}
            if telemetry:
                value['telemetry_snapshots'] = telemetry
            raw = encode(value)
            folder = self.destination/'generations'
            folder.mkdir(exist_ok=True)
            path = folder/f'{ordinal:020d}.json'
            context['phase'] = 'publish_generation'
            with path.open('xb') as stream:
                stream.write(raw)
            with path.with_suffix('.sha256').open('x', encoding='ascii') as stream:
                stream.write(sha256(raw).hexdigest())
            context['phase'] = 'volume_commit'
            self.commit()
            return {'ordinal': ordinal, 'sha256': sha256(raw).hexdigest(), 'files': len(files)}

    def latest(self):
        generations = self._generations()
        if not generations:
            return None
        # Fail on an incomplete/corrupt latest generation; never silently rewind.
        path = generations[-1]
        raw = path.read_bytes()
        if path.with_suffix('.sha256').read_text(encoding='ascii') != sha256(raw).hexdigest():
            raise ValueError('Incomplete or corrupt latest checkpoint')
        value = json.loads(raw)
        if (value['version'] != VERSION or value['binding'] != self.binding
                or type(value.get('ordinal')) is not int or value['ordinal'] != int(path.stem)):
            raise ValueError('Checkpoint binding differs')
        for name, record in value['files'].items():
            p = safe_relative(name)
            if len(p.parts) < 2 or p.parts[0] not in self.roots:
                raise ValueError('Unknown checkpoint root')
            if (not isinstance(record.get('sha256'), str)
                    or re.fullmatch('[0-9a-f]{64}', record['sha256']) is None
                    or type(record.get('bytes')) is not int or record['bytes'] < 0):
                raise ValueError('Malformed checkpoint blob descriptor')
            blob = self.destination/'blobs'/record['sha256']
            if blob.is_symlink():
                raise ValueError('Checkpoint blobs cannot be symlinks')
            if blob.stat().st_size != record['bytes'] or digest(blob) != record['sha256']:
                raise ValueError('Checkpoint content unavailable or changed')
        return value

    def restore(self):
        if any(root.is_symlink() for root in self.roots.values()):
            raise ValueError('Restore roots cannot be symlinks')
        value = self.latest()
        if value is None:
            return None
        if any(root.exists() and any(root.iterdir()) for root in self.roots.values()):
            raise ValueError('Restore requires empty mutable roots; never merge stale state')
        for name, record in value['files'].items():
            p = safe_relative(name)
            target = self.roots[p.parts[0]].joinpath(*p.parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.destination/'blobs'/record['sha256'], target)
        return value
