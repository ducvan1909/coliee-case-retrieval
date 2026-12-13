"""Compare paired offline targets, retaining per-artifact telemetry in cache."""
from collections import Counter
from pathlib import Path
import argparse
import json
import os

from pipeline_v2.experiments.cm4_local_runtime import train_run
from pipeline_v2.experiments.cm4_local_runtime.case_artifacts import resolve_case
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.evaluate_local_campaign import evaluate_run


def compare(root, names):
    source = root / 'cache/cm4-runs/selected10-contextfix-v3-20261212'
    labels = root / 'data/task1_train_files_2026/clean_task1_train_labels_2026.json'
    baseline_evaluation = evaluate_run(source, labels)
    source_manifest = train_run.read_run(source)
    summaries = []
    for name in names:
        target = train_run.run_path(root, name)
        report = storage.read(target / 'OFFLINE_FIXTURE_REPORT.json')
        manifest = train_run.read_run(target)
        evaluation = evaluate_run(target, labels)
        assert evaluation['cases'] == baseline_evaluation['cases']
        assert manifest['selection'] == source_manifest['selection']
        assert not (target / 'MIGRATION_READY.json').exists()
        completed = manifest['migration']['completed_plans']
        for row in manifest['cases']:
            if row['run_relative'] not in completed:
                continue
            owner = resolve_case(target, row, manifest)
            for relative in ('RESULT.json', 'PLAN.json'):
                assert storage.digest(owner.path(relative)) == storage.digest(source / row['run_relative'] / relative)
            if report['storage_mode'] == 'reference':
                assert not (target / row['run_relative']).exists()
        audit = manifest['migration']['baseline']
        usage = {key: sum(row['native'].get(key, 0) for row in audit) for key in (
            'requests', 'retries', 'actions', 'reported_input_tokens', 'reported_output_tokens',
            'unknown_receipts', 'unknown_provider_latency_requests')}
        costs = [{key: row['active_case_cost'].get(key) for key in (
            'requests', 'known_cost_usd', 'unknown_cost_requests', 'reserved_unknown_cost_usd')}
            for row in audit]
        measurement = report['entire_run_measurement']
        materialization = report['materialization_measurement']
        hashes = Counter()
        for counts in (measurement['hash_calls'], materialization['copy_source_hash_calls']):
            for path, count in counts.items():
                if path.startswith('\\\\?\\UNC\\'):
                    path = '\\\\' + path[8:]
                elif path.startswith('\\\\?\\'):
                    path = path[4:]
                hashes[os.path.normcase(str(Path(path).resolve()))] += count
        hash_bytes = sum(measurement['hash_bytes'].values()) + sum(materialization['copy_source_hash_bytes'].values())
        summaries.append({key: report[key] for key in (
            'storage_mode', 'elapsed_seconds', 'timings', 'copied_files', 'copied_payload_bytes',
            'journal_bytes', 'target_bytes', 'journal_sealed_payload_bytes', 'request_id',
            'native_usage', 'provider_calls', 'modal_calls', 'source_fence_unchanged')} | {
                'run': str(target), 'total_native_usage': usage, 'costs_by_query_case': costs,
                'evaluation_equal': True, 'scored_cases': evaluation['scored_cases'],
                'process_io_delta': measurement['process_io_delta'],
                'instrumented_hash_calls': sum(hashes.values()), 'instrumented_hash_bytes': hash_bytes,
                'instrumented_hash_count_histogram': dict(sorted(Counter(hashes.values()).items())),
                'materialization_calls': materialization['calls'],
                'materialization_timings_inclusive': materialization['timings_inclusive'],
                'per_artifact_measurement': str(target / 'OFFLINE_FIXTURE_REPORT.json')})
    assert summaries[0]['total_native_usage'] == summaries[1]['total_native_usage']
    assert summaries[0]['costs_by_query_case'] == summaries[1]['costs_by_query_case']
    assert summaries[0]['native_usage'] == summaries[1]['native_usage']
    assert summaries[0]['request_id'] == summaries[1]['request_id']
    value = {'status': 'PASS_PAIRED_OFFLINE', 'order': names, 'samples_per_mode': 1,
             'cache_caveat': 'Sequential copy then reference; OS caches not flushed. Observed timings are not guaranteed speedups.',
             'hash_scope': measurement['hash_scope'], 'io_scope': measurement['io_scope'], 'runs': summaries}
    out = Path(__file__).with_name('PAIRED_VALIDATION.json')
    out.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return {'status': value['status'], 'report': str(out), 'runs': [
        {key: row[key] for key in ('storage_mode', 'elapsed_seconds', 'target_bytes', 'journal_bytes', 'evaluation_equal')}
        for row in summaries]}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs', nargs=2)
    args = parser.parse_args()
    print(json.dumps(compare(Path.cwd(), args.runs), indent=2))
