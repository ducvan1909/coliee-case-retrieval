"""Replay local retrieval from four sealed gw3 embeddings. Never invoke a provider.

One fully validated session is shared across variants to isolate the vector-loader
change from expensive index initialization. Every variant starts with a fresh
vector cache. OS/Qdrant page caches are deliberately not flushed.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
import math
import re
from pathlib import Path
from time import perf_counter
from urllib.parse import urlparse

from pipeline_v2.experiments.cm4_gpu_schedule import storage
from pipeline_v2.experiments.cm4_gpu_schedule.cli import inventory
from pipeline_v2.experiments.cm4_gpu_schedule.runner import sample_items
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.full_corpus.storage import ReadonlyCache
from pipeline_v2.full_search.hybrid import _ScheduleVectors
from pipeline_v2.full_search.local_fast import FastScheduleVectors
from pipeline_v2.full_search.query_attestation import AttestedSparseHybridSession
from pipeline_v2.full_search.source_tools import SourceToolsSession
from pipeline_v2.m6_hybrid import M6Qdrant, fuse_m6_channels, observation

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def forbidden(*args, **kwargs):
    raise AssertionError('Provider calls forbidden in local benchmark')


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def differences(actual, expected, path='$'):
    if isinstance(actual, dict) and isinstance(expected, dict):
        if actual.keys() != expected.keys():
            return [{'path': path, 'actual_keys': list(actual), 'expected_keys': list(expected)}]
        return [d for k in actual for d in differences(actual[k], expected[k], path+'.'+str(k))]
    if isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            return [{'path': path, 'actual_len': len(actual), 'expected_len': len(expected)}]
        return [d for i, (a, e) in enumerate(zip(actual, expected))
                for d in differences(a, e, path+f'[{i}]')]
    return [] if actual == expected else [{'path': path, 'actual': actual, 'expected': expected}]


def historical_bm25_jitter(diff, passages):
    match = re.fullmatch(r'\$\.passages\[(\d+)\]\.origins\[(\d+)\]\.score', diff['path'])
    if not match:
        return False
    origin = passages[int(match[1])]['origins'][int(match[2])]
    return (origin['branch'] == 'case_local' and origin['channel'] == 'passage_bm25'
            and isinstance(diff.get('actual'), (int, float))
            and isinstance(diff.get('expected'), (int, float))
            and math.isclose(diff['actual'], diff['expected'], abs_tol=1e-12, rel_tol=0))


def run(variants, workers, destination):
    if destination.exists():
        raise ValueError('Refusing to overwrite an existing benchmark')
    run_dir = ROOT / 'cache/gw3'
    before = inventory(run_dir)
    plan = storage.read(run_dir / 'plan.json')
    items = sample_items(plan['items'], 4)
    records = []
    same_process_prepared = {}
    result = {'method': 'shared validated session; fresh vector cache per variant; no OS cache flush',
              'provider_calls': 0, 'workers': workers, 'variants': records,
              'historical_dense_phase_seconds': storage.read(run_dir / 'runs/0001.json')['timing']['dense_cpu_seconds'],
              'gw3_unchanged': None, 'status': 'running'}
    init_started = perf_counter()
    session = AttestedSparseHybridSession(ROOT)
    try:
        address = session.profile['qdrant']['url']
        if urlparse(address).hostname not in ('127.0.0.1', 'localhost', '::1'):
            raise AssertionError('Only read-only local Qdrant is allowed')
        old = session.db
        session.db = M6Qdrant(address, session.manifest['collection'], session.fingerprint,
                             session.dimensions, timeout=old.timeout)
        old.session.close()
        session._query_embedding = forbidden
        result['session_initialization_seconds'] = perf_counter() - init_started
        print(json.dumps({'initialized_seconds': result['session_initialization_seconds']}), flush=True)
        sources = SourceToolsSession(ROOT, snapshot=session.lexical)
        dual = DualSearch(forbidden, pool_limit=50,
                          fallback=lambda case, text: sources.search_case(case, text, limit=2)['hits'])

        def raw_reader(case):
            if Path(case).name != case:
                raise AssertionError('Invalid source filename')
            return (ROOT / 'data/task1_train_files_2026/cases' / case).read_bytes()

        compared = ('channels', 'coverage', 'hits', 'policy', 'query_case', 'query_sha256',
                    'query_vector', 'full_manifest_sha256', 'embedding_fingerprint', 'collection')
        for variant in variants:
            cache = ReadonlyCache(session.lexical.directory, session.fingerprint, session.dimensions)
            if isinstance(session.vectors, FastScheduleVectors):
                session.vectors.clear()
            session.vectors = (_ScheduleVectors(session.lexical.reader, cache) if variant == 'baseline'
                               else FastScheduleVectors(session.lexical.reader, cache, workers=workers))
            record = {'variant': variant, 'items': [], 'status': 'running'}
            records.append(record)
            phase = perf_counter()
            for item in items:
                started = perf_counter()
                base = run_dir / 'items' / item['item_id'][:16]
                prepared_lexical = storage.read(base / 'lexical.json')
                attestation = storage.read(base / 'vector.json')
                actual = session.search_with_attested_query_vector(item['query'], plan['query_case'],
                            attestation, limit=20, prepared=prepared_lexical)
                actual['hits'] = fuse_m6_channels(actual['channels'], 50)
                row = {'item_id': item['item_id'], 'timings': actual['timings']}
                record['items'].append(row)
                save(destination, result)
                oracle = storage.read(base / 'hybrid.json')
                for key in compared:
                    if actual[key] != oracle[key]:
                        raise AssertionError(f'{variant}: {key} differs for {item["item_id"]}')

                def branch(action):
                    if action['args']['text'] != item['query']:
                        raise AssertionError('Unexpected retrieval branch')
                    return observation(deepcopy(actual), action['args']['_m6_need'])

                prepared = dual.prepare(item['action'], branch, raw_reader)
                expected = storage.read(base / 'prepared.json')
                historical_differences = []
                for key in ('query', 'documents', 'passages', 'case_order', 'case_scores', 'missing'):
                    if prepared[key] != expected[key]:
                        diff = differences(prepared[key], expected[key], '$.'+key)
                        row['prepared_differences'] = diff
                        save(destination, result)
                        # Case-local BM25 sums query terms in hash-dependent order.
                        # Permit only its tiny origin-score jitter against a different
                        # historical process. Dense scores and all ordered docs/hits
                        # above remain exact; within-process variants must be exact.
                        allowed = key == 'passages' and all(
                            historical_bm25_jitter(d, prepared['passages']) for d in diff)
                        if not allowed:
                            raise AssertionError(f'{variant}: prepared {key} differs')
                        historical_differences.extend(diff)
                stable = {k: prepared[k] for k in ('query', 'documents', 'passages', 'case_order', 'case_scores', 'missing')}
                if item['item_id'] in same_process_prepared:
                    assert stable == same_process_prepared[item['item_id']], 'Within-process variant differs'
                else:
                    same_process_prepared[item['item_id']] = deepcopy(stable)
                row.update(wall_seconds=perf_counter()-started, parity='PASS',
                           historical_origin_score_jitter=historical_differences,
                           documents_sha256=sha256(storage.encode(prepared['documents'])).hexdigest())
                save(destination, result)
                print(json.dumps({'variant': variant, **row}), flush=True)
            record.update(wall_seconds=perf_counter()-phase, status='PASS',
                          vector_stats=deepcopy(getattr(session.vectors, 'stats', {})))
            save(destination, result)
        result['gw3_unchanged'] = inventory(run_dir) == before
        if not result['gw3_unchanged']:
            raise AssertionError('Historical gw3 files changed')
        result['status'] = 'PASS'
        result['adapter_sha256'] = sha256((ROOT / 'pipeline_v2/full_search/local_fast.py').read_bytes()).hexdigest()
        save(destination, result)
        return result
    except BaseException as exc:
        result.update(status='FAIL', error_type=type(exc).__name__, error=str(exc),
                      gw3_unchanged=inventory(run_dir) == before)
        save(destination, result)
        raise
    finally:
        if 'sources' in locals():
            sources.close()
        session.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--variants', nargs='+', choices=('baseline', 'optimized'),
                        default=['baseline', 'optimized'])
    parser.add_argument('--workers', type=int, choices=range(1, 5), default=2)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    run(args.variants, args.workers, args.output.resolve())
