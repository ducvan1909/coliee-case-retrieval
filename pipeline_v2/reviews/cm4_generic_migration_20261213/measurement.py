"""Process-local instrumentation for offline rehearsal, never runtime policy."""
from collections import Counter
from contextlib import contextmanager
import ctypes
import os
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_local_runtime import migration, plan, runner
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


def process_io():
    if os.name != 'nt':
        return None
    class Counters(ctypes.Structure):
        _fields_ = [(name, ctypes.c_ulonglong) for name in (
            'read_operations', 'write_operations', 'other_operations',
            'read_bytes', 'write_bytes', 'other_bytes')]
    values = Counters()
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = ctypes.c_void_p
    kernel.GetProcessIoCounters.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters)]
    if not kernel.GetProcessIoCounters(kernel.GetCurrentProcess(), ctypes.byref(values)):
        raise ctypes.WinError(ctypes.get_last_error())
    return {name: getattr(values, name) for name, _ in values._fields_}


@contextmanager
def measure(journal=None):
    hashes, hash_bytes, times, calls = Counter(), Counter(), Counter(), Counter()
    replaced = []
    io_before = process_io()
    def replace(owner, name, wrapper):
        original = getattr(owner, name)
        setattr(owner, name, wrapper(original))
        replaced.append((owner, name, original))
    def digest_wrapper(original):
        def measured(path):
            key = str(path)
            hashes[key] += 1
            hash_bytes[key] += Path(path).stat().st_size
            return original(path)
        return measured
    def timer(name):
        def wrapper(original):
            def measured(*args, **kwargs):
                start = perf_counter()
                calls[name] += 1
                try:
                    return original(*args, **kwargs)
                finally:
                    times[name] += perf_counter() - start
            return measured
        return wrapper
    report = {}
    copy_hashes, copy_bytes = Counter(), Counter()
    def copy_wrapper(original):
        timed = timer('copy_inclusive_seconds')(original)
        def measured(path, source, digest):
            key = str(source)
            copy_hashes[key] += 1
            copy_bytes[key] += Path(source).stat().st_size
            return timed(path, source, digest)
        return measured
    replace(storage, 'digest', digest_wrapper)
    replace(plan, 'digest', digest_wrapper)
    if journal is not None:
        replace(journal, 'copy_from', copy_wrapper)
    replace(runner, 'execute', timer('preflight_inclusive_seconds'))
    replace(migration, 'validate_import', timer('validate_inclusive_seconds'))
    try:
        yield report
    finally:
        for owner, name, original in reversed(replaced):
            setattr(owner, name, original)
        io_after = process_io()
        report.update(hash_calls=dict(hashes), hash_bytes=dict(hash_bytes),
                      copy_source_hash_calls=dict(copy_hashes), copy_source_hash_bytes=dict(copy_bytes),
                      timings_inclusive=dict(times), calls=dict(calls),
                      io_scope='Windows process logical I/O during materialize/reopen, including SQLite; not physical device traffic',
                      process_io_delta={key: io_after[key] - io_before[key] for key in io_before} if io_before else None,
                      hash_scope='storage.digest, local plan.digest, and copy_from source SHA-256; excludes other direct sha256 and native SQLite hashing')
