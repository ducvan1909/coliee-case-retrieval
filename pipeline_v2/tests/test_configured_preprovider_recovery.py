"""Offline proof/claim tests for one fixed pre-provider configured successor."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import types
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.deployments.modal_cm4_runtime import configured_preprovider_recovery as service
from pipeline_v2.deployments.modal_cm4_runtime import configured_service
from pipeline_v2.experiments.cm4_modal_runtime import configured_recovery_operator as operator
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json

ROOT = Path(__file__).resolve().parents[2]
REVIEW = ROOT / 'pipeline_v2/reviews/cm4_qwen38_case_recovery_20261205'


class Owners:
    def __init__(self, values):
        self.values = deepcopy(values)
        self.puts = []
        self.pops = []

    def get(self, key):
        return deepcopy(self.values.get(key))

    def put(self, key, value, *, skip_if_exists):
        self.puts.append((key, deepcopy(value), skip_if_exists))
        if key in self.values:
            return False
        self.values[key] = deepcopy(value)
        return True

    def pop(self, key):
        self.pops.append(key)
        return self.values.pop(key, None)


class ConfiguredPreproviderRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.proof = read_json(REVIEW / 'PREDECESSOR.json')
        self.config = deepcopy(self.proof['source_launch'])
        self.config.update(version=service.VERSION, target_run_id=service.RUN,
                           manifest_sha256='e' * 64, predecessor_proof=deepcopy(self.proof))
        self.owners = Owners(self.proof['owners'])
        self.old_owners = deepcopy(self.owners.values)
        self.identity = {'input_id': 'in-successor', 'function_call_id': 'fc-successor',
                         'task_id': 'ta-successor1'}
        self.task_rows = {self.proof['task']['task_id']: deepcopy(self.proof['task'])}
        self.graph = deepcopy(self.proof['graph'])
        self.files = deepcopy(self.proof['files'])
        self.failure = deepcopy(self.proof['failure'])
        self.inspections = 0

    def task(self, ident):
        if ident in self.task_rows:
            return deepcopy(self.task_rows[ident])
        return {'task_id': ident, 'app_id': self.proof['task']['app_id'], 'finished_at': 0,
                'status': 'GENERIC_STATUS_UNSPECIFIED'}

    def inspect(self, config=None, owners=None, state_root=None):
        self.inspections += 1
        return service.inspect_predecessor(config or self.config, owners or self.owners,
            load_state=lambda: deepcopy(self.files), inspect_task=self.task,
            load_graph=lambda ident: deepcopy(self.graph), load_failure=lambda ident: deepcopy(self.failure))

    def claim(self, identity=None):
        return service.claim(self.owners, self.config, identity or self.identity,
                             predecessor_inspector=self.inspect, inspect_task=self.task)

    def test_actual_sealed_local_checkpoint_and_spec_prove_zero_provider_prefix(self):
        self.assertEqual(fingerprint(self.proof), service.PROOF_SHA)
        checked = operator.verify_local_proof(self.proof, REVIEW, ROOT)
        self.assertEqual(checked['status'], 'VERIFIED_LOCAL_ZERO_PROVIDER_PREFIX')
        self.assertEqual(checked['provider_calls'], 0)
        result = self.inspect()
        self.assertEqual(result['prior_controller_calls'], 0)
        self.assertTrue(result['owner_retained'])
        self.assertFalse(self.owners.puts)

    def test_validate_one_fixed_query_case_successor_without_caps_or_model_changes(self):
        result = service.validate_launch(self.config, 'e' * 64, service.RUN,
                                         self.config['configuration'])
        self.assertEqual(result, self.config)
        for key, value in [('target_run_id', 'another-run'), ('query_id', 'another.txt'),
                           ('max_new_controller_calls', 1110), ('manifest_sha256', 'f' * 64)]:
            changed = deepcopy(self.config)
            changed[key] = value
            with self.subTest(key=key), self.assertRaises((RuntimeError, ValueError)):
                service.validate_launch(changed, 'e' * 64, service.RUN, self.config['configuration'])
        changed = deepcopy(self.config)
        changed['configuration']['policy']['max_output_tokens'] = 512
        with self.assertRaises((RuntimeError, ValueError)):
            service.validate_launch(changed, 'e' * 64, service.RUN, changed['configuration'])

    def test_modified_claimed_zero_prefix_is_not_trusted(self):
        for key, value in [('provider_calls', 1), ('model_calls', 1), ('no_restart_edge', False)]:
            changed = deepcopy(self.config)
            changed['predecessor_proof'][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, 'proof differs'):
                service.validate_launch(changed, 'e' * 64, service.RUN, changed['configuration'])

    def test_changed_old_owner_or_grant_blocks_before_any_new_claim(self):
        for key in self.proof['owners']:
            previous = deepcopy(self.owners.values[key])
            self.owners.values[key] = {'unexpected': True}
            with self.subTest(key=key), self.assertRaisesRegex(RuntimeError, 'owner/grant changed'):
                self.claim()
            self.owners.values[key] = previous
        self.assertEqual(self.owners.puts, [])

    def test_old_task_active_or_graph_child_or_unknown_call_blocks(self):
        old_task = self.proof['task']['task_id']
        self.task_rows[old_task]['finished_at'] = 0
        with self.assertRaisesRegex(RuntimeError, 'terminal'):
            self.claim()
        self.task_rows[old_task] = deepcopy(self.proof['task'])
        self.graph[0]['children'] = [{'call_id': 'fc-provider'}]
        with self.assertRaisesRegex(RuntimeError, 'graph changed'):
            self.claim()
        self.graph = deepcopy(self.proof['graph'])
        self.failure = {'type': 'TimeoutError', 'message': 'not terminal'}
        with self.assertRaisesRegex(RuntimeError, 'terminal failure differs'):
            self.claim()
        self.assertEqual(self.owners.puts, [])

    def test_graph_may_fill_only_the_expected_predecessor_task_id(self):
        self.graph[0]['task_id'] = self.proof['task']['task_id']
        self.inspect()
        self.graph[0]['task_id'] = 'ta-unrelated'
        with self.assertRaisesRegex(RuntimeError, 'graph changed'):
            self.inspect()

    def test_unaccounted_restart_edge_or_new_state_file_blocks(self):
        old_key = next(k for k in self.proof['owners'] if k.startswith('configured-experiment:'))
        edge_key = old_key + ':restart-after:' + self.proof['task']['task_id']
        self.owners.values[edge_key] = {'task_id': 'ta-new-writer'}
        with self.assertRaisesRegex(RuntimeError, 'unaccounted predecessor takeover'):
            self.claim()
        del self.owners.values[edge_key]
        self.files['blobs/new-provider-admission'] = {'sha256': 'f' * 64, 'bytes': 10}
        with self.assertRaisesRegex(RuntimeError, 'checkpoint/state changed'):
            self.claim()
        self.assertEqual(self.owners.puts, [])

    def test_first_claim_keeps_every_old_owner_grant_and_unspent_allowance(self):
        grant, restarting = self.claim()
        self.assertFalse(restarting)
        self.assertEqual(self.inspections, 2)
        self.assertEqual(grant['key'], service.FENCE)
        self.assertEqual(grant['value']['owner'], self.proof['owners']['global-cpu-owner'])
        self.assertFalse(grant['value']['allowance_reset'])
        self.assertEqual(grant['value']['max_new_controller_calls'], 1109)
        self.assertEqual(set(self.owners.values) - set(self.old_owners), {service.FENCE})
        for key, value in self.old_owners.items():
            self.assertEqual(self.owners.values[key], value)
        self.assertEqual(self.owners.pops, [])

    def test_second_cpu_call_cannot_claim_a_second_allowance(self):
        self.claim()
        other = {**self.identity, 'function_call_id': 'fc-another', 'task_id': 'ta-another'}
        with self.assertRaisesRegex(RuntimeError, 'another invocation'):
            self.claim(other)
        self.assertEqual(self.owners.get(service.FENCE)['worker_restart']['function_call_id'], 'fc-successor')
        self.assertEqual(self.owners.pops, [])

    def test_same_call_terminal_task_takeover_keeps_grant_and_blocks_competing_live_writer(self):
        grant, _ = self.claim()
        self.task_rows['ta-successor1'] = {'task_id': 'ta-successor1',
            'app_id': self.proof['task']['app_id'], 'finished_at': 123.0,
            'status': 'GENERIC_STATUS_TERMINATED'}
        successor = {**self.identity, 'task_id': 'ta-successor2'}
        resumed, restarting = self.claim(successor)
        self.assertTrue(restarting)
        self.assertEqual(resumed, grant)
        competitor = {**self.identity, 'task_id': 'ta-successor3'}
        with self.assertRaisesRegex(RuntimeError, 'not verified terminal'):
            self.claim(competitor)
        self.assertEqual(self.owners.get(service.FENCE + ':restart-after:ta-successor1')['task_id'], 'ta-successor2')
        self.assertEqual(self.owners.get('global-cpu-owner'), self.old_owners['global-cpu-owner'])
        self.assertEqual(self.owners.pops, [])

    def test_postclaim_changed_owner_blocks_and_preserves_grant_for_inspection(self):
        def inspect(config, owners, state_root):
            self.inspect(config, owners, state_root)
            if self.inspections == 1:
                owners.values['global-cpu-owner'] = {'run_id': 'unrelated-active-run'}
        with self.assertRaisesRegex(RuntimeError, 'owner/grant changed'):
            service.claim(self.owners, self.config, self.identity,
                          predecessor_inspector=inspect, inspect_task=self.task)
        self.assertIn(service.FENCE, self.owners.values)
        self.assertEqual(self.owners.values['global-cpu-owner'], {'run_id': 'unrelated-active-run'})
        self.assertEqual(self.owners.pops, [])

    def test_only_known_successor_terminal_releases_matching_owner_not_old_grants(self):
        grant, _ = self.claim()
        unknown = {'status': 'unknown', 'safe_to_resume': False}
        configured_service.finalize_terminal(self.owners, grant, unknown, service.RUN)
        self.assertEqual(self.owners.pops, [])
        terminal = {'status': 'complete', 'safe_to_resume': False, 'prediction': []}
        configured_service.finalize_terminal(self.owners, grant, terminal, service.RUN)
        self.assertEqual(self.owners.pops, ['global-cpu-owner'])
        for key, value in self.old_owners.items():
            if key != 'global-cpu-owner':
                self.assertEqual(self.owners.values[key], value)
        self.assertEqual(self.owners.get(service.FENCE + ':terminal')['run_id'], service.RUN)

    def preflight_fixture(self, new_state=None):
        plan = {'predecessor_proof': {'path': (REVIEW / 'PREDECESSOR.json').relative_to(ROOT).as_posix()},
                'configuration': deepcopy(self.config['configuration']), 'environment': 'main'}
        def iterdir(prefix, recursive):
            self.assertTrue(recursive)
            if prefix == 'runs/' + service.RUN:
                return [] if new_state is None else new_state
            self.assertEqual(prefix, 'runs/' + service.OLD_RUN)
            return [types.SimpleNamespace(path=prefix + '/' + name,
                        type=types.SimpleNamespace(name='FILE')) for name in self.proof['files']]
        def read_file(name):
            prefix = 'runs/' + service.OLD_RUN + '/'
            self.assertTrue(name.startswith(prefix))
            return [(REVIEW / 'predecessor-state' / name[len(prefix):]).read_bytes()]
        volume = types.SimpleNamespace(iterdir=iterdir, read_file=read_file)
        modal = types.SimpleNamespace(exception=types.SimpleNamespace(NotFoundError=FileNotFoundError),
            Volume=types.SimpleNamespace(from_name=lambda *a, **k: types.SimpleNamespace(hydrate=lambda: volume)))
        return plan, modal

    def test_operator_preflight_verifies_remote_bytes_and_old_owner_without_writes(self):
        plan, modal = self.preflight_fixture()
        with patch.object(operator.base, 'client', return_value=modal), \
             patch.object(service.worker_restart, 'task_info', side_effect=self.task), \
             patch.object(service, '_graph', side_effect=lambda ident: deepcopy(self.graph)), \
             patch.object(service, '_failure', side_effect=lambda ident: deepcopy(self.failure)):
            result = operator._preflight(plan, ROOT, REVIEW)(self.owners)
        self.assertEqual(result['prior_controller_calls'], 0)
        self.assertEqual(self.owners.values, self.old_owners)
        self.assertEqual(self.owners.puts, [])

    def test_operator_preflight_blocks_admitted_successor_before_redeploy(self):
        plan, modal = self.preflight_fixture()
        for key in (service.FENCE, 'configured-operator:' + service.RUN):
            self.owners.values[key] = {'already': 'admitted'}
            with patch.object(operator.base, 'client', return_value=modal) as client, \
                 self.subTest(key=key), self.assertRaisesRegex(RuntimeError, 'already remotely admitted'):
                operator._preflight(plan, ROOT, REVIEW)(self.owners)
            client.assert_not_called()
            del self.owners.values[key]
        plan, modal = self.preflight_fixture(new_state=[types.SimpleNamespace(path='unexpected-new-checkpoint')])
        with patch.object(operator.base, 'client', return_value=modal), \
             self.assertRaisesRegex(RuntimeError, 'successor state already exists'):
            operator._preflight(plan, ROOT, REVIEW)(self.owners)
        self.assertEqual(self.owners.puts, [])

    def test_optional_preflight_rejection_precedes_cpu_deployment_admission_or_subprocess(self):
        with TemporaryDirectory(dir=ROOT / 'cache') as temp:
            out = Path(temp)
            with patch.object(operator.base, 'inspect_preparation', return_value={}), \
                 patch.object(operator.base, 'client', return_value=object()), \
                 patch.object(operator.base, '_owners', return_value=self.owners), \
                 patch.object(operator.base.subprocess, 'run') as deploy:
                def reject(owners):
                    self.assertIs(owners, self.owners)
                    raise RuntimeError('predecessor proof no longer matches')
                with self.assertRaisesRegex(RuntimeError, 'proof no longer matches'):
                    operator.base.deploy_cpu(out, ROOT, execute=True, preflight=reject)
            deploy.assert_not_called()
            self.assertFalse((out / 'execution/cpu-deployment-admission.json').exists())
            self.assertEqual(self.owners.values, self.old_owners)


if __name__ == '__main__':
    unittest.main()
