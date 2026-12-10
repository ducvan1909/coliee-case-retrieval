"""Opt-in full-pipeline paragraph context version and coordinator binding tests."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import configured, native, runtime, runtime_profile
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest
from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import save_baseline, load_baseline
from pipeline_v2.deployments.modal_cm4_runtime import configured_service as service
from pipeline_v2.tests.test_configuration_integration import ConfiguredExecutionTests, FakeModal
from pipeline_v2.tests.test_configured_cloud_gate import MemoryOwners, FakeCheckpoints, _null_context


class ParagraphContextConfiguredTests(unittest.TestCase):
    def setUp(self):
        self.fixture = ConfiguredExecutionTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.manifest = self.fixture.manifest
        self.cfg = self.fixture.configuration

    def build(self, version=configured.PARAGRAPH_CONTEXT_VERSION, work=None, authorized=False):
        return configured.build_spec(self.root, self.manifest, 'c'*64, work or self.root/'cache/job',
            self.cfg, 'TEST.txt', version=version, authorized=authorized,
            deployment_receipts=self.fixture.receipts(self.cfg) if authorized else None)

    def test_v4_is_explicit_and_retains_dual_source_query_contract(self):
        spec = self.build()
        self.assertEqual(configured.VERSION, 'cm4-configured-fresh-v3')
        self.assertEqual(spec['version'], 'cm4-configured-fresh-v4')
        for value in (spec['options'], spec['runtime_profile']):
            self.assertEqual(value['evidence_continuity_policy'], 'paragraph_context_v1')
            self.assertEqual(value['survey_batch_locality'], 'paragraph_v1')
            self.assertEqual(value['query_source_context_policy'], 'writer_source_v1')
            self.assertEqual(value['retrieval_policy'], runtime_profile.QUERY_POLICY)
            self.assertNotIn('source_need_decision_policy', value)
        self.assertEqual(spec['runtime_profile']['shortlist']['review_hit_limit'], 10)
        self.assertEqual(spec['runtime_profile']['shortlist']['rerank_pool_limit'], 50)
        self.assertFalse(spec['allow_provider_execution'])
        self.assertIs(native.validate_native_spec(spec, self.manifest, self.root, self.root/'cache/job'), spec)

    def test_all_historical_descriptors_and_default_keep_their_old_context(self):
        for version, context in ((configured.LEGACY_VERSION, None),
                (configured.SHARED_CONTEXT_VERSION, None), (configured.VERSION, 'paired_source_v1')):
            with self.subTest(version=version):
                spec = self.build(version)
                self.assertEqual(spec['options'].get('evidence_continuity_policy'), context)
                self.assertEqual(spec['runtime_profile'].get('evidence_continuity_policy'), context)
                self.assertNotIn('survey_batch_locality', spec['options'])
                self.assertNotIn('survey_batch_locality', spec['runtime_profile'])
                native.validate_native_spec(spec, self.manifest, self.root, self.root/'cache/job')
        self.assertEqual(self.fixture.build()['version'], configured.VERSION)
        self.assertEqual(runtime_profile.paragraph_context_descriptor()['version'], 'cm4-consolidated-runtime-v9')

    def test_context_locality_retrieval_policy_and_version_transplants_are_rejected(self):
        spec = self.build()
        for location in ('options', 'runtime_profile'):
            for key, value in (('evidence_continuity_policy', 'paired_source_v1'),
                    ('survey_batch_locality', 'legacy_v1'), ('query_source_context_policy', 'legacy'),
                    ('retrieval_policy', 'retrieval_query_grounded_source_v1')):
                bad = deepcopy(spec); bad[location][key] = value
                with self.subTest(location=location, key=key), self.assertRaises(ValueError):
                    native.validate_native_spec(bad, self.manifest, self.root, self.root/'cache/job')
        bad = deepcopy(spec); bad['version'] = configured.VERSION
        with self.assertRaises(ValueError):
            native.validate_native_spec(bad, self.manifest, self.root, self.root/'cache/job')

    def test_parent_options_cannot_sneak_context_or_semantic_policy_into_wrong_profile(self):
        parent_path = self.fixture.parent_spec
        original = json.loads(parent_path.read_bytes())
        def parent_with(options):
            value = deepcopy(original); value['options'].update(options)
            parent_path.write_text(json.dumps(value), encoding='utf-8')
            self.manifest['files'][self.manifest['parent_spec']] = {
                'sha256': digest(parent_path), 'bytes': parent_path.stat().st_size}
        parent_with({'survey_batch_locality': 'paragraph_v1'})
        for version in (configured.LEGACY_VERSION, configured.SHARED_CONTEXT_VERSION, configured.VERSION):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, 'require configured fresh v4'):
                self.build(version)
        parent_with({'source_need_decision_policy': 'source_need_decision_v1'})
        with self.assertRaisesRegex(ValueError, 'different source-need decision policy'):
            self.build()

    def test_restart_v4_relocates_only_paths_and_rejects_context_change(self):
        spec = self.build(); work = self.root/'restart'; work.mkdir()
        save_baseline(work, spec, {'requests': 0})
        relocated = deepcopy(spec)
        for name in ('data_root', 'workdir', 'job_dir'):
            relocated[name] = str(Path('relocated')/name)
        load_baseline(work, relocated)
        relocated['options']['survey_batch_locality'] = 'legacy_v1'
        with self.assertRaises(RuntimeError):
            load_baseline(work, relocated)

    def launch(self):
        return {'version': service.PARAGRAPH_CONTEXT_VERSION, 'configured_version': configured.PARAGRAPH_CONTEXT_VERSION,
            'manifest_sha256': 'c'*64, 'target_run_id': 'short-context-trial', 'configuration': self.cfg,
            'deployment_receipts': self.fixture.receipts(self.cfg), 'query_id': 'TEST.txt',
            'allow_provider_execution': True, 'max_new_controller_calls': self.cfg['policy']['controller_requests']}

    def test_launch_v2_requires_explicit_v4_and_v1_forbids_override(self):
        value = self.launch()
        self.assertEqual(service.validate_launch(value, 'c'*64, value['target_run_id'], self.cfg), value)
        self.assertEqual(service.launch_spec_version(value), configured.PARAGRAPH_CONTEXT_VERSION)
        for update in ({'configured_version': configured.VERSION}, {'version': service.VERSION}, {'unexpected': True}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                service.validate_launch({**value, **update}, 'c'*64, value['target_run_id'], self.cfg)
        legacy = {k:v for k,v in value.items() if k != 'configured_version'}; legacy['version'] = service.VERSION
        service.validate_launch(legacy, 'c'*64, legacy['target_run_id'], self.cfg)
        self.assertEqual(service.launch_spec_version(legacy), configured.VERSION)

    def test_coordinator_builds_v4_before_qdrant_or_any_provider(self):
        manifest_path = self.root/'cache/manifest.json'; manifest_path.write_text(json.dumps(self.manifest), encoding='utf-8')
        value = self.launch(); value['manifest_sha256'] = digest(manifest_path)
        inputs = self.root/'inputs'; (inputs/'specs').mkdir(parents=True)
        (inputs/'specs/launch.json').write_text(json.dumps(value), encoding='utf-8')
        fake_modal = SimpleNamespace(Workspace=FakeModal(self.cfg), Function=FakeModal(self.cfg), Cls=FakeModal(self.cfg))
        built = []
        def boundary(root, manifest, path, work, **kwargs):
            spec = runtime.read_json(path)
            built.append(spec)
            self.assertEqual(spec['version'], configured.PARAGRAPH_CONTEXT_VERSION)
            self.assertEqual(spec['options']['evidence_continuity_policy'], 'paragraph_context_v1')
            raise RuntimeError('verified native boundary reached')
        with patch.dict('sys.modules', {'modal':fake_modal,
                'pipeline_v2.deployments.modal_cm4_runtime.app':SimpleNamespace(check_scratch_space=lambda *a: None)}), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.bundle.extract_bundle', return_value=self.root), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.archive_reference.resolve_archive', return_value=self.root/'archive'), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints.DeltaCheckpoints', FakeCheckpoints), \
             patch('pipeline_v2.deployments.modal_cm4_runtime.qdrant_service.sidecar', side_effect=AssertionError('Qdrant must follow native gate')), \
             patch('pipeline_v2.experiments.cm4_modal_runtime.worker_restart.runtime_identity',
                   return_value={'input_id':'in-test','function_call_id':'fc-test','task_id':'ta-test'}), \
             patch.object(runtime, 'validate_configured_native_launch', side_effect=boundary):
            with self.assertRaisesRegex(RuntimeError, 'verified native boundary reached'):
                service.execute_configured(digest(manifest_path)[:24], value['target_run_id'], 'launch.json',
                    manifest_path=manifest_path, manifest=self.manifest, owners=MemoryOwners(), commit=lambda: None,
                    scratch_factory=lambda _:tempfile.TemporaryDirectory(), failure_factory=lambda *a:_null_context(),
                    deployed_snapshot=self.cfg, inputs_root=inputs, state_root=self.root/'state')
        self.assertEqual(len(built), 1)

    def test_v4_reaches_actual_native_subprocess_without_legacy_gates(self):
        work = self.root/'cache/subprocess'; work.mkdir()
        manifest = self.root/'cache/manifest.json'; manifest.write_text(json.dumps(self.manifest), encoding='utf-8')
        spec = self.build(work=work); spec['manifest_sha256'] = digest(manifest)
        path = work/'configured-spec.json'; path.write_text(json.dumps(spec), encoding='utf-8')
        child = self.root/'prepare_child.py'
        child.write_text(
            "import argparse,json,pathlib\n"
            "p=argparse.ArgumentParser();p.add_argument('--spec');p.add_argument('--spec-sha256');p.add_argument('--manifest');"
            "p.add_argument('--ipc');p.add_argument('--mode');p.add_argument('--max-new-controller-calls');a=p.parse_args();"
            "s=json.loads(pathlib.Path(a.spec).read_text());assert s['version']=='cm4-configured-fresh-v4';"
            "assert s['options']['survey_batch_locality']=='paragraph_v1';"
            "pathlib.Path(s['workdir'],'continuation-preflight.json').write_text(json.dumps({'status':'PASS_CLOUD_FRESH_CASE_PREFLIGHT','provider_calls':0}));"
            "pathlib.Path(a.ipc,'terminal-changes.json').write_text(json.dumps({'files':[],'databases':[],'stores':[],'writer_quiescent':True}))\n",
            encoding='utf-8')
        result = runtime.run_native(self.root, manifest, path, work, lambda *a, **k:None,
            mode='prepare', max_new_controller_calls=spec['controller_budget']['max_requests'], worker_entrypoint=child)
        self.assertEqual(result['status'], 'PASS_CLOUD_FRESH_CASE_PREFLIGHT')
        self.assertEqual(result['provider_calls'], 0)


if __name__ == '__main__':
    unittest.main()
