"""One-machine cache-only recovery using the frozen full-corpus adapters."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from pipeline_v2.full_corpus.common import file_digest
from pipeline_v2.full_corpus.runner import (
    batches, guard, load_plan, make_store,
)
from pipeline_v2.full_corpus.storage import FullQdrant, ReadonlyCache
from pipeline_v2.retrieval.cache import run_lock

OUTPUT = Path(__file__).resolve().parent
RUN = 'pipeline_v2/artifacts/m3_full_train_20261108_v1'


def event(stage, **values):
    record = {'utc': datetime.now(timezone.utc).isoformat(), 'stage': stage, **values}
    text = json.dumps(record, ensure_ascii=True)
    print(text, flush=True)
    with (OUTPUT / 'events.jsonl').open('a', encoding='utf-8') as stream:
        stream.write(text + '\n')


def protected_hashes(run):
    return {name: file_digest(run / name) for name in (
        'manifest.json', 'seal.json', 'ledger.sqlite3', 'execution_state.json')}


def fixture(store, lexical, cache):
    """Exercise real REST writes, exact readback and idempotent resume."""
    name = 'coliee_restore_fixture_' + str(time.time_ns())
    test = FullQdrant(store.url, name, store.fp, store.dim, timeout=store.timeout)
    if test.info() is not None:
        raise RuntimeError('Fixture collection already exists')
    docs = next(batches(lexical))[1]
    vectors = cache.get_batch([p['passage_id'] for p in docs],
                              [p['exact_input_sha256'] for p in docs])
    test.ensure()
    try:
        if test.matches(docs, vectors):
            raise RuntimeError('New fixture collection is unexpectedly populated')
        test.upsert(docs, vectors)
        test.validate_existing(lexical)
        if test.count() != len(docs) or not test.matches(docs, vectors):
            raise RuntimeError('Fixture exact readback failed')
        # The restore resume branch must skip this already matching batch.
        skipped = int(test.matches(docs, vectors))
        if skipped != 1:
            raise RuntimeError('Fixture resume failed')
        event('fixture', status='PASS', collection=name, points=len(docs),
              resume_skipped_batches=skipped)
    except BaseException:
        event('fixture_preserved_for_inspection', collection=name)
        raise
    else:
        # Delete only this invocation's newly created, verified fixture.
        test._request('DELETE', test.path)
        if test.info() is not None:
            raise RuntimeError('Fixture cleanup failed')
        event('fixture_cleanup', status='PASS', collection=name)
    finally:
        test.session.close()


def main():
    started = time.perf_counter()
    report = {'status': 'STARTED', 'model_requests': 0, 'run': RUN}
    run = ROOT / RUN
    before = protected_hashes(run)
    lexical = store = None
    try:
        _, run, manifest, lexical = load_plan(ROOT, RUN)
        cache = ReadonlyCache(run, manifest['embedding_fingerprint'],
                              manifest['profile']['embedding']['dimensions'])
        with run_lock(run):
            count = batch_count = 0
            for number, docs in batches(lexical):
                values = cache.get_batch([p['passage_id'] for p in docs],
                                         [p['exact_input_sha256'] for p in docs])
                if values is None:
                    raise RuntimeError(f'Missing cache batch {number}')
                count += len(docs)
                batch_count += 1
                if batch_count % 1000 == 0:
                    event('prewrite_cache_audit', batches=batch_count, points=count)
            if (batch_count, count) != (6496, manifest['passages']):
                raise RuntimeError('Unexpected cache coverage')
            event('prewrite_cache_audit', status='PASS', batches=batch_count, points=count)
            guard(ROOT, manifest)
            store = make_store(manifest)
            server = store.server_info()
            if server['version'] != manifest['profile']['qdrant']['version']:
                raise RuntimeError('Qdrant version differs')
            report['server'] = server
            report['collection'] = manifest['collection']
            existing = store.info()
            report['collection_existed'] = existing is not None
            if existing is not None:
                store.check_schema(existing)
                store.validate_existing(lexical)
            report['initial_points'] = store.count() if existing is not None else 0
            event('initial_collection', **report)
            if report['initial_points'] > count:
                raise RuntimeError('Unexpected collection count')
            fixture(store, lexical, cache)
            store.ensure()
            upserted = skipped = 0
            for number, docs in batches(lexical):
                guard(ROOT, manifest)
                values = cache.get_batch([p['passage_id'] for p in docs],
                                         [p['exact_input_sha256'] for p in docs])
                if values is None:
                    raise RuntimeError(f'Cache disappeared at batch {number}')
                if store.matches(docs, values):
                    skipped += 1
                else:
                    store.upsert(docs, values)
                    upserted += 1
                if (number + 1) % 100 == 0:
                    event('restore', batches=number + 1, upserted_batches=upserted,
                          skipped_batches=skipped, elapsed_seconds=time.perf_counter() - started)
            guard(ROOT, manifest)
            final_count = store.count()
            if final_count != manifest['passages']:
                raise RuntimeError('Final collection count differs')
            report.update(status='LOADED_PENDING_FULL_VERIFY', points=final_count,
                          upserted_batches=upserted, skipped_batches=skipped)
    except BaseException as exc:
        report.update(status='FAIL', error_type=type(exc).__name__, error=str(exc),
                      traceback=traceback.format_exc())
    finally:
        if lexical is not None:
            lexical.close()
        if store is not None:
            store.session.close()
        report['protected_files_unchanged'] = before == protected_hashes(run)
        if not report['protected_files_unchanged']:
            report['status'] = 'FAIL'
        report['elapsed_seconds'] = time.perf_counter() - started
        # Invocation-specific receipt preserves earlier failures and resume evidence.
        path = OUTPUT / ('restore_receipt_' + str(time.time_ns()) + '.json')
        path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        event('restore_result', **report)
    return 0 if report['status'] == 'LOADED_PENDING_FULL_VERIFY' else 1


if __name__ == '__main__':
    raise SystemExit(main())
