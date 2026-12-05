"""Shared worker lock and cost reduction; no historical experiment entrypoint."""
from contextlib import contextmanager
from pathlib import Path
from math import isfinite
import sqlite3,json

class WorkerBusyError(RuntimeError): pass


@contextmanager
def worker_lock(job_dir):
    """The child owns this OS-released lock even when its launching parent dies."""
    directory=Path(job_dir);directory.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(directory/'worker_lock.sqlite3',timeout=0)
    try:
        try:
            db.execute('CREATE TABLE IF NOT EXISTS worker_lock_marker(id INTEGER PRIMARY KEY)')
            db.commit();db.execute('BEGIN EXCLUSIVE')
        except sqlite3.OperationalError as exc:
            raise WorkerBusyError('Native worker already owns this job; do not start another provider worker') from exc
        yield
    finally: db.close()


def worker_is_running(job_dir):
    """A read-only probe; never creates or writes a lock database."""
    path=Path(job_dir)/'worker_lock.sqlite3'
    if not path.is_file(): return False
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=0)
    try:
        try: db.execute('SELECT name FROM sqlite_master LIMIT 1').fetchall()
        except sqlite3.OperationalError as exc:
            if 'locked' in str(exc).lower() or 'busy' in str(exc).lower(): return True
            raise
        return False
    finally: db.close()


def _cost(usage,embedding,rerank,directory,uncertain):
    rank_results=[json.loads(p.read_bytes()) for p in (Path(directory)/'reranker').glob('*/result.json')]
    valid_output=lambda r:type(r.get('output_tokens'))is int and r['output_tokens']>=0
    valid_elapsed=lambda r:type(r.get('elapsed_seconds'))in(int,float) and isfinite(r['elapsed_seconds']) and r['elapsed_seconds']>=0
    missing_rank_output=sum(not valid_output(r) for r in rank_results)
    missing_rank_elapsed=sum(not valid_elapsed(r) for r in rank_results)
    flags={'input_tokens':bool(uncertain or usage.get('unknown_input_token_requests') or embedding.get('unknown_token_attempts')),
        'output_tokens':bool(uncertain or usage.get('unknown_output_token_requests') or missing_rank_output),
        'latency_ms':bool(uncertain or usage.get('unknown_provider_latency_requests') or missing_rank_elapsed
                          or embedding.get('reported_client_rpc_seconds') is None)}
    known={'input_tokens':usage.get('reported_input_tokens',0)+embedding.get('known_input_tokens',0)+rerank.get('known_input_tokens',0),
        'output_tokens':usage.get('reported_output_tokens',0)+sum(r['output_tokens'] for r in rank_results if valid_output(r)),
        'latency_ms':usage.get('reported_provider_latency_ms',0)+(embedding.get('reported_client_rpc_seconds') or 0)*1000+
            sum(r['elapsed_seconds'] for r in rank_results if valid_elapsed(r))*1000}
    return {k:None if flags[k] else v for k,v in known.items()},flags

