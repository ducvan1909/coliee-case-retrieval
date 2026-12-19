"""Summarize locked advisory outputs and measure CPU-only offline processing."""
import argparse
import ctypes
from ctypes import wintypes
from collections import Counter
import gc
from hashlib import sha256
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter, process_time
import tracemalloc

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q311_history.adapter import adapt_export
from pipeline_v2.experiments.cm4_q311_history.replay import replay_operations
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import writecsv


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def process_memory():
    """Windows RSS and lifetime peak RSS; no extra dependency or service."""
    class Counters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [
            (key, ctypes.c_size_t) for key in ('PeakWorkingSetSize', 'WorkingSetSize',
            'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage',
            'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]
    counters = Counters()
    counters.cb = ctypes.sizeof(counters)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    psapi = ctypes.WinDLL('psapi', use_last_error=True)
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
    if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return counters.WorkingSetSize, counters.PeakWorkingSetSize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--report-dir', type=Path, default=HERE)
    args = parser.parse_args()
    destination = args.report_dir
    destination.mkdir(parents=True, exist_ok=True)
    export_path = args.data / 'EPISODES.json'
    result_path = args.data / 'QUALITY_RESULTS.json'
    export = json.loads(export_path.read_bytes())
    results = json.loads(result_path.read_bytes())
    assert results == adapt_export(export)
    assert len(results) == 473 and all(not r['runtime_authority'] for r in results)
    rows = []
    families, totals = Counter(), Counter()
    for row in results:
        coverage = row['coverage']
        for key, value in coverage.items():
            if isinstance(value, int): totals[key] += value
        families.update(signal['signal'] for signal in row['signal_detection'])
        reads = row['advisory']['suggested_reads']
        rows.append(dict(episode_id=row['episode_id'], request_id=row['request_id'],
            query_case_id=row['query_case_id'], candidate_case_id=row['candidate_case_id'], need_id=row['need_id'],
            cutoff_seq=row['cutoff_seq'], **coverage, suggested_span_fragments=len(reads),
            suggested_unexposed_bytes=sum(r['expected_new_span'][1]-r['expected_new_span'][0] for r in reads),
            semantic_detection='UNKNOWN', potential_tp_effect='UNKNOWN_WITHOUT_SEPARATE_LABEL_EVALUATION',
            runtime_authority=False))
    writecsv(destination / 'EPISODE_COVERAGE.csv', rows)
    dump(destination / 'QUALITY_SUMMARY.json', dict(episodes=len(rows), totals=dict(totals),
        auto_cue_families=dict(families), episodes_with_cues=sum(bool(r['signal_detection']) for r in results),
        episodes_with_suggested_reads=sum(bool(r['advisory']['suggested_reads']) for r in results),
        suggested_span_fragments=sum(r['suggested_span_fragments'] for r in rows),
        suggested_unexposed_bytes=sum(r['suggested_unexposed_bytes'] for r in rows),
        permission_assessments=dict(Counter(r['permission_assessment'] for r in rows)),
        semantic_detection='UNKNOWN', historical_tp_retention='UNKNOWN',
        gold_joined=False, human_declared_signals=0, provider_calls=0,
        export_sha256=sha256(export_path.read_bytes()).hexdigest(),
        locked_results_sha256=sha256(result_path.read_bytes()).hexdigest()))
    benchmarks = []
    for name, function, value in (
        ('adapt_473', adapt_export, export),
        ('historical_replay_12', replay_operations, json.loads((destination/'HISTORICAL_REPLAY_INPUT.json').read_bytes())),
        ('fixture_replay_12', replay_operations, json.loads((destination/'FIXTURE_REPLAY_INPUT.json').read_bytes())),
    ):
        samples = []
        for iteration in range(7):
            gc.collect()
            cpu, wall = process_time(), perf_counter()
            output = function(value)
            samples.append(dict(iteration=iteration, wall_seconds=perf_counter()-wall, cpu_seconds=process_time()-cpu))
        gc.collect()
        tracemalloc.start()
        function(value)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        rss, peak_rss = process_memory()
        benchmarks.append(dict(operation=name, records=len(output), repetitions=7,
            median_wall_seconds=statistics.median(s['wall_seconds'] for s in samples),
            median_cpu_seconds=statistics.median(s['cpu_seconds'] for s in samples),
            peak_traced_python_bytes=peak, process_rss_after_bytes=rss,
            process_lifetime_peak_rss_bytes=peak_rss, samples=samples,
            timing_scope='WARM_IN_MEMORY_API_EXCLUDES_JSON_IO', memory_scope='SEPARATE_TRACEMALLOC_PASS_AND_PROCESS_RSS',
            provider_calls=0, runtime_savings='UNKNOWN'))
    dump(destination/'BENCHMARK.json', benchmarks)
    print(json.dumps(dict(episodes=len(rows), totals=dict(totals), families=dict(families), benchmarks=benchmarks), ensure_ascii=False))


if __name__ == '__main__':
    main()
