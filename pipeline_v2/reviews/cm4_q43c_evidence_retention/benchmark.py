"""Execute isolated A/B/C/D lanes; keep source text in ignored local output."""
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
from pipeline_v2.experiments.cm4_q43c_evidence_retention.core import run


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
        raise ValueError('Fresh output inside Q4.3c reports required')
    records = read(args.specs)
    inputs = read(args.specs.parent / 'INPUT_HASHES.json')
    assert len(records) == 26
    def unchanged():
        return all(sha256(Path(name).read_bytes()).hexdigest() == expected for name, expected in inputs.items())
    assert unchanged()
    output.mkdir(parents=True)
    rows = []
    for record in records:
        started, cpu = perf_counter(), process_time()
        result = run(read(Path(record['specification'])))
        elapsed, parent_cpu = perf_counter()-started, process_time()-cpu
        write(output / (record['key'] + '.json'), result)
        native = result['native']
        row = dict(case=record['case'], arm=record['arm'], native_status=native['status'],
                   original_input_tokens=native.get('baseline_input_tokens', 'NOT_RECOMPUTED'),
                   next_input_tokens=native.get('next_input_tokens', 'NOT_ATTEMPTED'),
                   total_read_plus_next_tokens=native.get('input_token_total_read_plus_next', 'NOT_ATTEMPTED'),
                   http_mock_calls=native.get('http_mock_calls', 0),
                   old_source_bytes_lost=native.get('old_source_bytes_lost', 'UNKNOWN'),
                   protected_evidence_status=native.get('protected_evidence_status', 'NOT_APPLICABLE'),
                   delivery=native.get('delivery', 'UNKNOWN'), cite_authority=native.get('cite_authority', 'UNKNOWN'),
                   parent_wall_seconds=elapsed, parent_cpu_excludes_child=parent_cpu,
                   child_wall_seconds=native.get('local_wall_seconds', 'UNKNOWN'),
                   child_cpu_seconds=native.get('local_cpu_seconds', 'UNKNOWN'),
                   child_rss_bytes=native.get('child_rss_bytes', 'UNKNOWN'),
                   child_peak_bytes=native.get('child_peak_working_set_bytes', 'UNKNOWN'),
                   provider_calls=result['provider_inference_requests'],
                   blocker=json.dumps(native.get('blocker') or result['probe'].get('blockers'), ensure_ascii=False))
        rows.append(row)
        print(json.dumps(dict(case=record['case'], arm=record['arm'], status=native['status'], wall_seconds=elapsed)), flush=True)
        write(output / 'PROGRESS.json', rows)
    assert unchanged()
    with (output / 'BENCHMARK.csv').open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write(output / 'SUMMARY.json', dict(rows=len(rows), cases=len({r['case'] for r in rows}),
                                      statuses=dict(Counter(r['native_status'] for r in rows)),
                                      source_unchanged=True, input_hashes_checked=len(inputs),
                                      provider_calls=0, final_matrix_wall_seconds=sum(r['parent_wall_seconds'] for r in rows)))
    write(output / 'INPUT_HASHES.json', inputs)


if __name__ == '__main__':
    main()
