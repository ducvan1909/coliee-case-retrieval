"""Scoped Python audit guard. Not an OS security boundary against hostile code."""
from contextlib import contextmanager
from pathlib import Path
import os
import sys
from urllib.parse import urlsplit, parse_qs

_roots = None
_installed = False

class IsolationError(RuntimeError):
    pass

def _audit(event, args):
    roots = _roots
    if roots is None:
        return
    if (event.startswith('socket.') and event != 'socket.gethostname') or event in ('subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn'):
        raise IsolationError('Offline replay forbids network/process event: ' + event)
    paths = []
    if event == 'open':
        path, mode, flags = args
        if isinstance(path, int):
            return
        if (isinstance(mode, str) and any(c in mode for c in 'wax+')) or (isinstance(flags, int) and flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)):
            paths = [path]
    elif event == 'sqlite3.connect':
        path = str(args[0])
        if path == ':memory:':
            return
        if path.startswith('file:'):
            query = parse_qs(urlsplit(path).query)
            modes = query.get('mode', [])
            if modes == ['ro'] or (not modes and query.get('immutable') == ['1']):
                return
            raise IsolationError('SQLite URI must use exact read-only mode')
        paths = [path]
    elif event in ('os.rename', 'os.replace', 'os.link', 'os.symlink'):
        paths = list(args[:2])
    elif event in ('os.remove', 'os.rmdir', 'os.mkdir', 'os.chmod', 'os.utime', 'os.truncate'):
        paths = [args[0]]
    for raw in paths:
        try:
            path = Path(os.fsdecode(raw)).resolve()
        except (TypeError, ValueError):
            raise IsolationError('Unresolvable mutation path')
        if not any(path == root or path.is_relative_to(root) for root in roots):
            raise IsolationError('Write outside isolated scratch: ' + str(path))

@contextmanager
def offline_guard(*writable):
    global _installed, _roots
    if not _installed:
        sys.addaudithook(_audit)
        _installed = True
    previous = _roots
    _roots = tuple(Path(p).resolve() for p in writable)
    try:
        yield
    finally:
        _roots = previous
