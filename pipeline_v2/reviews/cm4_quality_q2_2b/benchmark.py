"""CPU-only stage benchmark; index cost separate, timing excludes tracemalloc."""
import argparse
import csv
import hashlib
import json
import platform
import statistics
import time
import tracemalloc
from collections import defaultdict
from pathlib import Path
from replay import HERE, ROOT, PACKAGE, load
from compare import readcsv, writecsv

def quantile(xs, p):
    s = sorted(xs)
    x = (len(s)-1)*p
    lo = int(x)
    return s[lo] + (s[min(lo+1,len(s)-1)]-s[lo])*(x-lo)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--old-root', type=Path, required=True)
    ap.add_argument('--stage', required=True)
    ap.add_argument('--passes', type=int, default=3)
    ap.add_argument('--memory', action='store_true')
    ap.add_argument('--reuse-memory', action='store_true', help='all 120 reused calls only; unchanged index built outside tracemalloc')
    args = ap.parse_args()
    stage = HERE/'stages'/args.stage
    from pipeline_v2.experiments.context_manager_v2 import whole_case_source_index as idx
    rules = None
    if (stage/'case_identity_rules.py').exists():
        rules = load(PACKAGE+'.case_identity_rules', stage/'case_identity_rules.py')
    cip = load(PACKAGE+'._q22b_benchmark', stage/'case_identity_profile.py')
    inventory = args.old_root/'pipeline_v2/reviews/cm4_profile_reference_offline_20261216/SAMPLE_INVENTORY.csv'
    cases = []
    for row in readcsv(inventory):
        raw = (args.old_root/'data/task1_train_files_2026/cases'/row['case_id']).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row['source_hash']
        cases.append((row, raw))
    times = defaultdict(list)
    peaks = defaultdict(list)
    def run_case(row, raw, record=False, memory=False):
        cid, ver, sha = row['case_id'], row['source_version'], row['source_hash']
        def measured(name, fn):
            if memory: tracemalloc.start()
            c, w = time.process_time_ns(), time.perf_counter_ns()
            result = fn()
            cpu, wall = (time.process_time_ns()-c)/1e6, (time.perf_counter_ns()-w)/1e6
            if memory:
                peaks[name].append(tracemalloc.get_traced_memory()[1])
                tracemalloc.stop()
            if record: times[name].append((cpu, wall, row['eval_split']))
            return result
        index = measured('index', lambda: idx.build_index(cid, ver, sha, raw))
        measured('fresh', lambda: cip.build_profile(cid, 'query case', ver, sha, raw))
        measured('reuse', lambda: cip.build_profile(cid, 'query case', ver, sha, raw, index=index))
    for row, raw in cases[:5]: run_case(row, raw)
    for _ in range(args.passes):
        for row, raw in cases: run_case(row, raw, record=True)
    if args.memory:
        for row, raw in cases: run_case(row, raw, memory=True)
    elif args.reuse_memory:
        for row, raw in cases:
            index = idx.build_index(row['case_id'], row['source_version'], row['source_hash'], raw)
            tracemalloc.start()
            cip.build_profile(row['case_id'], 'query case', row['source_version'], row['source_hash'], raw, index=index)
            peaks['reuse'].append(tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
    results = []
    for name, values in times.items():
        for split in ('ALL_TIMING_ONLY','IND_REPRESENTATIVE','IND_CHALLENGE','REGRESSION_AUDIT'):
            selected = values if split == 'ALL_TIMING_ONLY' else [v for v in values if v[2] == split]
            results.append(dict(stage=args.stage, operation=name, split=split, samples=len(selected),
                cpu_p50_ms=quantile([v[0] for v in selected], .5), cpu_p95_ms=quantile([v[0] for v in selected], .95),
                wall_p50_ms=quantile([v[1] for v in selected], .5), wall_p95_ms=quantile([v[1] for v in selected], .95),
                peak_python_alloc_bytes=max(peaks[name]) if peaks[name] else '',
                peak_scope='ALL_120' if peaks[name] else 'NOT_MEASURED',
                full_source_verified_bytes=sum(len(r) for _, r in cases),
                note='fresh includes index; reuse excludes construction, includes source binding checks; peak separate from timing; Windows CPU timer quantized'))
    writecsv(stage/'PERF.csv', results)
    (stage/'PERF_META.json').write_text(json.dumps(dict(python=platform.python_version(), platform=platform.platform(),
        passes=args.passes, cases=len(cases), memory_cases=len(cases) if args.memory or args.reuse_memory else 0,
        memory_operations=['index','fresh','reuse'] if args.memory else ['reuse'] if args.reuse_memory else [],
        extractor_sha256=hashlib.sha256((stage/'case_identity_profile.py').read_bytes()).hexdigest()), indent=2)+'\n')
    print(json.dumps(results[:1]))

if __name__ == '__main__':
    main()
