"""Run the locked twenty-case matrix through the isolated native harness."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter, process_time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q43b_native_read.core import run


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--specs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(HERE):
        raise ValueError('Fresh output within Q4.3b report directory required')
    output.mkdir(parents=True)
    records = read(args.specs)
    inputs = read(args.specs.parent / 'INPUT_HASHES.json')
    assert len(records) == 20
    def unchanged():
        return all(sha256(Path(name).read_bytes()).hexdigest() == expected for name, expected in inputs.items())
    assert unchanged(), 'Inputs changed since specification binding'
    rows = []
    for record in records:
        spec = read(Path(record['specification']))
        started, cpu = perf_counter(), process_time()
        result = run(spec)
        elapsed, parent_cpu = perf_counter() - started, process_time() - cpu
        write(output / (record['case'] + '.json'), result)
        native = result['native']
        control = result['q43_control']
        row = dict(case=record['case'], historical=record['historical'],
                   q43_locator=control['locator']['status'], authorized=control['stages']['AUTHORIZED'],
                   q43b_locator=result.get('q43b_locator', {}).get('status', 'UNKNOWN'),
                   native_status=native['status'], exact_fitter=native.get('exact_fitter', 'NOT_ATTEMPTED'),
                   delivery=native.get('delivery', 'UNKNOWN'), cite_authority=native.get('cite_authority', 'UNKNOWN'),
                   parent_wall_seconds=elapsed, parent_cpu_seconds_excludes_child=parent_cpu,
                   child_cpu_seconds=native.get('local_cpu_seconds', 'UNKNOWN'),
                   child_wall_seconds=native.get('local_wall_seconds', 'UNKNOWN'),
                   http_mock_calls=native.get('http_mock_calls', 0),
                   baseline_input_tokens=native.get('baseline_input_tokens', 'NOT_RECOMPUTED'),
                   next_input_tokens=native.get('next_input_tokens', 'NOT_ATTEMPTED'),
                   read_plus_next_tokens=native.get('input_token_total_read_plus_next', 'NOT_ATTEMPTED'),
                   delta_vs_one_request=native.get('input_token_delta_vs_original_one_request', 'NOT_ATTEMPTED'),
                   old_source_spans_lost=json.dumps(native.get('old_source_spans_lost', native.get('lost_source_spans', 'UNKNOWN'))),
                   provider_inference_requests=result['provider_inference_requests'],
                   blocker=json.dumps(native.get('blocker') or result['probe'].get('blockers'), ensure_ascii=False))
        rows.append(row)
        print(json.dumps(dict(case=record['case'], status=native['status'], wall_seconds=elapsed)), flush=True)
        write(output / 'PROGRESS.json', rows)
    assert unchanged(), 'Read-only inputs changed during benchmark'
    with (output / 'BENCHMARK.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write(output / 'SUMMARY.json', dict(cases=len(rows), statuses=dict(Counter(r['native_status'] for r in rows)),
                                      read_only_input_digests_checked=len(inputs), source_unchanged=True,
                                      provider_inference_requests=sum(r['provider_inference_requests'] for r in rows),
                                      local_wall_seconds=sum(r['parent_wall_seconds'] for r in rows)))
    write(output / 'INPUT_HASHES.json', inputs)


if __name__ == '__main__':
    main()
