"""Scoped Windows extended-path leaf I/O preserving logical Path identities.

Applies the `\\\\?\\` prefix only at leaf filesystem calls when a Windows path
exceeds MAX_PATH margins (>=240 chars). Logical `str(path)`, `resolve()`,
cache keys, hashes, and protocol bindings remain unchanged.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import threading

_LOCK = threading.RLock()
_DEPTH = 0
_ORIGINALS = {}


def to_extended_path(path):
    """Convert a long Windows path to extended-length form for leaf OS calls."""
    if sys.platform != 'win32':
        return os.fspath(path)
    raw = os.fspath(path)
    if isinstance(raw, bytes):
        return raw
    if raw.startswith(('\\\\?\\', '\\\\.\\')):
        return raw
    absolute = os.path.abspath(raw)
    if len(absolute) < 240:
        return raw
    if absolute.startswith('\\\\'):
        return '\\\\?\\UNC\\' + absolute[2:]
    return '\\\\?\\' + absolute


def _wrap_path(method):
    def wrapped(self, *args, **kwargs):
        target = Path(to_extended_path(self))
        return method(target, *args, **kwargs)
    return wrapped


def _wrap_replace(method):
    def wrapped(self, target):
        return method(Path(to_extended_path(self)), Path(to_extended_path(target)))
    return wrapped


def _wrap_os_one(fn):
    def wrapped(path, *args, **kwargs):
        return fn(to_extended_path(path), *args, **kwargs)
    return wrapped


def _wrap_os_two(fn):
    def wrapped(src, dst, *args, **kwargs):
        return fn(to_extended_path(src), to_extended_path(dst), *args, **kwargs)
    return wrapped


@contextmanager
def extended_path_io():
    """Re-entrant context enabling >260-char leaf I/O on Windows."""
    global _DEPTH
    if sys.platform != 'win32':
        yield
        return
    with _LOCK:
        if _DEPTH == 0:
            path_methods = ('open', 'read_bytes', 'write_bytes', 'read_text', 'write_text',
                            'stat', 'lstat', 'exists', 'is_file', 'is_dir', 'mkdir', 'unlink', 'rmdir')
            for name in path_methods:
                orig = getattr(Path, name)
                _ORIGINALS[('Path', name)] = orig
                setattr(Path, name, _wrap_path(orig))
            for name in ('replace', 'rename'):
                orig = getattr(Path, name)
                _ORIGINALS[('Path', name)] = orig
                setattr(Path, name, _wrap_replace(orig))
            for name in ('replace', 'rename'):
                orig = getattr(os, name)
                _ORIGINALS[('os', name)] = orig
                setattr(os, name, _wrap_os_two(orig))
            for name in ('makedirs', 'mkdir', 'remove', 'unlink', 'stat'):
                orig = getattr(os, name)
                _ORIGINALS[('os', name)] = orig
                setattr(os, name, _wrap_os_one(orig))
        _DEPTH += 1
    try:
        yield
    finally:
        with _LOCK:
            _DEPTH -= 1
            if _DEPTH == 0:
                for (owner, name), orig in list(_ORIGINALS.items()):
                    if owner == 'Path':
                        setattr(Path, name, orig)
                    else:
                        setattr(os, name, orig)
                _ORIGINALS.clear()


def probe_long_paths(directory):
    """Verify >260-char file + sidecar write/read/replace inside extended_path_io."""
    directory = Path(directory).resolve()
    probe_root = directory / '_winpath_probe'
    deep = probe_root / ('a' * 64) / ('b' * 64) / ('c' * 64) / ('d' * 64)
    target = deep / 'lexical.binding.json.sha256'
    temp = deep / 'lexical.binding.json.sha256.tmp'
    with extended_path_io():
        deep.mkdir(parents=True, exist_ok=True)
        try:
            temp.write_bytes(b'ok')
            os.replace(temp, target)
            if target.read_bytes() != b'ok':
                raise OSError('Windows long-path probe read mismatch')
            length = len(str(target))
        finally:
            for item in (temp, target):
                if item.exists():
                    item.unlink()
            cur = deep
            while cur != directory and cur.exists():
                try:
                    cur.rmdir()
                except OSError:
                    break
                cur = cur.parent
    return {'probe_max_path_chars': length, 'passed': length > 260}
