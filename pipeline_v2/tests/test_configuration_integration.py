"""Integration coverage for configured CM4 specs and fake Modal target lookup."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from pipeline_v2.configuration import ConfigurationError, load_configuration
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.agent_harness.contracts import Budget, TransportError
from pipeline_v2.experiments.cm4_modal_runtime import configured, native

ROOT = Path(__file__).resolve().parents[2]


class FakeMethod:
    def __init__(self, object_id):
        self.object_id = object_id

    def hydrate(self):
        return self


class FakeInstance:
    def __init__(self, app, cls, object_id):
        self.app, self.cls, self._method = app, cls, FakeMethod(object_id)

    def __getattr__(self, name):
        if name in ('generate', 'encode', 'score'):
            return self._method
        raise AttributeError(name)


class FakeModal:
    def __init__(self, snapshot, *, workspace=None, wrong_role=None):
        self.snapshot = snapshot
        self.workspace = workspace or snapshot['target']['workspace']
        self.wrong_role = wrong_role
        self.calls = []
        self.Workspace = self
        self.Function = self
        self.Cls = self
        self.environments = self

    def from_context(self):
        return self

    def hydrate(self):
        return type('WorkspaceInfo', (), {'name': self.workspace})()

    def from_name(self, app, cls_or_method, environment_name=None):
        self.calls.append((app, cls_or_method, environment_name))
        role = next(role for role, value in self.snapshot['target']['apps'].items()
                    if value['app'] == app)
        entry = self.snapshot['target']['apps'][role]
        assert environment_name == self.snapshot['target']['environment']
        if role == 'cpu':
            method_name = cls_or_method
            assert method_name == entry['method']
            function = FakeMethod('fu-wrong' if self.wrong_role == role
                                  else self.snapshot['target']['function_ids'][role])
            return type('CpuHandle', (), {method_name: function, 'hydrate': function.hydrate})()
        assert cls_or_method == entry['class']
        object_id = 'fu-wrong' if self.wrong_role == role else self.snapshot['target']['function_ids'][role]
        return lambda: FakeInstance(app, cls_or_method, object_id)


class ConfiguredExecutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'repo'
        for name in ('runtime', 'models', 'policies'):
            source = ROOT / 'pipeline_v2/configs' / name
            target = self.root / 'pipeline_v2/configs' / name
            import shutil
            shutil.copytree(source, target)
        self.env = self.root / 'pipeline_v2/.env'
        self.env.parent.mkdir(parents=True, exist_ok=True)
        self.env.write_text('COLIEE_AUTH_MODE=sdk_profile\nMODAL_PROFILE=test\n', encoding='utf-8')
        self.source = self.root / 'data/task1_train_files_2026/cases/TEST.txt'
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b'Local configured test source.')
        source_hash = hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.parent_spec = self.root / 'cache/parent.json'
        self.parent_spec.parent.mkdir(parents=True)
        self.parent_spec.write_text(json.dumps({
            'settings': {'query_id': 'old.txt', 'tokenizer_dir': 'old',
                         'budget': {}, 'embedding_budget': {},
                         'adaptive_config': {'search_limit': 3}},
            'options': {},
            'expected_sources': {'TEST.txt': source_hash},
            'expected_snapshot': {'collection': 'local-test'},
            'expected_structured_outputs_policy': {'backend': 'xgrammar'},
        }), encoding='utf-8')
        from pipeline_v2.experiments.cm4_modal_runtime.configured import DEPLOYMENT_SOURCES
        self.deployment_sources = {}
        for role, relative in DEPLOYMENT_SOURCES.items():
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(('fake deployment source ' + role).encode())
            self.deployment_sources[role] = hashlib.sha256(path.read_bytes()).hexdigest()
        parent_bytes = self.parent_spec.read_bytes()
        self.manifest = {'parent_spec': 'cache/parent.json',
                         'code': {DEPLOYMENT_SOURCES[role]: digest
                                  for role, digest in self.deployment_sources.items()},
                         'files': {'data/task1_train_files_2026/cases/TEST.txt': {'sha256': source_hash},
                                   'cache/parent.json': {'sha256': hashlib.sha256(parent_bytes).hexdigest(),
                                                         'bytes': len(parent_bytes)}}}
        self.configuration = load_configuration(self.root, env_file=self.env, environ={}).snapshot()
        # Lookup tests use witnessed synthetic IDs, independent of unbound deployment defaults.
        self.configuration['target']['function_ids'] = {role:'fu-fixture'+role for role in ('controller','embedding','reranker','cpu')}

    def receipts(self, snapshot, ids=None):
        target = snapshot['target']
        ids = ids or target['function_ids']
        return {role: {'workspace': target['workspace'], 'environment': target['environment'],
                       **target['apps'][role], 'function_id': ids[role],
                       'source_sha256': self.deployment_sources[role]}
                for role in ('controller', 'embedding', 'reranker', 'cpu')}

    def build(self, configuration=None, *, authorized=False, receipts=None):
        return configured.build_spec(self.root, self.manifest, 'c' * 64,
            self.root/'cache/job', configuration or self.configuration, 'TEST.txt',
            authorized=authorized, deployment_receipts=receipts)

    def test_configured_lookup_uses_selected_app_environment_and_pin_for_each_role(self):
        modal = FakeModal(self.configuration)
        target = configured.target_of(self.configuration)
        for role in ('controller', 'embedding', 'reranker', 'cpu'):
            method = configured.lookup(modal, target, role)
            self.assertEqual(method.object_id, self.configuration['target']['function_ids'][role])
        self.assertEqual(len(modal.calls), 4)
        self.assertTrue(all(call[2] == 'main' for call in modal.calls))


    def test_finalization_binds_previously_unresolved_function_ids(self):
        snapshot = deepcopy(self.configuration)
        snapshot['target']['function_ids'] = {role: None
            for role in ('controller', 'embedding', 'reranker', 'cpu')}
        ids = {role: 'fu-BOUND'+role for role in ('controller', 'embedding', 'reranker', 'cpu')}
        spec = self.build(snapshot, authorized=True, receipts=self.receipts(snapshot, ids))
        self.assertEqual(spec['configuration']['target']['function_ids'], ids)
        self.assertEqual(spec['options']['controller_function_id'], ids['controller'])
        self.assertTrue(spec['allow_provider_execution'])

    def test_lookup_rejects_wrong_workspace_and_wrong_deployed_object(self):
        with self.assertRaisesRegex(RuntimeError, 'workspace differs'):
            configured.lookup(FakeModal(self.configuration, workspace='wrong'),
                              configured.target_of(self.configuration), 'controller')
        with self.assertRaisesRegex(RuntimeError, 'function identity differs'):
            configured.lookup(FakeModal(self.configuration, wrong_role='reranker'),
                              configured.target_of(self.configuration), 'reranker')

    def test_alternate_target_and_environment_drive_all_provider_lookups(self):
        value = deepcopy(self.configuration)
        value['target']['workspace'] = 'workspace-b'
        value['target']['environment'] = 'staging-b'
        value['target']['function_ids'] = {role: 'fu-'+role+'B'
                                           for role in ('controller','embedding','reranker','cpu')}
        target = configured.target_of(value)
        modal = FakeModal(value)
        for role in ('controller', 'embedding', 'reranker', 'cpu'):
            configured.lookup(modal, target, role)
        self.assertTrue(all(call[2] == 'staging-b' for call in modal.calls))

    def test_spec_freezes_target_model_and_policy_when_alias_changes(self):
        spec = self.build()
        self.assertEqual(spec['version'], configured.VERSION)
        self.assertEqual(spec['configuration']['target']['workspace'], self.configuration['target']['workspace'])
        self.assertEqual(spec['controller_budget']['max_payload_tokens'], 8500)
        self.assertEqual(spec['controller_budget']['max_output_tokens'], 1024)
        self.assertEqual(spec['settings']['adaptive_config']['search_limit'], 50)
        alias = self.root/'pipeline_v2/configs/runtime/current.json'
        entry = json.loads(alias.read_text(encoding='utf-8'))
        entry['target']['workspace'] = 'workspace-b'
        entry['target']['environment'] = 'staging-b'
        alias.write_text(json.dumps(entry), encoding='utf-8')
        native.validate_native_spec(spec, self.manifest, self.root,
                                    self.root/'cache/job', allow_execution=False)
        self.assertEqual(spec['configuration']['target']['workspace'], self.configuration['target']['workspace'])


    def test_engine_prepare_uses_configured_input_and_output_caps(self):
        from pipeline_v2.experiments.context_manager_v2.tests import test_survey_read_fit
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            engine, _ = test_survey_read_fit.SurveyReadFitTests().make(directory)
            engine.harness.budget = Budget(100, 100, 100000, 4000, 512, None, 0)
            prepared = engine.prepare(admit=False)
            self.assertLessEqual(prepared['input_tokens'], 4000)
            self.assertEqual(prepared['payload']['max_output_tokens'], 512)
            self.assertEqual(engine.harness.budget.max_output_tokens, 512)

    def test_execution_requires_complete_deployment_binding_receipts(self):
        with self.assertRaisesRegex(ValueError, 'verified deployment bindings'):
            self.build(authorized=True)
        receipts = self.receipts(self.configuration)
        del receipts['cpu']
        with self.assertRaises(ConfigurationError):
            self.build(authorized=True, receipts=receipts)
        wrong_source = self.receipts(self.configuration)
        wrong_source['controller']['source_sha256'] = 'd' * 64
        with self.assertRaisesRegex(ConfigurationError, 'source pin mismatch'):
            self.build(authorized=True, receipts=wrong_source)
        bound = self.build(authorized=True, receipts=self.receipts(self.configuration))
        self.assertTrue(bound['allow_provider_execution'])
        native.validate_native_spec(bound, self.manifest, self.root,
                                    self.root/'cache/job', allow_execution=True)


    def test_controller_receipt_uses_admitted_model_profile_exactly(self):
        profile = deepcopy(self.configuration['models']['controller'])
        profile['model'] = 'Qwen/Qwen3.8-27B-FP8'
        profile['revision'] = 'b' * 40
        result = {'model': profile['model'], 'revision': profile['revision'],
                  'vllm_version': profile['vllm_version'], 'gpu': 'NVIDIA L40S',
                  'input_tokens': 20, 'output_tokens': 10, 'latency_seconds': 1.5,
                  'finish_reason': 'stop', 'text': '{"action":"ok"}'}
        reply = ModalQwenTransport._model_reply(result, 20, 10, {}, model_profile=profile)
        self.assertEqual(reply.action, result['text'])
        wrong = dict(result, revision='c' * 40)
        with self.assertRaisesRegex(TransportError, 'modal_runtime_mismatch'):
            ModalQwenTransport._model_reply(wrong, 20, 10, {}, model_profile=profile)

    def test_spec_tampering_query_or_source_is_rejected_before_execution(self):
        spec = self.build()
        altered = deepcopy(spec)
        altered['configuration']['target']['environment'] = 'staging-b'
        with self.assertRaisesRegex(ValueError, 'changed after preparation'):
            configured.validate_spec(altered, self.manifest, self.root,
                                     self.root/'cache/job')
        changed_source = self.root/'data/task1_train_files_2026/cases/TEST.txt'
        changed_source.write_bytes(b'Changed after preparation')
        with self.assertRaisesRegex(ValueError, 'query source differs'):
            self.build()


if __name__ == '__main__':
    unittest.main()
