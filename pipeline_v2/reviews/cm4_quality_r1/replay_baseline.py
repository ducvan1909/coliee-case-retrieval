"""R1 read-only historical replay. No retrieval, inference or campaign mutation.

Uses the AG inventory only to locate frozen search queries; events.sqlite3 is
read in SQLite read-only mode. Prepared query/documents/binding and pre-score
insertion order are unavailable: reconstructed finish inputs are NOT an original
preparation or an authorization to resume a historical campaign.
"""
import argparse
from collections import Counter
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import types

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch

BASE = 'f9c1ce48657b69310db10ee5475dcdac61e7fac2'
MODULE = 'pipeline_v2/experiments/context_manager_v2/dual_search.py'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                             separators=(',', ':')).encode()).hexdigest()


def forbidden(*args, **kwargs):
    raise AssertionError('Offline replay must not call retrieval or reranker')


def cohort(record):
    run = record['run_id']
    if run in ('PROD_SELECTED10_EVFIX', 'PROD_CONTINUE_C74BFD'):
        return 'Production_complete'
    if run in ('E1_COMPACT_2CASES_V2', 'E1_COMPACT_053591_V4'):
        return 'E1_complete'
    if run == 'PROD_CONTINUE_C74BFD_PARTIAL':
        return '006926_partial_audit'
    return None


def reconstruct(observation):
    dr = observation['dual_retrieval']
    hits = {row['hit_ref']: row for row in observation['hits']}
    passages = deepcopy(dr['scored_passages'])
    scores = [row.pop('score') for row in passages]
    for row in passages:
        if row['hit_ref'] in hits:
            row['preview'] = deepcopy(hits[row['hit_ref']]['preview'])
    prepared = dict(version='cm4-dual-prepared-v1', query='', documents=[],
                    passages=passages, need=deepcopy(observation['m6_source_need']),
                    query_case=observation['query_case'],
                    branch_records=deepcopy(dr['branches']),
                    case_order=deepcopy(dr['case_union']),
                    case_scores=deepcopy(dr['case_rrf']),
                    missing=deepcopy(dr['missing_passage']), review_limit=10, pool_limit=50)
    prepared['binding'] = fingerprint(prepared)
    return prepared, scores


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root', type=Path, required=True,
                        help='Checkout containing existing AG audit inventories')
    parser.add_argument('--output-dir', type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    audit = args.artifact_root / 'pipeline_v2/reviews'
    inventory_path = audit / 'cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json'
    funnel_path = audit / 'cm4_quality_funnel_audit_20261216/RESULTS/extracted_runs.json'
    inventory, funnel = read_json(inventory_path), read_json(funnel_path)
    funnel_index = {(r['run_id'], r['query_id']): r for r in funnel}
    source = subprocess.check_output(['git', 'show', f'{BASE}:{MODULE}'], cwd=ROOT)
    original = types.ModuleType('fixed_r1_baseline')
    exec(compile(source, f'{BASE}:{MODULE}', 'exec'), original.__dict__)
    old, new = original.DualSearch(forbidden), DualSearch(forbidden)
    rows, failures, totals = [], [], Counter()
    for record in inventory:
        group = cohort(record)
        if group is None:
            continue
        db = Path(record['case_dir']) / 'work/native/session/events.sqlite3'
        with sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True) as connection:
            events = {aid: (seq, json.loads(result)) for seq, aid, result in connection.execute(
                "SELECT seq,json_extract(record,'$.action_id'),json_extract(record,'$.result') "
                "FROM events WHERE json_extract(record,'$.kind')='action_result' "
                "AND json_extract(record,'$.status')='success' "
                "AND json_extract(record,'$.result.observation.dual_retrieval') IS NOT NULL ORDER BY seq")}
        funnel_sqs = {r['query_id']: r for r in funnel_index[(record['run_id'], record['query_case'])]['search_queries']}
        # Only the frozen inventory scope is replayed, including the 14-query partial.
        for sq in record['search_queries']:
            sqid = sq['search_query_id']
            seq, result = events[sqid]
            obs = result['observation']
            prepared, scores = reconstruct(obs)
            before = deepcopy(prepared)
            expected = old.finish(prepared, scores)
            actual = new.finish(prepared, scores)
            historical_candidates = result['candidates']
            checks = {
                'base_vs_refactor': expected == actual,
                'historical_observation': actual.observation == obs,
                'historical_candidates': list(actual.candidates) == historical_candidates,
                'prepared_immutable': prepared == before,
                'event_seq': seq == sq['event_result_seq'],
                'ag_ordered_hits': [r['hit_ref'] for r in obs['hits']] == [r['hit_ref'] for r in sq['runtime_hits']],
                'ag_scores': [(p['hit_ref'], p['score'], p['case_rank'], p['span_bytes']) for p in obs['dual_retrieval']['scored_passages']] == [(p['hit_ref'], p['score'], p['case_rank'], p['span_bytes']) for p in sq['scored_passages']],
                'funnel_hits': [(p['hit_ref'], p['score']) for p in obs['hits']] == [(p['hit_ref'], p['score']) for p in funnel_sqs[sqid]['shortlist_hits']],
                'funnel_candidates': historical_candidates == funnel_sqs[sqid]['shortlist_candidates'],
            }
            differences = [k for k, v in checks.items() if not v]
            if differences:
                failures.append({'run_id': record['run_id'], 'search_query_id': sqid, 'checks': differences})
            rows.append(dict(cohort=group, run_id=record['run_id'], query_case=record['query_case'],
                             search_query_id=sqid, event_result_seq=seq, pairs=len(actual.candidates),
                             hits=len(obs['hits']), scored_passages=len(scores),
                             ordered_hit_refs_sha256=digest([r['hit_ref'] for r in actual.observation['hits']]),
                             ordered_candidates_sha256=digest(list(actual.candidates)),
                             observation_sha256=digest(actual.observation),
                             exact_match=not differences, diff='|'.join(differences) or 'NONE'))
            totals[group] += len(actual.candidates)
    required = {'Production_complete': 473, 'E1_complete': 203, '006926_partial_audit': 124}
    if dict(totals) != required:
        failures.append({'cohort_totals': dict(totals), 'expected': required})
    args.output_dir.mkdir(parents=True, exist_ok=True)
    with (args.output_dir / 'BASELINE_DIFF.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary = dict(base=BASE, base_source_sha256=sha256(source).hexdigest(),
                   inventory_sha256=sha256(inventory_path.read_bytes()).hexdigest(),
                   funnel_sha256=sha256(funnel_path.read_bytes()).hexdigest(),
                   search_queries=len(rows), cohort_search_queries=dict(Counter(r['cohort'] for r in rows)),
                   pairs=dict(totals), failures=failures, elapsed_s=time.perf_counter()-wall,
                   cpu_s=time.process_time()-cpu,
                   coverage='Reconstructed finish only; original preparation and pre-score order unavailable',
                   remote_calls=0, new_tokens=0, new_cost=0)
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes
        class MemoryCounters(ctypes.Structure):
            _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [(k, ctypes.c_size_t) for k in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
        counters = MemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]
        if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            summary['peak_working_set_bytes'] = counters.PeakWorkingSetSize
    (args.output_dir / 'REPLAY_SUMMARY.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
