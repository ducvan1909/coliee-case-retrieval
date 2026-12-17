"""Isolated CPU-only native-event history benchmark; no providers or campaigns."""
import argparse
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import types
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
BASE = 'a6679419f57ec9d9f68bb8e7808c1594e885f041'
MODULE = 'pipeline_v2/experiments/cm4_modal_runtime/compact_profile_telemetry.py'


def baseline():
    raw = subprocess.check_output(['git', 'show', BASE + ':' + MODULE], cwd=ROOT)
    module = types.ModuleType('q23c_exact_collector')
    exec(compile(raw, 'q23c_exact_collector', 'exec'), module.__dict__)
    return module


def percentile(values, p):
    values = sorted(values)
    place = (len(values) - 1) * p
    low = int(place)
    high = min(low + 1, len(values) - 1)
    return values[low] + (values[high] - values[low]) * (place - low)


@contextmanager
def io_counts():
    counts = {'manifest_reads': 0, 'attempt_reads': 0, 'response_reads': 0}
    read_bytes, read_text = Path.read_bytes, Path.read_text

    def binary(path, *args, **kwargs):
        if path.parent.name == 'manifests':
            counts['manifest_reads'] += 1
        return read_bytes(path, *args, **kwargs)

    def text(path, *args, **kwargs):
        if path.name == 'attempt.json': counts['attempt_reads'] += 1
        elif path.name == 'response.json': counts['response_reads'] += 1
        return read_text(path, *args, **kwargs)

    with patch.object(Path, 'read_bytes', binary), patch.object(Path, 'read_text', text):
        yield counts


def worker(args):
    from pipeline_v2.experiments.cm4_modal_runtime import compact_profile_telemetry as current
    from pipeline_v2.reviews.cm4_quality_q2_3d.synthetic_fixture import Fixture
    from pipeline_v2.reviews.cm4_quality_q2_3b.benchmark import ram
    production_hash = sha256((ROOT / MODULE).read_bytes()).hexdigest()
    selected = baseline() if args.variant == 'BASE_Q23C' else current
    samples = []
    checkpoints = []
    oracle_checks = 0

    with TemporaryDirectory(prefix='q23d-bench-') as directory:
        fixture = Fixture(directory, 'CORE')
        snapshot_path = Path(directory) / 'TELEMETRY.json'

        def collect(operation, checkpoint):
            with io_counts() as reads:
                cpu, wall = process_time_ns(), perf_counter_ns()
                result = selected.collect(fixture, fixture.transport)
                cpu = (process_time_ns() - cpu) / 1e6
                wall = (perf_counter_ns() - wall) / 1e6
            stats = deepcopy(getattr(fixture, 'last_compact_profile_telemetry_metrics', {}))
            total_rows = sum(stats.get(key, 0) for key in ('event_rows_read', 'anchor_rows_read', 'request_source_rows_read'))
            working, peak = ram()
            samples.append(dict(variant=args.variant, history_events=args.size, operation=operation,
                checkpoint=checkpoint, actual_events=fixture.ledger.latest_seq(), cpu_ms=cpu, wall_ms=wall, working_set_bytes=working, process_peak_bytes=peak,
                bytes_written=0, event_rows_read=stats.get('event_rows_read', 0),
                anchor_rows_read=stats.get('anchor_rows_read', 0), request_source_rows_read=stats.get('request_source_rows_read', 0),
                event_records_read_total=total_rows, metadata_stats=stats.get('metadata_stats', 0),
                derived_rows_verified=stats.get('derived_rows_verified', 0),
                collector_path=stats.get('path', 'historical_full_stateview_adapter'), **reads,
                content_rows_read=total_rows + sum(reads.values())))
            return result

        def persist(result, operation, checkpoint):
            cpu, wall = process_time_ns(), perf_counter_ns()
            selected.write_snapshot(snapshot_path, result)
            cpu, wall = (process_time_ns() - cpu) / 1e6, (perf_counter_ns() - wall) / 1e6
            working, peak = ram()
            samples.append(dict(variant=args.variant, history_events=args.size, operation=operation,
                checkpoint=checkpoint, actual_events=fixture.ledger.latest_seq(), cpu_ms=cpu, wall_ms=wall, working_set_bytes=working, process_peak_bytes=peak,
                bytes_written=snapshot_path.stat().st_size, content_rows_read=0))
            assert selected.read_snapshot(snapshot_path) == result

        for number in range(1, args.checkpoints + 1):
            target = max(2, round(args.size * number / args.checkpoints))
            added = fixture.add_requests(target - fixture.ledger.latest_seq())
            for event in added:
                # 10% of admissions have a physical attempt, half have response.
                revision = event['cm_context']['revision']
                if revision % 10 == 0:
                    fixture.attempt(event['request_id'], response=(revision % 20 == 0))
            result = collect('checkpoint_collect', number)
            persist(result, 'checkpoint_persist', number)
            assert result == current.collect_full(fixture, fixture.transport)
            oracle_checks += 1
            checkpoints.append(dict(checkpoint=number, actual_events=fixture.ledger.latest_seq(),
                admissions=len(fixture.canonical.requests), differential_equal=True))

        for number in range(args.repeats):
            result = collect('noop_collect', number)
            persist(result, 'persist', number)
            assert result == current.collect_full(fixture, fixture.transport)
            oracle_checks += 1
        if args.variant == 'CURRENT':
            for number in range(args.repeats):
                fixture.close_cache()
                result = collect('cold_rebuild', number)
                assert result == current.collect_full(fixture, fixture.transport)
                oracle_checks += 1
            for number in range(args.repeats):
                fixture.add_requests(1)
                result = collect('incremental_update', number)
                assert result == current.collect_full(fixture, fixture.transport)
                oracle_checks += 1
        fixture.close_cache()
    assert production_hash == sha256((ROOT / MODULE).read_bytes()).hexdigest(), 'Production changed during benchmark'
    return dict(base=BASE, variant=args.variant, history_events=args.size, production_sha256=production_hash,
                samples=samples, checkpoints=checkpoints, oracle_checks=oracle_checks, provider_calls=0,
                note='Synthetic canonical state adapter excludes historical StateView deepcopy; 10% physical attempts; 50% responses; IO counters instrumented in timing')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', nargs='+', type=int, default=[100, 500, 1000, 5000])
    parser.add_argument('--size', type=int)
    parser.add_argument('--variant', choices=('BASE_Q23C', 'CURRENT'))
    parser.add_argument('--worker', action='store_true')
    parser.add_argument('--checkpoints', type=int, default=10)
    parser.add_argument('--repeats', type=int, default=3)
    parser.add_argument('--resume', action='store_true', help='Reuse complete captures with matching production hash and sample counts')
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(worker(args))); return
    from pipeline_v2.reviews.cm4_quality_q2_3c.configuration_probe import writecsv
    captures = []
    expected_hash = sha256((ROOT / MODULE).read_bytes()).hexdigest()
    folder = HERE / 'measurements'
    folder.mkdir(exist_ok=True)
    for size in args.sizes:
        for variant in ('BASE_Q23C', 'CURRENT'):
            target = folder / (variant + '_' + str(size) + '.json')
            expected_counts = {'checkpoint_collect': args.checkpoints, 'checkpoint_persist': args.checkpoints,
                               'noop_collect': args.repeats, 'persist': args.repeats}
            if variant == 'CURRENT':
                expected_counts.update(cold_rebuild=args.repeats, incremental_update=args.repeats)
            result = None
            if args.resume and target.is_file():
                saved = json.loads(target.read_bytes())
                counts = {op: sum(item['operation'] == op for item in saved['samples']) for op in expected_counts}
                if (saved['production_sha256'] == expected_hash and saved['variant'] == variant
                        and saved['history_events'] == size and counts == expected_counts
                        and len(saved['checkpoints']) == args.checkpoints
                        and all(item['differential_equal'] for item in saved['checkpoints'])):
                    result = saved
            command = [sys.executable, '-B', str(Path(__file__).resolve()), '--worker', '--variant', variant,
                       '--size', str(size), '--checkpoints', str(args.checkpoints), '--repeats', str(args.repeats)]
            if result is None:
                result = json.loads(subprocess.check_output(command, cwd=ROOT))
            assert result['production_sha256'] == expected_hash, 'Mixed production revisions in benchmark'
            target.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
            captures.append(result)
            (HERE / 'BENCHMARK_PROGRESS.json').write_text(json.dumps(dict(production_sha256=expected_hash,
                completed=[value['variant'] + '_' + str(value['history_events']) for value in captures],
                requested_sizes=args.sizes), indent=2) + '\n', encoding='utf-8')
            print(json.dumps(dict(size=size, variant=variant, oracle_checks=result['oracle_checks'])), flush=True)
    rows = []
    for capture in captures:
        operations = sorted(set(item['operation'] for item in capture['samples']))
        for operation in operations:
            data = [item for item in capture['samples'] if item['operation'] == operation]
            row = dict(variant=capture['variant'], history_events=capture['history_events'], operation=operation,
                samples=len(data), actual_events_min=min(item['actual_events'] for item in data),
                actual_events_max=max(item['actual_events'] for item in data), cpu_p50_ms=percentile([item['cpu_ms'] for item in data], .5),
                cpu_p95_ms=percentile([item['cpu_ms'] for item in data], .95), cpu_cumulative_ms=sum(item['cpu_ms'] for item in data),
                wall_p50_ms=percentile([item['wall_ms'] for item in data], .5),
                wall_p95_ms=percentile([item['wall_ms'] for item in data], .95), wall_cumulative_ms=sum(item['wall_ms'] for item in data),
                working_set_bytes=max(item['working_set_bytes'] for item in data), process_peak_bytes=max(item['process_peak_bytes'] for item in data))
            for key in ('bytes_written', 'content_rows_read', 'event_records_read_total', 'event_rows_read', 'anchor_rows_read',
                        'request_source_rows_read', 'manifest_reads', 'attempt_reads', 'response_reads', 'metadata_stats', 'derived_rows_verified'):
                column = 'native_event_records_read_total' if key == 'event_records_read_total' else key + '_total'
                row[column] = sum(item.get(key, 0) for item in data)
            row['provider_calls'] = 0
            rows.append(row)
    writecsv(HERE / 'PERFORMANCE.csv', rows)
    (HERE / 'BENCHMARK_SUMMARY.json').write_text(json.dumps(dict(
        base=BASE, sizes=args.sizes, differential_checks=sum(value['oracle_checks'] for value in captures),
        all_equal=True, provider_calls=0), indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
