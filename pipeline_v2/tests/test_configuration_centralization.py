"""Behavioral tests for offline runtime configuration and sealed bindings."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from pipeline_v2.configuration import (
    ConfigurationError, finalize, load_configuration, validate_binding, validate_snapshot,
)

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIRS = ('runtime', 'models', 'policies')


class ConfigurationCentralizationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'checkout'
        for name in CONFIG_DIRS:
            src = ROOT / 'pipeline_v2' / 'configs' / name
            dst = self.root / 'pipeline_v2' / 'configs' / name
            shutil.copytree(src, dst)
        self.env_file = self.root / 'pipeline_v2' / '.env'
        self.write_env('COLIEE_AUTH_MODE=sdk_profile\nMODAL_PROFILE=local-user\n')

    def write_env(self, text):
        self.env_file.parent.mkdir(parents=True, exist_ok=True)
        self.env_file.write_text(text, encoding='utf-8')

    def load(self, environ=None, *, env_file=None):
        return load_configuration(self.root, env_file=env_file or self.env_file,
                                  environ={} if environ is None else environ)

    def receipts(self, snapshot):
        target = snapshot['target']
        return {
            role: {
                'workspace': target['workspace'], 'environment': target['environment'],
                **target['apps'][role],
                'function_id': target['function_ids'][role] or 'fu-test'+role,
                'source_sha256': 'a' * 64,
            }
            for role in ('controller', 'embedding', 'reranker', 'cpu')
        }

    def test_sdk_profile_auth_discards_stale_process_tokens(self):
        cfg = self.load({'MODAL_TOKEN_ID': 'stale-id', 'MODAL_TOKEN_SECRET': 'stale-secret'})
        child = cfg.environment({'MODAL_TOKEN_ID': 'stale-id', 'MODAL_TOKEN_SECRET': 'stale-secret',
                                 'MODAL_PROFILE': 'stale-profile', 'KEEP': 'yes'})
        self.assertEqual(child['MODAL_PROFILE'], 'local-user')
        self.assertEqual(child['MODAL_ENVIRONMENT'], cfg.snapshot()['target']['environment'])
        self.assertNotIn('MODAL_TOKEN_ID', child)
        self.assertNotIn('MODAL_TOKEN_SECRET', child)
        self.assertEqual(child['KEEP'], 'yes')
        self.assertNotIn('local-user', json.dumps(cfg.provenance))

    def test_token_pair_must_come_wholly_from_one_source(self):
        self.write_env('COLIEE_AUTH_MODE=token_pair\nMODAL_TOKEN_ID=file-id\n')
        with self.assertRaisesRegex(ConfigurationError, 'one source'):
            self.load({'MODAL_TOKEN_SECRET': 'process-secret'})

    def test_complete_process_pair_overrides_complete_file_pair_without_leaking(self):
        self.write_env('COLIEE_AUTH_MODE=token_pair\nMODAL_TOKEN_ID=file-id\nMODAL_TOKEN_SECRET=file-secret\n')
        cfg = self.load({'MODAL_TOKEN_ID': 'process-id', 'MODAL_TOKEN_SECRET': 'process-secret'})
        child = cfg.environment({'MODAL_TOKEN_ID': 'stale-id', 'MODAL_TOKEN_SECRET': 'stale-secret'})
        self.assertEqual(child['MODAL_TOKEN_ID'], 'process-id')
        self.assertEqual(child['MODAL_TOKEN_SECRET'], 'process-secret')
        self.assertNotIn('process-secret', json.dumps(cfg.snapshot()))
        self.assertNotIn('process-secret', json.dumps(cfg.provenance))

    def test_unknown_keys_and_unknown_profile_fields_fail_closed(self):
        self.write_env('COLIEE_AUTH_MODE=sdk_profile\nMODAL_PROFILE=local-user\nMODEL_NAME=bad\n')
        with self.assertRaises(ConfigurationError):
            self.load()
        policy = self.root / 'pipeline_v2/configs/policies/cm4-current.json'
        value = json.loads(policy.read_text(encoding='utf-8'))
        value['surprise'] = True
        policy.write_text(json.dumps(value), encoding='utf-8')
        with self.assertRaises(ConfigurationError):
            self.load()

    def test_environment_conflict_and_non_loopback_qdrant_are_rejected(self):
        with self.assertRaisesRegex(ConfigurationError, 'conflicts'):
            self.load({'MODAL_ENVIRONMENT': 'another-environment'})
        with self.assertRaises(ConfigurationError):
            self.load({'COLIEE_QDRANT_URL': 'http://example.org:6333'})

    def test_policy_budget_cannot_exceed_model_context_or_output_contract(self):
        cfg = self.load().snapshot()
        cfg['policy']['max_input_tokens'] = cfg['models']['controller']['context_tokens']
        with self.assertRaises(ConfigurationError):
            validate_snapshot(cfg)
        cfg = self.load().snapshot()
        cfg['policy']['max_output_tokens'] = cfg['models']['controller']['output_tokens'] + 1
        with self.assertRaises(ConfigurationError):
            validate_snapshot(cfg)

    def test_public_snapshot_is_copy_and_fingerprint_tracks_effective_configuration(self):
        cfg = self.load()
        original_workspace = cfg.snapshot()['target']['workspace']
        first = cfg.snapshot()
        first['target']['workspace'] = 'mutated-copy'
        self.assertEqual(cfg.snapshot()['target']['workspace'], original_workspace)
        original = cfg.fingerprint
        self.assertEqual(original, self.load().fingerprint)
        changed = self.load({'COLIEE_VECTOR_WORKERS': '3'})
        self.assertNotEqual(original, changed.fingerprint)
        self.assertEqual(cfg.model_fingerprint, changed.model_fingerprint)
        self.assertEqual(cfg.policy_fingerprint, changed.policy_fingerprint)

    def test_snapshot_fingerprint_is_independent_of_checkout_location(self):
        cfg_a = self.load()
        relocated = Path(self.temp.name) / 'relocated-checkout'
        shutil.copytree(self.root, relocated)
        cfg_b = load_configuration(relocated, env_file=relocated / 'pipeline_v2/.env', environ={})
        self.assertEqual(cfg_a.fingerprint, cfg_b.fingerprint)
        self.assertEqual(cfg_a.deployment_fingerprint, cfg_b.deployment_fingerprint)

    def test_target_only_app_renames_keep_model_fingerprint_and_are_valid(self):
        base = self.load()
        entry_path = self.root/'pipeline_v2/configs/runtime/current.json'
        entry = json.loads(entry_path.read_text(encoding='utf-8'))
        entry['target']['apps']['controller']['app'] = 'controller-placement-b'
        entry['target']['apps']['embedding']['app'] = 'embedding-placement-b'
        entry['target']['apps']['reranker']['app'] = 'reranker-placement-b'
        entry_path.write_text(json.dumps(entry), encoding='utf-8')
        changed = self.load()
        self.assertEqual(base.model_fingerprint, changed.model_fingerprint)
        self.assertNotEqual(base.deployment_fingerprint, changed.deployment_fingerprint)

    def test_finalize_requires_all_verified_deployment_receipts(self):
        snapshot = self.load().snapshot()
        receipts = self.receipts(snapshot)
        partial = deepcopy(receipts)
        del partial['cpu']
        with self.assertRaises(ConfigurationError):
            validate_binding(snapshot, partial)
        bad = deepcopy(receipts)
        bad['controller']['workspace'] = 'wrong-workspace'
        with self.assertRaises(ConfigurationError):
            finalize(snapshot, bad)
        result = finalize(snapshot, receipts)
        self.assertFalse(result['allow_provider_execution'])
        self.assertEqual(result['configuration']['target']['function_ids'],
                         {role: receipt['function_id'] for role,receipt in receipts.items()})
        self.assertEqual(snapshot['target']['function_ids'], self.load().snapshot()['target']['function_ids'])


    def test_second_target_resolves_to_distinct_snapshot_and_validates_its_receipts(self):
        cfg_a = self.load()
        original_workspace = cfg_a.snapshot()['target']['workspace']
        entry_path = self.root / 'pipeline_v2/configs/runtime/current.json'
        entry = json.loads(entry_path.read_text(encoding='utf-8'))
        entry['target']['workspace'] = 'workspace-b'
        entry['target']['environment'] = 'test-b'
        entry['target']['function_ids'] = {
            'controller': 'fu-controllerB', 'embedding': 'fu-embeddingB',
            'reranker': 'fu-rerankerB', 'cpu': 'fu-cpuB',
        }
        entry_path.write_text(json.dumps(entry), encoding='utf-8')
        cfg_b = self.load()
        self.assertEqual(cfg_b.snapshot()['target']['workspace'], 'workspace-b')
        self.assertEqual(cfg_b.snapshot()['target']['environment'], 'test-b')
        self.assertNotEqual(cfg_a.fingerprint, cfg_b.fingerprint)
        self.assertEqual(finalize(cfg_b.snapshot(), self.receipts(cfg_b.snapshot()))['configuration']['target'],
                         cfg_b.snapshot()['target'])
        self.assertEqual(cfg_a.snapshot()['target']['workspace'], original_workspace)

    def test_local_resource_override_only_changes_overall_snapshot_identity(self):
        base = self.load()
        changed = self.load({'COLIEE_QDRANT_URL': 'http://127.0.0.1:6339',
                             'COLIEE_VECTOR_CACHE_MIB': '256', 'COLIEE_VECTOR_WORKERS': '4'})
        self.assertNotEqual(base.fingerprint, changed.fingerprint)
        self.assertEqual(base.model_fingerprint, changed.model_fingerprint)
        self.assertEqual(base.policy_fingerprint, changed.policy_fingerprint)
        self.assertEqual(base.deployment_fingerprint, changed.deployment_fingerprint)
        self.assertEqual(changed.snapshot()['resources']['qdrant_url'], 'http://127.0.0.1:6339')

    def test_qdrant_port_overrides_derive_url_and_reject_url_conflicts(self):
        changed = self.load({'COLIEE_QDRANT_HTTP_PORT':'6340',
                             'COLIEE_QDRANT_GRPC_PORT':'6341'})
        resources = changed.snapshot()['resources']
        self.assertEqual(resources['qdrant_url'], 'http://127.0.0.1:6340')
        self.assertEqual(resources['qdrant_grpc_port'], 6341)
        with self.assertRaisesRegex(ConfigurationError, 'conflicts'):
            self.load({'COLIEE_QDRANT_URL':'http://127.0.0.1:6333',
                       'COLIEE_QDRANT_HTTP_PORT':'6340'})
        with self.assertRaises(ConfigurationError):
            self.load({'COLIEE_QDRANT_HTTP_PORT':'6341',
                       'COLIEE_QDRANT_GRPC_PORT':'6341'})

    def test_nonpositive_or_noninteger_resource_overrides_fail_closed(self):
        for key, value in [('COLIEE_VECTOR_CACHE_MIB', '0'),
                           ('COLIEE_VECTOR_WORKERS', 'two'),
                           ('COLIEE_VECTOR_WORKERS', '-1')]:
            with self.subTest(key=key, value=value), self.assertRaises(ConfigurationError):
                self.load({key: value})

    def test_finalize_refuses_function_pin_drift(self):
        snapshot = self.load().snapshot()
        snapshot['target']['function_ids']['embedding'] = 'fu-witnessedEmbedding'
        receipts = self.receipts(snapshot)
        receipts['embedding']['function_id'] = 'fu-different'
        with self.assertRaisesRegex(ConfigurationError, 'pin mismatch'):
            finalize(snapshot, receipts)


if __name__ == '__main__':
    unittest.main()
