"""Offline unit tests for merged cm4_local_runtime modules."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from pipeline_v2.agent_harness.contracts import WorkflowPaused
from pipeline_v2.experiments.cm4_local_runtime import (
    campaign,
    plan,
    provider_wait,
    runner,
    windows_io,
)
from pipeline_v2.experiments.cm4_modal_runtime import cache_bridge


ROOT = Path(__file__).resolve().parents[4]


class WindowsIoTests(unittest.TestCase):
    def test_probe_long_paths_creates_and_reads_over_260_chars(self):
        with TemporaryDirectory() as directory:
            report = windows_io.probe_long_paths(directory)
            self.assertTrue(report['passed'])
            self.assertGreater(report['probe_max_path_chars'], 260)
            # Logical path representation must remain clean (no \\?\ prefix leak)
            self.assertFalse(str(Path(directory)).startswith('\\\\?\\'))


class ProviderWaitAndRunnerHelpersTests(unittest.TestCase):
    def test_local_run_control_inherits_workflow_paused(self):
        exc = provider_wait.LocalRunControl('PAUSED', 'operator_pause_file')
        self.assertIsInstance(exc, WorkflowPaused)
        self.assertEqual(exc.status, 'PAUSED')
        self.assertEqual(exc.detail, 'operator_pause_file')

    def test_is_known_transient_upstream(self):
        known_exc = SimpleNamespace(unknown=False)
        unknown_exc = SimpleNamespace(unknown=True)
        for code in (429, 502, 503, 504):
            self.assertTrue(runner.is_known_transient_upstream({'status_code': code, 'body': ''}, known_exc))
            self.assertFalse(runner.is_known_transient_upstream({'status_code': code, 'body': ''}, unknown_exc))
        # HTTP 200 with embedded transient 502 choice error
        raw_200_502 = {
            'status_code': 200,
            'body': json.dumps({'choices': [{'finish_reason': 'error', 'error': {'code': 502, 'message': 'bad gateway'}}]}),
        }
        self.assertTrue(runner.is_known_transient_upstream(raw_200_502, known_exc))
        # HTTP 200 with 400 grammar error is NOT transient
        raw_200_400 = {
            'status_code': 200,
            'body': json.dumps({'error': {'code': 400, 'message': 'bad schema'}}),
        }
        self.assertFalse(runner.is_known_transient_upstream(raw_200_400, known_exc))

    def test_disable_qdrant_keepalive_sets_connection_close(self):
        headers = {'Keep-Alive': 'timeout=5'}
        fake_session = SimpleNamespace(db=SimpleNamespace(session=SimpleNamespace(headers=headers)))
        fake_cache = SimpleNamespace(_resources=lambda: (fake_session, {'ok': True}))
        runner.disable_qdrant_keepalive(fake_cache)
        sess, sources = fake_cache._resources()
        self.assertEqual(sess.db.session.headers['Connection'], 'close')
        self.assertEqual(sources, {'ok': True})


class LocalPlanAndCacheBridgeTests(unittest.TestCase):
    def test_all_four_local_entry_configs_validate(self):
        for rel, expected_schema in (
            (plan.ENTRY, 'cm4-local-runtime-entry-v1'),
            (plan.INTEGRITY_ENTRY, 'cm4-local-runtime-entry-v2'),
            (plan.FULL_CASE_ENTRY, 'cm4-local-runtime-entry-v3'),
            (plan.RECOVERY_ENTRY, 'cm4-local-runtime-entry-v4'),
        ):
            loaded = plan._entry(ROOT, rel)
            self.assertEqual(loaded['schema_version'], expected_schema)
            self.assertEqual(loaded['operational_limits'], 'unlimited')

    def test_standalone_fresh_bindings_works_without_gw3_cache(self):
        from hashlib import sha256
        from unittest.mock import patch
        with TemporaryDirectory() as directory:
            tmp = Path(directory)
            full_dir = tmp / 'pipeline_v2/artifacts/m3_full_test'
            full_dir.mkdir(parents=True)
            embedding_pins = {}
            embedding_files = {}
            for name in ('pipeline_v2/deployments/modal_opt_v2/engine.py',
                         'pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py'):
                path = tmp / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b'PINNED_EMBEDDING = 1\n')
                pin = sha256(path.read_bytes()).hexdigest()
                embedding_pins[name] = pin
                embedding_files[name] = {'sha256': pin, 'bytes': path.stat().st_size}
            full_manifest = {'profile': {'embedding': {'model': 'Qwen/Qwen3-Embedding-4B'}},
                             'implementation': embedding_pins}
            full_bytes = json.dumps(full_manifest).encode('utf-8')
            (full_dir / 'manifest.json').write_bytes(full_bytes)
            full_sha = sha256(full_bytes).hexdigest()

            dummy_code = tmp / 'pipeline_v2/dummy.py'
            dummy_code.parent.mkdir(parents=True, exist_ok=True)
            dummy_bytes = b'X = 1\n'
            dummy_code.write_bytes(dummy_bytes)
            dummy_sha = sha256(dummy_bytes).hexdigest()

            manifest = {
                'code': {'pipeline_v2/dummy.py': dummy_sha},
                'files': {'pipeline_v2/dummy.py': {'sha256': dummy_sha}, **embedding_files},
                'retrieval': {
                    'full_run': 'pipeline_v2/artifacts/m3_full_test',
                    'expected_snapshot': {
                        'collection': 'coliee_m3_full_test',
                        'full_manifest_sha256': full_sha,
                    },
                },
            }
            target = {'function_ids': {'embedding': 'fu-emb123', 'reranker': 'fu-rer456'}}
            with patch('pipeline_v2.experiments.cm4_modal_runtime.source_closure.source_closure',
                       return_value={'pipeline_v2/dummy.py'}):
                bindings = cache_bridge.standalone_fresh_bindings(tmp, manifest, execution_target=target)
            self.assertEqual(bindings['code_key_kind'], cache_bridge.FRESH_CODE_KEY_KIND)
            self.assertEqual(bindings['snapshot']['collection'], 'coliee_m3_full_test')
            self.assertEqual(bindings['embedding']['function_id'], 'fu-emb123')
            self.assertEqual(bindings['embedding']['implementation'], embedding_pins)
            self.assertEqual(bindings['reranker']['function_id'], 'fu-rer456')


class CampaignClassificationTests(unittest.TestCase):
    def test_summarize_case_complete_accepted_partial_and_incomplete(self):
        row = {'query_id': '024310.txt'}
        self.assertEqual(campaign.summarize_case(row, None)['status'], 'NOT_TERMINAL')

        complete_res = {
            'state': {'workflow_complete': True, 'stop_reason': 'complete', 'survey_scope': 'full', 'final': {'stop_reason': 'complete'}},
        }
        self.assertEqual(campaign.summarize_case(row, complete_res)['status'], 'COMPLETE')

        deferred_res = {
            'state': {
                'workflow_complete': False,
                'stop_reason': 'partial',
                'survey_scope': 'full',
                'final': {'stop_reason': 'partial', 'review_status': 'partial_deferred_searches', 'fallback': False},
            },
        }
        summary = campaign.summarize_case(row, deferred_res)
        self.assertEqual(summary['status'], 'ACCEPTED_PARTIAL')
        self.assertEqual(summary['accepted_outcome'], 'explicit_deferred_searches')

        generic_partial_res = {
            'state': {
                'workflow_complete': False,
                'stop_reason': 'partial',
                'survey_scope': 'partial',
                'final': {'stop_reason': 'partial', 'review_status': 'partial_source_survey', 'fallback': False},
            },
        }
        self.assertEqual(campaign.summarize_case(row, generic_partial_res)['status'], 'INCOMPLETE')

    def test_locked_ten_constant_preserved(self):
        self.assertEqual(len(campaign.LOCKED_TEN), 10)
        self.assertEqual(campaign.LOCKED_TEN[0], '024310.txt')
        self.assertEqual(campaign.LOCKED_TEN[-1], '028159.txt')


if __name__ == '__main__':
    unittest.main()
