"""Regression checks against actual native claim gates; no SDK or RPC."""
from copy import deepcopy
from pathlib import Path
import unittest

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.deployments.modal_cm4_runtime import configured_service, configured_preprovider_recovery
from .retirement import grant_specs, validate_evidence
from . import retirement

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


class NativeRetirementTests(unittest.TestCase):
    def setUp(self):
        self.evidence = read_json(OUT / 'EVIDENCE.json')

    def test_original_native_terminal_gate_rejects_before_restart(self):
        key, _run, launch = grant_specs(self.evidence, ROOT)[0]
        owners = deepcopy(self.evidence['expected_owners'])
        owners.pop('global-cpu-owner')
        owners[key + ':terminal'] = {'run_id': launch['target_run_id'], 'result_sha256': '0' * 64}
        # No identity or remote inspector is needed: the actual native terminal
        # gate must reject before it reaches restart admission or model work.
        with self.assertRaisesRegex(RuntimeError, 'terminal'):
            configured_service.claim(owners, launch, None)

    def test_successor_actual_predecessor_proof_rejects_released_owner(self):
        _key, _run, launch = grant_specs(self.evidence, ROOT)[1]
        owners = deepcopy(self.evidence['expected_owners'])
        owners.pop('global-cpu-owner')
        identity = {'input_id': 'in-retirement-test', 'function_call_id': 'fc-retirement-test',
                    'task_id': 'ta-retirement-test'}
        # Use default production predecessor inspector, never a permissive stub.
        # It rejects owner proof before any TaskGetInfo or call lookup can occur.
        with self.assertRaisesRegex(RuntimeError, 'predecessor owner/grant changed: global-cpu-owner'):
            configured_preprovider_recovery.claim(owners, launch, identity)

    def test_last_usage_tamper_rejected(self):
        evidence = deepcopy(self.evidence)
        evidence['last_call']['known_usage']['input_tokens'] = 0
        with self.assertRaises(RuntimeError):
            validate_evidence(evidence, ROOT)

    def test_duplicate_cost_descriptor_rejected(self):
        evidence = deepcopy(self.evidence)
        evidence['cost_raw_descriptors'].append(deepcopy(evidence['cost_raw_descriptors'][0]))
        with self.assertRaises(RuntimeError):
            validate_evidence(evidence, ROOT)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.evidence = read_json(OUT / 'EVIDENCE.json')
        self.owners = deepcopy(self.evidence['expected_owners'])
        self.specs = grant_specs(self.evidence, ROOT)
        self.calls = {c['grant_key']: c['call_id'] for c in self.evidence['cpu_calls']}
        recovery_key, _run, launch = self.specs[1]
        self.owners[recovery_key] = {'owner': deepcopy(self.evidence['expected_owner']), 'allowance_reset': False,
            'worker_restart': {'initial_task_id': 'ta-test-recovery', 'function_call_id': self.calls[recovery_key],
                               'config_sha256': retirement.sha256(retirement.canonical(launch)).hexdigest()}}
        self.raw = read_json(ROOT / self.evidence['last_call']['raw_path'])
        self.active = False
        self.changed_raw = False
        self.changed_checkpoint = False
        test = self

        class Observer:
            def task(self, task):
                return {'task_id': task, 'finished_at': 0 if test.active else 1,
                        'status': 'GENERIC_STATUS_RUNNING' if test.active else 'GENERIC_STATUS_TERMINATED'}

            def graph(self, call):
                return [{'call_id': call, 'status': 'SUCCESS' if call == retirement.LAST_CALL else 'TERMINATED',
                         'children': []}]

            def result(self, call):
                raw = deepcopy(test.raw)
                if test.changed_raw:
                    raw['input_tokens'] = 0
                return raw

            def checkpoint(self):
                if test.changed_checkpoint:
                    raise RuntimeError('remote checkpoint head differs')
                return deepcopy(test.evidence['checkpoint'])

        self.observer = Observer()

    def assert_no_mutation_on_rejection(self, pattern):
        before = deepcopy(self.owners)
        with self.assertRaisesRegex(RuntimeError, pattern):
            retirement.retire(self.evidence, self.owners, self.observer, root=ROOT)
        self.assertEqual(self.owners, before)

    def test_actual_snapshot_accepts_terminal_tasks_and_bound_last_raw(self):
        proof = retirement.snapshot(self.evidence, self.owners, self.observer, ROOT)
        self.assertEqual(proof['last_raw'], self.raw)
        self.assertEqual(len(proof['cpu_graphs']), 2)

    def test_active_writer_rejected_before_any_mutation(self):
        self.active = True
        self.assert_no_mutation_on_rejection('writer task not terminal')

    def test_changed_paid_raw_rejected_before_any_mutation(self):
        self.changed_raw = True
        self.assert_no_mutation_on_rejection('last returned raw differs')

    def test_changed_head_rejected_before_any_mutation(self):
        self.changed_checkpoint = True
        self.assert_no_mutation_on_rejection('checkpoint head differs')


if __name__ == '__main__':
    unittest.main()
