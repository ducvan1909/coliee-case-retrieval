"""Bounded checkpoint diagnostics, without exception messages or payload data.

A failed diagnostic write remains a failed checkpoint. These records describe
the failed boundary; they never authorize retry, provider submission or replay.
"""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re
import traceback

from .bundle import write_once


VERSION = 'cm4-checkpoint-failure-v1'


def _identifier(value, fallback='unknown', limit=80):
    return value if isinstance(value, str) and re.fullmatch(r'[A-Za-z0-9_.:-]{1,'+str(limit)+'}', value) else fallback


def _relative(value):
    if not isinstance(value, str) or len(value) > 320 or '\\' in value or ':' in value:
        return None
    path = PurePosixPath(value)
    return value if not path.is_absolute() and '..' not in path.parts and path.as_posix() == value else None


def describe_failure(exc, reason, ordinal):
    """Retain structure only: never str(exc), source text, arguments or locals."""
    context = getattr(exc, 'checkpoint_context', {})
    if not isinstance(context, dict):
        context = {}
    record = {'version': VERSION, 'ipc_ordinal': ordinal,
              'reason': _identifier(reason, 'unrecognized_checkpoint_reason', 240),
              'error_type': _identifier(type(exc).__name__),
              'phase': _identifier(context.get('phase')),
              'code': _identifier(context.get('code'), 'checkpoint_failed'),
              'source_relative': _relative(context.get('source_relative')),
              'provider_submission_outcome': 'not_inferred_from_checkpoint_failure',
              'resend_authorized': False}
    for name in ('errno', 'sqlite_errorcode'):
        value = getattr(exc, name, None)
        if type(value) is int:
            record[name] = value
    record['frames'] = [
        {'file': _identifier(Path(frame.filename).name),
         'function': _identifier(frame.name), 'line': frame.lineno}
        for frame in traceback.extract_tb(exc.__traceback__)[-12:]]
    causes, seen = [], {id(exc)}
    cause = exc.__cause__ or exc.__context__
    while cause is not None and id(cause) not in seen and len(causes) < 4:
        seen.add(id(cause))
        causes.append({'error_type': _identifier(type(cause).__name__)})
        cause = cause.__cause__ or cause.__context__
    record['causes'] = causes
    return record


def checkpoint_ack(callback, reason, workdir, ordinal):
    """Keep the original failure even if the local diagnostic cannot be saved."""
    try:
        return {'ok': True, 'checkpoint': callback(reason)}
    except BaseException as exc:
        diagnostic = describe_failure(exc, reason, ordinal)
        response = {'ok': False, 'error_type': diagnostic['error_type'], 'diagnostic': diagnostic}
        relative = f'checkpoint-failures/{ordinal:08d}.json'
        path = Path(workdir)/relative
        try:
            if path.parent.is_symlink() or path.is_symlink():
                raise ValueError('Diagnostic path must not be a symlink')
            write_once(path, diagnostic)
            response['diagnostic_ref'] = {'path': relative, 'sha256': sha256(path.read_bytes()).hexdigest()}
        except BaseException as save_error:
            response['diagnostic_write_error_type'] = _identifier(type(save_error).__name__)
        return response


class DurableCheckpointError(RuntimeError):
    """Worker-visible failure with bounded parent diagnostics attached."""

    def __init__(self, response):
        super().__init__('Durable cloud checkpoint failed; inspect retained checkpoint diagnostic')
        self.checkpoint_response = response


def require_checkpoint_ack(value):
    if not value.get('ok'):
        raise DurableCheckpointError(value)
    return value
