"""Offline behavior tests for the one fresh configured query case handoff."""
from contextlib import nullcontext
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import tempfile
import types
import unittest
from unittest.mock import Mock, patch

from pipeline_v2.configuration import load_configuration, validate_binding
from pipeline_v2.experiments.cm4_modal_runtime import configured, configured_operator as operator
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, write_once

ROOT = Path(__file__).resolve().parents[2]


class FakeOwners:
    def __init__(self, initial=None, *, put_result=True):
        self.values = dict(initial or {})
        self.put_result = put_result
        self.put_calls = []

    def get(self, key):
        return deepcopy(self.values.get(key))

    def put(self, key, value, *, skip_if_exists):
        self.put_calls.append((key, deepcopy(value), skip_if_exists))
        if key in self.values or not self.put_result:
            return False
        self.values[key] = deepcopy(value)
        return True


class ConfiguredOperatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / 'cache')
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.out = self.base / 'package'
        self.bundle = self.out / 'bundle'
        self.bundle.mkdir(parents=True)
        env = self.base / 'empty.env'
        env.write_text('', encoding='utf-8')
        self.cfg = load_configuration(ROOT, env_file=env, environ={
            'COLIEE_AUTH_MODE': 'sdk_profile', 'MODAL_PROFILE': 'ducvan122006'}
        )
        self.plan = self.make_plan()
        write_once(self.out / 'PREPARATION.json', self.plan)
        self.prepare_bound()

    def make_plan(self):
        snapshot = self.cfg.snapshot()
        expected_sources = configured.expected_deployment_sources({'code': {
            source: digest(ROOT / source) for source in configured.DEPLOYMENT_SOURCES.values()}})
        manifest = {'version': 'cm4-modal-bundle-v1', 'code': {
            source: expected_sources[role] for role, source in configured.DEPLOYMENT_SOURCES.items()}}
        manifest_path = self.bundle / 'manifest.json'
        manifest_path.write_text(json.dumps(manifest, sort_keys=True), encoding='utf-8')
        (self.bundle / 'base-manifest.json').write_text('{"base":true}', encoding='utf-8')
        (self.bundle / 'overlay.tar').write_bytes(b'overlay fixture')
        archive = self.base / 'base-bundle.tar'
        archive.write_bytes(b'account-specific base archive fixture')
        snapshot_path = self.base / 'deployment-snapshot.json'
        from pipeline_v2.configuration.deployment import freeze_deployment_snapshot
        frozen = freeze_deployment_snapshot(snapshot, self.base / 'snapshots')
        def item(path, remote_path):
            return {'path': path.relative_to(ROOT).as_posix(), 'sha256': digest(path),
                    'bytes': path.stat().st_size, 'remote_path': remote_path}
        bundle_id = digest(manifest_path)[:24]
        base_path = self.bundle / 'base-manifest.json'
        overlay_path = self.bundle / 'overlay.tar'
        pins_path = self.base / 'source-pin.txt'
        pins_path.write_text('frozen source fixture', encoding='utf-8')
        proof_path = self.base / 'proof-pin.txt'
        proof_path.write_text('frozen G1 proof fixture', encoding='utf-8')
        return {
            'version': operator.VERSION, 'profile': 'ducvan122006', 'workspace': 'ducvan122006',
            'environment': 'main', 'query_id': '053591.txt', 'run_id': 'cpu-qwen38-053591-current-20261205-01',
            'stage': 'configured-fresh', 'configured_version': configured.VERSION,
            'configuration': snapshot, 'configuration_sha256': sha256(__import__(
                'pipeline_v2.configuration.core', fromlist=['canonical']).canonical(snapshot)).hexdigest(),
            'deployment_snapshot': {'path': frozen.relative_to(ROOT).as_posix(), 'sha256': digest(frozen),
                                    'bytes': frozen.stat().st_size},
            'manifest': {'path': manifest_path.relative_to(ROOT).as_posix(), 'sha256': digest(manifest_path),
                         'bytes': manifest_path.stat().st_size},
            'bundle_id': bundle_id,
            'base_manifest': {'path': base_path.relative_to(ROOT).as_posix(), 'sha256': digest(base_path),
                              'bytes': base_path.stat().st_size},
            'source_pins': {pins_path.relative_to(ROOT).as_posix(): digest(pins_path)},
            'proof_pins': {proof_path.relative_to(ROOT).as_posix(): digest(proof_path)},
            'expected_deployment_sources': expected_sources,
            'existing_targets': {'controller': 'fu-controller', 'embedding': 'fu-embedding',
                                 'reranker': 'fu-reranker'},
            'upload_items': [item(archive, 'bundles/' + bundle_id + '/bundle.tar'),
                             item(manifest_path, 'bundles/' + bundle_id + '/manifest.json'),
                             item(base_path, 'bundles/' + bundle_id + '/base-manifest.json'),
                             item(overlay_path, 'bundles/' + bundle_id + '/overlay.tar')],
            'upload_bytes': sum(p.stat().st_size for p in (archive, manifest_path, base_path, overlay_path)),
            'budgets': configured.budgets(snapshot), 'fresh_from_before_survey': True,
            'historical_state_imported': False, 'allowance_reset': False, 'E1_paired_experiment': False,
            'quality_upgrade_claim': False, 'provider_execution_scope': 'one fresh query case, AG only',
            'deploy_roles': ['cpu'], 'automatic_retry': False, 'max_cpu_submissions': 1,
        }

    def prepare_bound(self, *, cpu_id='fu-cpu'):
        plan = deepcopy(self.plan)
        roles = ('controller', 'embedding', 'reranker', 'cpu')
        receipts = {}
        for role in roles:
            entry = plan['configuration']['target']['apps'][role]
            function_id = cpu_id if role == 'cpu' else plan['existing_targets'][role]
            receipts[role] = {'workspace': plan['workspace'], 'environment': plan['environment'], **entry,
                              'function_id': function_id,
                              'source_sha256': plan['expected_deployment_sources'][role]}
        validate_binding(plan['configuration'], receipts, expected_sources=plan['expected_deployment_sources'])
        launch = {'version': 'cm4-configured-launch-v1', 'manifest_sha256': plan['manifest']['sha256'],
                  'target_run_id': plan['run_id'], 'configuration': plan['configuration'],
                  'deployment_receipts': receipts, 'query_id': plan['query_id'],
                  'allow_provider_execution': True,
                  'max_new_controller_calls': plan['budgets']['controller']['max_requests']}
        launch_path = self.out / 'launch.json'
        launch_bytes = json.dumps(launch, sort_keys=True)
        plan['configuration']['target']['function_ids'] = {role: receipts[role]['function_id'] for role in roles}
        plan['execution_target'] = configured.target_of(plan['configuration'])
        launch_path.write_text(launch_bytes, encoding='utf-8')
        plan['launch_sha256'] = digest(launch_path)
        plan['config_relative'] = plan['run_id'] + '-' + plan['launch_sha256'][:16] + '.json'
        launch_item = {'path': launch_path.relative_to(ROOT).as_posix(), 'sha256': digest(launch_path),
                       'bytes': launch_path.stat().st_size, 'remote_path': 'specs/' + plan['config_relative']}
        plan['upload_items'].append(launch_item)
        plan['upload_bytes'] += launch_item['bytes']
        write_once(self.out / 'BOUND_PLAN.json', plan)
        self.bound = plan
        return plan

    def fake_modal(self, *, owners=None, method=None, workspace='ducvan122006', profile='ducvan122006',
                   remote=None, wait_result=None):
        owners = owners or FakeOwners()
        method = method or types.SimpleNamespace(object_id='fu-cpu', spawn=Mock(return_value=types.SimpleNamespace(object_id='fc-test1')))
        method.hydrate = Mock(return_value=method)
        instance = types.SimpleNamespace()
        instance.execute = method
        classes = {}
        for role, ident in [('controller', 'fu-controller'), ('embedding', 'fu-embedding'), ('reranker', 'fu-reranker')]:
            endpoint = types.SimpleNamespace(hydrate=lambda ident=ident: types.SimpleNamespace(object_id=ident))
            instance_role = types.SimpleNamespace(**{self.bound['configuration']['target']['apps'][role]['method']: endpoint})
            classes[role] = types.SimpleNamespace(__call__=lambda instance_role=instance_role: instance_role)
        # configured.lookup invokes Cls.from_name(... )(), so model it with a callable object.
        class EndpointFactory:
            def __init__(self, obj): self.obj = obj
            def __call__(self): return self.obj
        for role in classes:
            classes[role] = EndpointFactory(getattr(instance, self.bound['configuration']['target']['apps'][role]['method'], None)
                or types.SimpleNamespace(**{self.bound['configuration']['target']['apps'][role]['method']:
                    types.SimpleNamespace(hydrate=lambda role=role: types.SimpleNamespace(object_id={
                        'controller':'fu-controller','embedding':'fu-embedding','reranker':'fu-reranker'}[role]))}))
        owner_dict = owners
        volume = types.SimpleNamespace(hydrate=lambda: remote or types.SimpleNamespace(read_file=Mock(side_effect=FileNotFoundError),
            batch_upload=Mock(return_value=nullcontext(types.SimpleNamespace(put_file=Mock())))))
        fake = types.SimpleNamespace(
            Workspace=types.SimpleNamespace(from_context=lambda:types.SimpleNamespace(hydrate=lambda:types.SimpleNamespace(name=workspace))),
            environments=types.SimpleNamespace(Environment=types.SimpleNamespace(from_name=lambda name:types.SimpleNamespace(hydrate=lambda:types.SimpleNamespace(name=name)))),
            Function=types.SimpleNamespace(from_name=Mock(return_value=types.SimpleNamespace(hydrate=lambda:method))),
            Cls=types.SimpleNamespace(from_name=Mock(side_effect=lambda app,cls,environment_name: classes[next(
                role for role,entry in self.bound['configuration']['target']['apps'].items() if entry['app']==app)])),
            Dict=types.SimpleNamespace(from_name=Mock(return_value=types.SimpleNamespace(hydrate=lambda:owner_dict))),
            Volume=types.SimpleNamespace(from_name=Mock(return_value=volume)),
            FunctionCall=types.SimpleNamespace(from_id=Mock(return_value='saved-call')),
            exception=types.SimpleNamespace(NotFoundError=type('NotFoundError',(Exception,),{})),
        )
        fake.config_profile = profile
        return fake, owners, method

    def test_preparation_contract_is_fresh_current_qwen38_and_keeps_declared_allowances(self):
        plan = operator.inspect_preparation(self.out, ROOT)
        snapshot = plan['configuration']
        self.assertEqual((plan['query_id'], plan['stage'], plan['configured_version']),
                         ('053591.txt', 'configured-fresh', 'cm4-configured-fresh-v2'))
        self.assertEqual(snapshot['models']['controller']['model'], 'Qwen/Qwen3.8-27B-FP8')
        self.assertEqual([snapshot['policy'][k] for k in ('controller_requests','embedding_requests','reranker_requests')],
                         [1109, 46, 24])
        self.assertEqual(plan['budgets'], configured.budgets(snapshot))
        self.assertTrue(plan['fresh_from_before_survey'])
        self.assertFalse(plan['historical_state_imported'] or plan['allowance_reset'])
        self.assertEqual(plan['deploy_roles'], ['cpu'])
        base_item = plan['upload_items'][0]
        self.assertTrue(base_item['path'].endswith('base-bundle.tar'))
        self.assertTrue(base_item['remote_path'].startswith('bundles/' + plan['bundle_id'] + '/'))
        self.assertFalse(any('archive-reference.json' in item['remote_path'] for item in plan['upload_items']))

    def test_current_configured_v2_spec_activates_writer_source_context_without_provider(self):
        parent = ROOT / 'cache/cm4-modal-bundle-20261129-131326/manifest.json'
        manifest = json.loads(parent.read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory(dir=ROOT / 'cache') as temp:
            spec = configured.build_spec(ROOT, manifest, digest(parent), Path(temp), self.cfg, '053591.txt')
        self.assertEqual(spec['version'], 'cm4-configured-fresh-v2')
        self.assertEqual(spec['options']['query_source_context_policy'], 'writer_source_v1')
        self.assertEqual(spec['query_id'], '053591.txt')
        self.assertFalse(spec['allow_provider_execution'])

    def test_bound_plan_must_exactly_match_launch_targets_and_upload_scope(self):
        self.assertEqual(operator._bound(self.out, ROOT), self.bound)
        for mutation in ('cpu_function_id', 'config_relative', 'extra_upload'):
            changed = deepcopy(self.bound)
            if mutation == 'cpu_function_id':
                changed['configuration']['target']['function_ids']['cpu'] = 'fu-other'
            elif mutation == 'config_relative':
                changed['config_relative'] = 'different.json'
            else:
                changed['upload_items'].append(deepcopy(changed['upload_items'][0]))
            write = self.out / 'BOUND_PLAN.json'
            write.write_text(json.dumps(changed, sort_keys=True), encoding='utf-8')
            with self.subTest(mutation=mutation), self.assertRaises((RuntimeError, ValueError)):
                operator._bound(self.out, ROOT)
            write.write_text(json.dumps(self.bound, sort_keys=True), encoding='utf-8')

    def test_cpu_dry_run_only_targets_cpu_role(self):
        result = operator.deploy_cpu(self.out, ROOT, execute=False)
        self.assertEqual(result['roles'], ['cpu'])
        self.assertEqual(result['model_calls'], 0)
        self.assertIn('pipeline_v2.deployments.modal_cm4_runtime.app', result['argv'])
        self.assertNotIn('configured_controller', ' '.join(result['argv']))

    def test_profile_and_workspace_mismatch_fail_before_operator_calls(self):
        fake, _, _ = self.fake_modal(profile='wrong-profile')
        with patch.dict('sys.modules', {'modal': fake, 'modal.config': types.SimpleNamespace(_profile='wrong-profile')}):
            with self.assertRaises(RuntimeError):
                operator.client(self.bound)
        fake, _, _ = self.fake_modal(workspace='wrong-workspace')
        with patch.dict('sys.modules', {'modal': fake, 'modal.config': types.SimpleNamespace(_profile='ducvan122006')}):
            with self.assertRaises(RuntimeError):
                operator.client(self.bound)

    def test_successful_submit_uses_one_atomic_run_fence_and_never_resubmits(self):
        fake, owners, method = self.fake_modal()
        for i, item in enumerate(self.bound['upload_items']):
            write_once(operator._directory(self.out) / f'upload-{i:04d}.json',
                       {'item': item, 'status': 'VERIFIED_REMOTE_BYTES', 'provider_calls': 0})
        with patch.object(operator, 'client', return_value=fake):
            submitted = operator.submit(self.out, ROOT)
            admission = json.loads((operator._directory(self.out) / 'admission.json').read_text())
            fence = 'configured-operator:' + self.bound['run_id']
            self.assertEqual(owners.get(fence), operator._effect_fence(self.bound, admission))
            with self.assertRaises(RuntimeError):
                operator.submit(self.out, ROOT)
        self.assertEqual(submitted['call_id'], 'fc-test1')
        self.assertEqual(method.spawn.call_count, 1)
        self.assertEqual(len(owners.put_calls), 1)

    def test_lost_atomic_claim_race_never_spawns(self):
        fake, owners, method = self.fake_modal()
        owners.put_result = False
        for i, item in enumerate(self.bound['upload_items']):
            write_once(operator._directory(self.out) / f'upload-{i:04d}.json',
                       {'item': item, 'status': 'VERIFIED_REMOTE_BYTES', 'provider_calls': 0})
        with patch.object(operator, 'client', return_value=fake), self.assertRaises(RuntimeError):
            operator.submit(self.out, ROOT)
        self.assertTrue((operator._directory(self.out) / 'admission.json').is_file())
        self.assertFalse((operator._directory(self.out) / 'submission.json').exists())
        self.assertEqual(method.spawn.call_count, 0)
        self.assertEqual(len(owners.put_calls), 1)

    def test_existing_remote_run_fence_blocks_alternate_local_plan_with_same_run_id(self):
        fake, owners, method = self.fake_modal()
        prior = deepcopy(self.bound)
        fence_key = 'configured-operator:' + prior['run_id']
        owners.values[fence_key] = operator._effect_fence(prior,
            {**operator._admission(prior), 'claim_nonce':'d'*32})
        other_out = self.base / 'alternate-package'
        other_out.mkdir()
        old_out, old_bundle = self.out, self.bundle
        old_plan, old_bound = self.plan, self.bound
        try:
            self.out = other_out
            self.bundle = other_out / 'bundle'
            self.bundle.mkdir()
            alternate = self.make_plan()
            # Change a valid token policy while retaining the prior query run ID.
            alternate['configuration']['policy']['max_input_tokens'] -= 100
            from pipeline_v2.configuration.core import canonical
            alternate['configuration_sha256'] = sha256(canonical(alternate['configuration'])).hexdigest()
            alternate['budgets'] = configured.budgets(alternate['configuration'])
            from pipeline_v2.configuration.deployment import freeze_deployment_snapshot
            snapshot = freeze_deployment_snapshot(alternate['configuration'], self.base/'snapshots')
            alternate['deployment_snapshot'] = {'path':snapshot.relative_to(ROOT).as_posix(),
                'sha256':digest(snapshot),'bytes':snapshot.stat().st_size}
            self.plan = alternate
            write_once(self.out/'PREPARATION.json', alternate)
            self.prepare_bound()
            self.assertEqual(operator._bound(self.out, ROOT), self.bound)
            for i, item in enumerate(self.bound['upload_items']):
                write_once(operator._directory(self.out) / f'upload-{i:04d}.json',
                           {'item': item, 'status': 'VERIFIED_REMOTE_BYTES', 'provider_calls': 0})
            with patch.object(operator, 'client', return_value=fake), \
                 self.assertRaisesRegex(RuntimeError, 'remotely admitted'):
                operator.submit(self.out, ROOT)
            self.assertEqual(method.spawn.call_count, 0)
            self.assertEqual(len(owners.put_calls), 0)
            self.assertEqual(owners.values[fence_key]['claim_nonce'], 'd' * 32)
        finally:
            self.out, self.bundle, self.plan, self.bound = old_out, old_bundle, old_plan, old_bound

    def test_spawn_unknown_keeps_fence_and_admission_and_does_not_retry(self):
        fake, owners, method = self.fake_modal()
        method.spawn.side_effect = TimeoutError('simulated response lost after submit')
        for i, item in enumerate(self.bound['upload_items']):
            write_once(operator._directory(self.out) / f'upload-{i:04d}.json',
                       {'item': item, 'status': 'VERIFIED_REMOTE_BYTES', 'provider_calls': 0})
        with patch.object(operator, 'client', return_value=fake), self.assertRaises(TimeoutError):
            operator.submit(self.out, ROOT)
        with patch.object(operator, 'client', return_value=fake), self.assertRaises(RuntimeError):
            operator.submit(self.out, ROOT)
        self.assertEqual(method.spawn.call_count, 1)
        self.assertIsNotNone(owners.get('configured-operator:' + self.bound['run_id']))
        self.assertFalse((operator._directory(self.out) / 'submission.json').exists())

    def test_collect_after_source_drift_polls_saved_call_and_persists_valid_result(self):
        folder = operator._directory(self.out)
        admission = {**operator._admission(self.bound), 'claim_nonce': 'a' * 32}
        write_once(folder / 'admission.json', admission)
        submission = {'call_id':'fc-saved-123','admission_sha256':digest(folder/'admission.json'),
                      'bound_plan_sha256':digest(self.out/'BOUND_PLAN.json')}
        write_once(folder / 'submission.json', submission)
        item = next(iter(self.plan['source_pins']))
        path = ROOT / item
        original = path.read_bytes()
        try:
            path.write_bytes(original + b' drift')
            fence = 'configured-operator:' + self.bound['run_id']
            owners = FakeOwners({fence:operator._effect_fence(self.bound, admission)})
            fake, _, _ = self.fake_modal(owners=owners)
            raw = {'query_id':'053591.txt','status':'complete','prediction':[]}
            from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
            wait = Mock(return_value=raw)
            with patch.object(operator, 'client', return_value=fake), \
                 patch.object(ModalQwenTransport, '_wait_for_result', wait):
                result = operator.collect(self.out, ROOT)
                again = operator.collect(self.out, ROOT)
            self.assertEqual(result['result'], raw)
            self.assertEqual(result['receipt']['call_id'], 'fc-saved-123')
            self.assertEqual(again, result)
            self.assertEqual(wait.call_count, 1)
            self.assertEqual(fake.FunctionCall.from_id.call_count, 1)
        finally:
            path.write_bytes(original)

    def test_collect_wrong_query_response_is_saved_as_unexpected_same_call(self):
        folder = operator._directory(self.out)
        admission = {**operator._admission(self.bound), 'claim_nonce': 'b' * 32}
        write_once(folder / 'admission.json', admission)
        write_once(folder / 'submission.json', {'call_id':'fc-saved-456',
            'admission_sha256':digest(folder/'admission.json'),'bound_plan_sha256':digest(self.out/'BOUND_PLAN.json')})
        owners = FakeOwners({'configured-operator:' + self.bound['run_id']:operator._effect_fence(self.bound, admission)})
        fake, _, _ = self.fake_modal(owners=owners)
        from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
        wait = Mock(return_value={'query_id':'other.txt','status':'complete'})
        with patch.object(operator, 'client', return_value=fake), \
             patch.object(ModalQwenTransport, '_wait_for_result', wait), self.assertRaises(RuntimeError):
            operator.collect(self.out, ROOT)
        self.assertFalse((folder / 'result.json').exists())
        self.assertEqual(json.loads((folder / 'unexpected-result.json').read_text())['receipt']['call_id'], 'fc-saved-456')
        self.assertEqual(wait.call_count, 1)
        self.assertEqual(fake.FunctionCall.from_id.call_count, 1)

    def test_tampered_saved_result_is_rejected_against_returned_raw(self):
        folder = operator._directory(self.out)
        admission = {**operator._admission(self.bound), 'claim_nonce':'e'*32}
        write_once(folder/'admission.json', admission)
        write_once(folder/'submission.json', {'call_id':'fc-saved-789',
            'admission_sha256':digest(folder/'admission.json'),'bound_plan_sha256':digest(self.out/'BOUND_PLAN.json')})
        owners = FakeOwners({'configured-operator:'+self.bound['run_id']:operator._effect_fence(self.bound, admission)})
        fake, _, _ = self.fake_modal(owners=owners)
        from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
        wait = Mock(return_value={'query_id':'053591.txt','status':'complete','prediction':['candidate-case.txt']})
        with patch.object(operator, 'client', return_value=fake), \
             patch.object(ModalQwenTransport, '_wait_for_result', wait):
            operator.collect(self.out, ROOT)
        result_path = folder/'result.json'
        altered = json.loads(result_path.read_text())
        altered['result']['prediction'] = ['altered-candidate.txt']
        result_path.write_text(json.dumps(altered), encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError, 'differs from returned raw'):
            operator.collect(self.out, ROOT)
        self.assertEqual(wait.call_count, 1)
        self.assertEqual(fake.FunctionCall.from_id.call_count, 1)
        with patch.object(operator, 'client', return_value=fake), \
             patch.object(ModalQwenTransport, '_wait_for_result', wait), self.assertRaises(RuntimeError):
            operator.collect(self.out, ROOT)
        self.assertEqual(wait.call_count, 1)
        self.assertEqual(fake.FunctionCall.from_id.call_count, 1)

    def test_admitted_without_saved_call_is_unknown_and_run_will_not_resubmit(self):
        folder = operator._directory(self.out)
        write_once(folder / 'admission.json', {**operator._admission(self.bound), 'claim_nonce':'c'*32})
        with self.assertRaises(RuntimeError):
            operator.run(self.out, ROOT)

    def test_source_pin_drift_blocks_a_new_operation(self):
        name = next(iter(self.plan['source_pins']))
        source = ROOT / name
        original = source.read_bytes()
        try:
            source.write_bytes(original + b' changed')
            with self.assertRaises(RuntimeError):
                operator.inspect_preparation(self.out, ROOT, require_worktree=True)
        finally:
            source.write_bytes(original)

    def test_upload_rejects_changed_remote_bytes_without_overwriting(self):
        fake, owners, _ = self.fake_modal()
        wrong = types.SimpleNamespace(read_file=Mock(return_value=iter([b'not the frozen bytes'])),
                                      batch_upload=Mock())
        fake, _, _ = self.fake_modal(owners=owners, remote=wrong)
        with patch.object(operator, 'client', return_value=fake), self.assertRaises(RuntimeError):
            operator.upload(self.out, ROOT)
        wrong.batch_upload.assert_not_called()


if __name__ == '__main__':
    unittest.main()
