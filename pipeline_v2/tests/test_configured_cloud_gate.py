"""Offline regressions for the configured query case coordinator gate."""
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import configured, runtime
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest
from pipeline_v2.tests.test_configuration_integration import ConfiguredExecutionTests, FakeModal


class MemoryOwners:
    def __init__(self):
        self.values = {}

    def get(self, key):
        return self.values.get(key)

    def put(self, key, value, skip_if_exists=False):
        if skip_if_exists and key in self.values:
            return False
        self.values[key] = value
        return True

    def pop(self, key):
        return self.values.pop(key, None)


class FakeCheckpoints:
    def __init__(self, *args, **kwargs):
        self.head = None

    def write(self, reason, **kwargs):
        self.head = {'reason': reason}

    def restore(self):
        raise AssertionError('fresh run must not restore checkpoint')


class ConfiguredCloudGateTests(unittest.TestCase):
    def setUp(self):
        self.fixture = ConfiguredExecutionTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        for name in ('temp', 'root', 'env', 'source', 'parent_spec', 'manifest',
                     'deployment_sources', 'configuration'):
            setattr(self, name, getattr(self.fixture, name))

    def receipts(self, snapshot, ids=None):
        return self.fixture.receipts(snapshot, ids)

    def build(self, configuration=None, *, authorized=False, receipts=None, version=configured.VERSION):
        return configured.build_spec(self.root, self.manifest, 'c' * 64,
            getattr(self, '_spec_workdir', self.root/'cache/job'), configuration or self.configuration, 'TEST.txt',
            authorized=authorized, deployment_receipts=receipts, version=version)

    def _write_spec(self, version=configured.VERSION, authorized=True):
        self._spec_workdir = self.root / ('cache/job-' + version.rsplit('-', 1)[-1])
        spec = self.build(version=version, authorized=authorized,
                          receipts=self.receipts(self.configuration) if authorized else None)
        path = self._spec_workdir / 'configured-spec.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(spec), encoding='utf-8')
        return path, spec

    def test_v1_and_v2_reach_real_run_native_subprocess_without_legacy_preflight(self):
        # The child only emits the normal prepare receipt. It cannot access providers.
        worker = self.root / 'prepare_child.py'
        worker.write_text(
            "import argparse,json,pathlib\n"
            "p=argparse.ArgumentParser(); p.add_argument('--spec'); p.add_argument('--spec-sha256'); "
            "p.add_argument('--manifest'); p.add_argument('--ipc'); p.add_argument('--mode'); "
            "p.add_argument('--max-new-controller-calls'); p.add_argument('--allow-materialization',action='store_true'); "
            "a=p.parse_args(); s=json.loads(pathlib.Path(a.spec).read_text()); "
            "pathlib.Path(s['workdir'],'continuation-preflight.json').write_text(" 
            "json.dumps({'status':'PASS_CLOUD_FRESH_CASE_PREFLIGHT','provider_calls':0})); "
            "pathlib.Path(a.ipc,'terminal-changes.json').write_text(json.dumps(" 
            "{'files':[],'databases':[],'stores':[],'writer_quiescent':True}))\n",
            encoding='utf-8')
        for version in (configured.LEGACY_VERSION, configured.VERSION):
            with self.subTest(version=version):
                spec_path, spec = self._write_spec(version)
                work = spec_path.parent
                events = []
                manifest_path = self._manifest_file()
                spec['manifest_sha256'] = digest(manifest_path)
                spec_path.write_text(json.dumps(spec), encoding='utf-8')
                result = runtime.run_native(self.root, manifest_path, spec_path, work,
                    lambda reason, **kwargs: events.append((reason, kwargs)), mode='prepare',
                    max_new_controller_calls=spec['controller_budget']['max_requests'], worker_entrypoint=worker)
                self.assertEqual(result['status'], 'PASS_CLOUD_FRESH_CASE_PREFLIGHT')
                self.assertEqual(result['provider_calls'], 0)
                self.assertTrue(any(reason == 'native_before_launch' for reason, _ in events))
                self.assertTrue((work/'continuation-preflight.json').is_file())

    def _manifest_file(self):
        path = self.root/'cache/manifest.json'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.manifest), encoding='utf-8')
        return path

    def test_configured_launch_validation_rejects_bad_hash_source_authorization_and_ceiling(self):
        manifest_path = self._manifest_file()
        for version in (configured.LEGACY_VERSION, configured.VERSION):
            with self.subTest(version=version):
                spec_path, spec = self._write_spec(version)
                # Use the actual manifest identity in this fixture.
                spec['manifest_sha256'] = digest(manifest_path)
                spec_path.write_text(json.dumps(spec), encoding='utf-8')
                runtime.validate_configured_native_launch(self.root, manifest_path, spec_path,
                    spec_path.parent, max_new_controller_calls=20)
                bad = dict(spec, manifest_sha256='0'*64)
                spec_path.write_text(json.dumps(bad), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'manifest identity'):
                    runtime.validate_configured_native_launch(self.root, manifest_path, spec_path,
                        spec_path.parent, max_new_controller_calls=20)
                bad = dict(spec, allow_provider_execution=False)
                spec_path.write_text(json.dumps(bad), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'not authorized'):
                    runtime.validate_configured_native_launch(self.root, manifest_path, spec_path,
                        spec_path.parent, max_new_controller_calls=20)
                spec_path.write_text(json.dumps(spec), encoding='utf-8')
                altered = dict(spec)
                altered['code'] = dict(spec['code'], **{'tampered.py': 'f'*64})
                spec_path.write_text(json.dumps(altered), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'changed after preparation'):
                    runtime.validate_configured_native_launch(self.root, manifest_path, spec_path,
                        spec_path.parent, max_new_controller_calls=20)
                spec_path.write_text(json.dumps(spec), encoding='utf-8')
                allowance = spec['controller_budget']['max_requests']
                with self.assertRaisesRegex(ValueError, 'exceeds the sealed controller allowance'):
                    runtime.validate_configured_native_launch(self.root, manifest_path, spec_path,
                        spec_path.parent, max_new_controller_calls=allowance + 1)

    def test_legacy_native_still_requires_legacy_preflight_gate(self):
        manifest_path = self._manifest_file()
        work = self.root/'cache/legacy-work'
        work.mkdir(parents=True)
        spec_path = work/'legacy.json'
        spec_path.write_text(json.dumps({'version':'cm4-cloud-native-v1', 'continuation':{}}), encoding='utf-8')
        launched = []
        with patch.object(runtime.subprocess, 'Popen', side_effect=lambda *a, **k: launched.append(a)):
            with self.assertRaises((FileNotFoundError, ValueError)):
                runtime.run_native(self.root, manifest_path, spec_path, work, lambda *a, **k: None,
                                   mode='prepare', worker_entrypoint=self.root/'prepare_child.py')
        self.assertEqual(launched, [])

    def test_claim_preserves_admitted_allowance_when_same_run_requests_more(self):
        from pipeline_v2.deployments.modal_cm4_runtime import configured_service
        owners = MemoryOwners()
        config = {'target_run_id':'same-run', 'manifest_sha256':'a'*64,
                  'configuration':self.configuration, 'max_new_controller_calls':17}
        identity = {'input_id':'in-test','function_call_id':'fc-test','task_id':'ta-test'}
        first, restarting = configured_service.claim(owners, config, identity)
        self.assertFalse(restarting)
        self.assertEqual(first['value']['max_new_controller_calls'], 17)
        self.assertFalse(first['value']['allowance_reset'])
        raised = dict(config, max_new_controller_calls=18)
        with self.assertRaisesRegex(RuntimeError, 'never reset its grant'):
            configured_service.claim(owners, raised, identity)
        self.assertEqual(owners.get(first['key'])['max_new_controller_calls'], 17)
        self.assertFalse(owners.get(first['key'])['allowance_reset'])

    def test_coordinator_validates_configured_launch_before_snapshot_or_qdrant(self):
        """Service-level configured gate rejects a changed worker spec pre-Qdrant."""
        from pipeline_v2.deployments.modal_cm4_runtime import configured_service
        manifest_path = self._manifest_file()
        inputs = self.root/'inputs'; (inputs/'specs').mkdir(parents=True)
        config = {'version': configured_service.VERSION, 'manifest_sha256': digest(manifest_path),
            'target_run_id':'run-test', 'configuration':self.configuration,
            'deployment_receipts':self.receipts(self.configuration), 'query_id':'TEST.txt',
            'allow_provider_execution':True,
            'max_new_controller_calls':self.configuration['policy']['controller_requests']}
        (inputs/'specs/launch.json').write_text(json.dumps(config), encoding='utf-8')
        called = []
        fake_modal = SimpleNamespace(**{
                'Workspace': FakeModal(self.configuration),
                'Function': FakeModal(self.configuration),
                'Cls': FakeModal(self.configuration)})
        fake_app = SimpleNamespace(check_scratch_space=lambda *a, **k: None)
        original_validate = configured.validate_spec
        changed = []
        def mutate_after_validate(spec, *args, **kwargs):
            result = original_validate(spec, *args, **kwargs)
            if not changed:
                spec['campaign']['known_input_tokens'] += 1
                changed.append(True)
            return result
        with patch.dict('sys.modules', {'modal': fake_modal,
                'pipeline_v2.deployments.modal_cm4_runtime.app': fake_app}), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.bundle.extract_bundle', side_effect=lambda *a: self.root), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.archive_reference.resolve_archive', return_value=self.root/'archive'), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints.DeltaCheckpoints', FakeCheckpoints), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.sidecar', side_effect=AssertionError('sidecar reached before configured gate')), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.restore_and_verify', side_effect=AssertionError('restore reached before configured gate')), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.worker_restart.runtime_identity',
                   return_value={'input_id':'in-test','function_call_id':'fc-test','task_id':'ta-test'}), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.configured.validate_spec', side_effect=mutate_after_validate):
            with self.assertRaisesRegex(ValueError, 'changed after preparation'):
                configured_service.execute_configured(digest(manifest_path)[:24], 'run-test', 'launch.json',
                    manifest_path=manifest_path, manifest=self.manifest, owners=MemoryOwners(), commit=lambda: None,
                    scratch_factory=lambda _: tempfile.TemporaryDirectory(), failure_factory=lambda *a: _null_context(),
                    deployed_snapshot=self.configuration, inputs_root=inputs, state_root=self.root/'state')
        self.assertEqual(called, [])

    def test_service_commits_first_snapshot_before_actual_native_prepare_subprocess(self):
        from pipeline_v2.deployments.modal_cm4_runtime import configured_service
        manifest_path = self._manifest_file()
        inputs = self.root/'inputs'; (inputs/'specs').mkdir(parents=True)
        config = {'version':configured_service.VERSION, 'manifest_sha256':digest(manifest_path),
            'target_run_id':'run-service', 'configuration':self.configuration,
            'deployment_receipts':self.receipts(self.configuration), 'query_id':'TEST.txt',
            'allow_provider_execution':True,
            'max_new_controller_calls':self.configuration['policy']['controller_requests']}
        (inputs/'specs/launch.json').write_text(json.dumps(config), encoding='utf-8')
        self.manifest['retrieval'] = {'collection':'test-collection', 'points':1}
        manifest_path.write_text(json.dumps(self.manifest), encoding='utf-8')
        config['manifest_sha256'] = digest(manifest_path)
        (inputs/'specs/launch.json').write_text(json.dumps(config), encoding='utf-8')
        worker = self.root/'prepare_child.py'
        worker.write_text(
            "import argparse,json,pathlib\n"
            "p=argparse.ArgumentParser(); p.add_argument('--spec'); p.add_argument('--spec-sha256'); "
            "p.add_argument('--manifest'); p.add_argument('--ipc'); p.add_argument('--mode'); "
            "p.add_argument('--max-new-controller-calls'); p.add_argument('--allow-materialization',action='store_true'); "
            "a=p.parse_args(); s=json.loads(pathlib.Path(a.spec).read_text()); "
            "pathlib.Path(s['workdir'],'continuation-preflight.json').write_text(" 
            "json.dumps({'status':'PASS_CLOUD_FRESH_CASE_PREFLIGHT','provider_calls':0})); "
            "pathlib.Path(a.ipc,'terminal-changes.json').write_text(json.dumps(" 
            "{'files':[],'databases':[],'stores':[],'writer_quiescent':True}))\n", encoding='utf-8')
        events = []
        launches = []
        refuse_discovery = [False]
        snapshot_path = self.root/'state/verified-snapshots'/digest(manifest_path)[:24]/'collection.snapshot'
        @contextmanager
        def sidecar(*args, **kwargs):
            events.append(('sidecar', kwargs.get('snapshot'), kwargs.get('resources')))
            yield
        def find_snapshot(*args, **kwargs):
            events.append('find')
            return None if refuse_discovery[0] or events.count('find') == 1 else {'path':snapshot_path}
        def save_snapshot(collection, path, *, resources):
            events.append(('save', resources))
            path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(b'fake qdrant snapshot')
            return {'sha256':hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes':path.stat().st_size}
        def verify_hit(*args, **kwargs):
            events.append(('verify_hit', kwargs['resources']))
        def actual_runtime(*args, **kwargs):
            kwargs['mode'] = 'prepare'
            kwargs['worker_entrypoint'] = worker
            launches.append(True)
            return actual_run_native(*args, **kwargs)
        actual_run_native = runtime.run_native
        fake_modal = SimpleNamespace(**{
            'Workspace':FakeModal(self.configuration), 'Function':FakeModal(self.configuration),
            'Cls':FakeModal(self.configuration)})
        fake_app = SimpleNamespace(check_scratch_space=lambda *a, **k: None)
        def identity(): return {'input_id':'in-test','function_call_id':'fc-test','task_id':'ta-test'}
        def commit(): events.append('commit')
        with patch.dict('sys.modules', {'modal':fake_modal,
                'pipeline_v2.deployments.modal_cm4_runtime.app':fake_app}), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.bundle.extract_bundle', side_effect=lambda *a: self.root), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.archive_reference.resolve_archive', return_value=self.root/'archive'), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints.DeltaCheckpoints', FakeCheckpoints), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.sidecar', side_effect=sidecar), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.restore_and_verify', side_effect=lambda *a, **k: {'status':'verified'}), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.save_snapshot', side_effect=save_snapshot), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.verify_snapshot_database', side_effect=verify_hit), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.snapshots.find_verified_snapshot', side_effect=find_snapshot), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.worker_restart.runtime_identity', side_effect=identity), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.runtime.run_native', side_effect=actual_runtime):
            result = configured_service.execute_configured(digest(manifest_path)[:24], 'run-service', 'launch.json',
                manifest_path=manifest_path, manifest=self.manifest, owners=MemoryOwners(), commit=commit,
                scratch_factory=lambda _:tempfile.TemporaryDirectory(), failure_factory=lambda *a:_null_context(),
                deployed_snapshot=self.configuration, inputs_root=inputs, state_root=self.root/'state')
            # A following configured run must use the newly discoverable snapshot
            # and pass the exact configured Qdrant resource profile through.
            config['target_run_id'] = 'run-service-hit'
            (inputs/'specs/launch.json').write_text(json.dumps(config), encoding='utf-8')
            hit_result = configured_service.execute_configured(digest(manifest_path)[:24], 'run-service-hit', 'launch.json',
                manifest_path=manifest_path, manifest=self.manifest, owners=MemoryOwners(), commit=commit,
                scratch_factory=lambda _:tempfile.TemporaryDirectory(), failure_factory=lambda *a:_null_context(),
                deployed_snapshot=self.configuration, inputs_root=inputs, state_root=self.root/'state')
            # If post-save rediscovery fails, preserve the snapshot artifact but do
            # not admit it to the worker or consume any provider allowance.
            launches_before = len(launches)
            refuse_discovery[0] = True
            config['target_run_id'] = 'run-service-undiscoverable'
            self.manifest['test_nonce'] = 'undiscoverable-snapshot-case'
            manifest_path.write_text(json.dumps(self.manifest), encoding='utf-8')
            config['manifest_sha256'] = digest(manifest_path)
            (inputs/'specs/launch.json').write_text(json.dumps(config), encoding='utf-8')
            with self.assertRaisesRegex(RuntimeError, 'not discoverable'):
                configured_service.execute_configured(digest(manifest_path)[:24],
                    'run-service-undiscoverable', 'launch.json', manifest_path=manifest_path,
                    manifest=self.manifest, owners=MemoryOwners(), commit=commit,
                    scratch_factory=lambda _:tempfile.TemporaryDirectory(),
                    failure_factory=lambda *a:_null_context(), deployed_snapshot=self.configuration,
                    inputs_root=inputs, state_root=self.root/'state')
            self.assertEqual(len(launches), launches_before)
        self.assertEqual(result['status'], 'PASS_CLOUD_FRESH_CASE_PREFLIGHT')
        self.assertEqual(hit_result['status'], 'PASS_CLOUD_FRESH_CASE_PREFLIGHT')
        self.assertEqual(events.count('find'), 5)
        self.assertIn('commit', events)
        self.assertLess(events.index('commit'), max(i for i, event in enumerate(events) if event == 'find'))
        self.assertTrue(any(isinstance(row, tuple) and row[0] == 'save' for row in events))
        self.assertTrue((snapshot_path.parent/'verified.json').is_file())
        self.assertEqual(sum(1 for row in events if isinstance(row, tuple) and row[0] == 'sidecar'
                             and row[1] is None), 2)
        self.assertTrue(any(isinstance(row, tuple) and row[0] == 'verify_hit' for row in events))
        expected_resources = self.configuration['resources']
        self.assertTrue(all(row[2] == expected_resources for row in events
                            if isinstance(row, tuple) and row[0] == 'sidecar'))


@contextmanager
def _null_context():
    yield


if __name__ == '__main__':
    unittest.main()
