"""Persist every source-oracle checkpoint from the seeded/adversarial suite."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))


def main():
    from pipeline_v2.agent_harness.contracts import fingerprint
    from pipeline_v2.experiments.cm4_modal_runtime.tests.test_incremental_profile_telemetry import IncrementalTelemetryTests
    source = ROOT / 'pipeline_v2/experiments/cm4_modal_runtime/compact_profile_telemetry.py'
    before = sha256(source.read_bytes()).hexdigest()
    original = IncrementalTelemetryTests.check
    checkpoints = []

    def checked(test, fixture):
        actual, metrics = original(test, fixture)  # asserts exact full object equality
        subtest = getattr(test, '_subtest', None)
        checkpoints.append(dict(number=len(checkpoints) + 1, test=test._testMethodName,
            parameters=dict(subtest.params) if subtest is not None else {},
            output_sha256=fingerprint(actual), full_oracle_equal=True,
            admitted_requests=actual['admitted_requests'], physical_attempt_records=actual['physical_attempt_records'],
            metrics=metrics))
        return actual, metrics

    with patch.object(IncrementalTelemetryTests, 'check', checked):
        result = unittest.TestResult()
        unittest.defaultTestLoader.loadTestsFromTestCase(IncrementalTelemetryTests).run(result)
    after = sha256(source.read_bytes()).hexdigest()
    evidence = dict(base='a6679419f57ec9d9f68bb8e7808c1594e885f041', production_sha256=before,
        code_unchanged=before == after, tests_run=result.testsRun,
        failures=[(str(test), trace) for test, trace in result.failures],
        errors=[(str(test), trace) for test, trace in result.errors],
        skipped=[(str(test), reason) for test, reason in result.skipped],
        seeds=[7, 41, 2026], requested_modes=['MISSING', 'OFF', 'CORE', 'CORE_WITH_JUDGES'],
        seeded_checkpoints=sum(item['test'] == 'test_seeded_differential_at_every_checkpoint' for item in checkpoints),
        checkpoint_count=len(checkpoints), checkpoints=checkpoints, provider_calls=0)
    (HERE / 'DIFFERENTIAL_TESTS.json').write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in evidence.items() if key != 'checkpoints'}))
    if not result.wasSuccessful() or before != after:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
