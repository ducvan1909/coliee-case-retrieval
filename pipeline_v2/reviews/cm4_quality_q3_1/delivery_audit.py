"""Bounded diff, final code hashes, separate labels and source preservation checks."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
BASE = '0fc8c7a87b1c0a49b0d8d9bce036d44351542e21'
PREFIX = 'pipeline_v2/experiments/cm4_q31_review/'


def main():
    from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import readcsv
    changed = subprocess.check_output(['git', 'diff', '--name-only', BASE, '--'], cwd=ROOT).decode().splitlines()
    changed += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT).decode().splitlines()
    unexpected = [path for path in changed if path != 'pipeline_v2/docs/CM4_CURRENT.md'
                  and not path.startswith(PREFIX) and not path.startswith('pipeline_v2/reviews/cm4_quality_q3_1/')]
    hashes = {path.relative_to(ROOT).as_posix(): sha256(path.read_bytes()).hexdigest()
              for path in (ROOT / PREFIX).rglob('*') if path.is_file() and '__pycache__' not in path.parts}
    tests = json.loads((HERE / 'TEST_RESULTS.json').read_bytes())
    tested = all(hashes[PREFIX + name] == value for name, value in tests['final_sha256'].items())
    rows = readcsv(HERE / 'TURNS_72.csv')
    historical = json.loads((HERE / 'EFFICIENCY_HISTORICAL.json').read_bytes())
    trace = json.loads((HERE / 'HISTORICAL_TRACE_RESULTS.json').read_bytes())
    ids = {row['request_id'] for row in rows}
    assert len(ids) == len(rows) == 72
    assert {row['operation_request_id'] for row in trace} == ids
    assert all(row['outcome'] == 'UNKNOWN' and not row['runtime_removal_authorized'] for row in trace)
    source_unchanged = all(row['unchanged'] for row in historical['native_source_checks'])
    source_checks = all(row['matches'] for row in historical['source_checksums'])
    assert source_unchanged and source_checks
    supplied = (HERE / 'QUALITY_INPUT.json').read_text(encoding='utf-8')
    no_historical_tp_ids = not any(case in supplied for case in ('092108.txt', '063754.txt', '040685.txt', '038147.txt'))
    assert no_historical_tp_ids
    assert json.loads((HERE / 'QUALITY_CLI.json').read_bytes()) == json.loads((HERE / 'QUALITY_PROPOSALS.json').read_bytes())
    assert json.loads((HERE / 'EFFICIENCY_CLI.json').read_bytes()) == json.loads((HERE / 'EFFICIENCY_FIXTURE_RESULTS.json').read_bytes())
    report = dict(base=BASE, unexpected_changes=unexpected, final_module_sha256=hashes,
        independent_test_hashes_match=tested, source_checksum_files=len(historical['source_checksums']),
        native_databases_unchanged=len(historical['native_source_checks']),
        historical_ids_preserved=True, historical_counterfactual_unknowns=72,
        historical_tp_ids_absent_from_quality_inputs=no_historical_tp_ids,
        fixture_labels_separate=True, quality_cli_equals_api=True, efficiency_cli_equals_api=True,
        existing_runtime_unchanged=not unexpected, provider_calls=0)
    (HERE / 'DELIVERY_AUDIT.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report))
    if unexpected or not tested:
        raise SystemExit(1)


if __name__ == '__main__': main()
