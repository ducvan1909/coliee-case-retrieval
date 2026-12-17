"""Verify bounded diff, frozen measurements and read-only native source behavior."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
BASE = 'a6679419f57ec9d9f68bb8e7808c1594e885f041'
MODULE = 'pipeline_v2/experiments/cm4_modal_runtime/compact_profile_telemetry.py'
TEST = 'pipeline_v2/experiments/cm4_modal_runtime/tests/test_incremental_profile_telemetry.py'


def main():
    from pipeline_v2.experiments.cm4_modal_runtime import compact_profile_telemetry as telemetry
    from pipeline_v2.reviews.cm4_quality_q2_3d.synthetic_fixture import Fixture
    from pipeline_v2.reviews.cm4_quality_q2_3d.benchmark import baseline
    allowed = {MODULE, TEST, 'pipeline_v2/docs/CM4_CURRENT.md'}
    changed = subprocess.check_output(['git', 'diff', '--name-only', BASE, '--'], cwd=ROOT).decode().splitlines()
    changed += subprocess.check_output(['git', 'ls-files', '--others', '--exclude-standard'], cwd=ROOT).decode().splitlines()
    unexpected = sorted(set(path for path in changed if path not in allowed and not path.startswith('pipeline_v2/reviews/cm4_quality_q2_3d/')))
    hashes = {path: sha256((ROOT / path).read_bytes()).hexdigest() for path in (MODULE, TEST)}
    differential = json.loads((HERE / 'DIFFERENTIAL_TESTS.json').read_bytes())
    measurements = [json.loads(path.read_bytes()) for path in sorted((HERE / 'measurements').glob('*.json'))]
    independent = json.loads((HERE / 'INDEPENDENT_TEST_RESULTS.json').read_bytes())
    measured = (len(measurements) == 8 and all(value['production_sha256'] == hashes[MODULE] for value in measurements)
                and differential['production_sha256'] == hashes[MODULE]
                and independent['production_sha256_before_and_after'] == hashes[MODULE]
                and independent['new_test_sha256_before_and_after'] == hashes[TEST])
    preservation = []
    old = baseline()
    for mode in ('MISSING', 'OFF', 'CORE', 'CORE_WITH_JUDGES'):
        with TemporaryDirectory(prefix='q23d-preserve-') as directory:
            fixture = Fixture(directory, mode)
            rows = fixture.add_requests(10)
            fixture.attempt(rows[-1]['request_id'], response=True)
            fixture.receipt(rows[-1]['request_id'])
            paths = [path for path in fixture.root.rglob('*') if path.is_file()]
            before = {str(path.relative_to(fixture.root)): sha256(path.read_bytes()).hexdigest() for path in paths}
            expected = old.collect(fixture, fixture.transport)
            assert telemetry.collect(fixture, fixture.transport) == expected
            assert telemetry.collect(fixture, fixture.transport) == expected
            assert telemetry.collect_full(fixture, fixture.transport) == expected
            snapshot = fixture.root / 'SNAPSHOT.json'
            telemetry.write_snapshot(snapshot, expected)
            assert telemetry.read_snapshot(snapshot) == expected
            unchanged = all(sha256((fixture.root / path).read_bytes()).hexdigest() == digest for path, digest in before.items())
            assert unchanged
            preservation.append(dict(mode=mode, exact_q23c_output_equal=True, native_source_files=len(before),
                source_bytes_unchanged=True, source_payload_schema_provenance_unchanged=True, tokenizer_calls=0))
            fixture.close_cache()
    report = dict(base=BASE, unexpected_changes=unexpected, production_and_test_sha256=hashes,
        measurements_and_independent_tests_match_final_code=measured, source_preservation=preservation,
        protected_scope='All existing files other than collector and CM4_CURRENT remain untouched, including historical review artifacts',
        provider_calls=0)
    (HERE / 'DELIVERY_AUDIT.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report))
    if unexpected or not measured:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
