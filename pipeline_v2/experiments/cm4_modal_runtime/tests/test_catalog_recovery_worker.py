"""Actual paid v5 prefix/cache continuation with isolated child state, no RPC."""
from copy import deepcopy
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase, main, SkipTest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import ModelReply
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_modal_runtime import catalog_recovery as core, worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.context_manager_v2 import live
from .test_fresh_case_worker import current_manifest
from .test_recovery_worker import frozen_local_plan


ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / 'pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204/restored'
SOURCE_MANIFEST = ROOT / 'cache/cm4-prepared/aaaa19f21739d97f77e3511c-0e894fff2ea9/bundle/manifest.json'


class CatalogRecoveryWorkerTests(TestCase):
    @classmethod
    def setUpClass(cls):
        if not (SOURCE / 'work/native/session/events.sqlite3').is_file():
            raise SkipTest('Requires exact read-only paid v5 checkpoint export')
        # The worker verifies imported solver modules originate in this root.
        # Keep the real pinned source root and isolate all mutable paid state in
        # each child workdir; the source checkpoint has no M3 runtime files.
        cls.root = ROOT
        cls.manifest = current_manifest()
        proof = core.inspect_source(cls.root, SOURCE / 'work', SOURCE / 'm3_runtime', SOURCE_MANIFEST)
        cls.part = {'contract': proof['contract'], 'source_work': str(SOURCE / 'work'),
                    'source_m3': str(SOURCE / 'm3_runtime'), 'source_manifest_path': str(SOURCE_MANIFEST)}
        cls.source_events = deepcopy(proof['events'])
        if cls.part['contract']['source_m3_files']:
            raise AssertionError('Fixture must not import paid state into the shared M3 directory')

    def setUp(self):
        for name in ('connect', 'connect_ex'):
            patcher = patch.object(socket.socket, name, side_effect=AssertionError('No network/provider'))
            patcher.start()
            self.addCleanup(patcher.stop)

    def execute(self, directory, *, run_loop=None, prepare=False, restart=False, checkpoint_hook=None):
        directory = Path(directory)
        manifest_path = directory / 'manifest.json'
        if not manifest_path.exists():
            write_once(manifest_path, self.manifest)
        work = directory / 'work'
        work.mkdir(exist_ok=True)
        spec = core.make_spec(self.root, manifest_path, work, self.part, authorized=not prepare)
        original_sparse, original_sources = live.SparseSession, live.SourceToolsSession
        checkpoints = []
        def checkpoint(value):
            checkpoints.append(value)
            if checkpoint_hook:
                checkpoint_hook(value)
        with (patch('pipeline_v2.sparse_bm25.index.load_plan', side_effect=frozen_local_plan),
              patch.object(live, 'SparseSession', side_effect=lambda _: original_sparse(ROOT)),
              patch.object(live, 'SourceToolsSession', side_effect=lambda _, **kw: original_sources(ROOT, **kw)),
              patch.object(live, 'run_loop', side_effect=run_loop or AssertionError('Prepare cannot call loop'))):
            result = worker.execute(spec, self.root, work, checkpoint, manifest=self.manifest,
                mode='prepare' if prepare else 'run', max_new_controller_calls=1080,
                allow_materialization=not prepare, restart_worker=restart)
        return result, work, spec, checkpoints

    def test_actual_prepare_preserves_29_receipts_and_21_paid_cache_items(self):
        with TemporaryDirectory(dir=self.root / 'cache') as directory:
            result, work, spec, checkpoints = self.execute(directory, prepare=True)
            self.assertEqual(result['status'], 'PASS_CATALOG_RECOVERY_ACTUAL_PREFIX')
            self.assertEqual(result['provider_calls'], 0)
            self.assertEqual(result['usage']['requests'], 29)
            self.assertEqual(result['usage']['actions'], 29)
            self.assertEqual(result['cache']['ready_items'], 21)
            self.assertEqual(result['cache']['current_missing_items'], 0)
            self.assertEqual(result['cache']['blocked_items'], 0)
            self.assertEqual(result['cache']['components'], self.part['contract']['source_helper_usage'])
            self.assertTrue(result['inherited_parent_state'])
            self.assertTrue(result['old_cache_live_consumer_enabled'])
            self.assertFalse(result['fresh_case_restart'])
            rows = Ledger(work / 'native/session').read()
            self.assertEqual(rows[1:], self.source_events[1:])
            self.assertEqual(len(list((work / 'waves').glob('*/plan.json'))),
                             len(self.part['contract']['source_waves']))
            self.assertEqual(sum(len(storage.read(path)['items'])
                for path in (work / 'waves').glob('*/plan.json')), 21)
            self.assertIn('catalog_recovery_original_baseline_before_provider', checkpoints)
            self.assertEqual(len(list((work / 'effects').glob('*/attempt.json'))), 29)

    def test_actual_cache_hit_is_zero_new_helper_work_and_cost_is_counted_once(self):
        captured = {}
        def loop(engine, transport, trace, **kwargs):
            self.assertEqual(engine.state().usage()['requests'], 29)
            self.assertFalse(kwargs['boundary_complete'](engine))
            prepared = engine.prepare(admit=False)
            branch = next(row for row in prepared['manifest']['schema']['anyOf']
                if row['properties']['action']['const'] == 'search_cases_by_issue')
            ref = branch['properties']['args']['properties']['source_need_ref']['enum'][0]
            action = {'action': 'search_cases_by_issue', 'args': {'source_need_ref': ref}}
            admitted = engine.prepare()
            # This is an explicit synthetic receipt, never a provider result.
            # Missing telemetry would correctly stop live budget enforcement
            # before the action whose cache publication is under test.
            engine.reply(admitted['request_id'], action,
                telemetry=ModelReply(action, input_tokens=admitted['input_tokens'],
                                     output_tokens=0, latency_ms=0),
                transport_metadata={'offline_fixture': True})
            engine.execute_pending()
            captured['usage'] = engine.state().usage()
            engine.stop('offline_cache_recovery_fixture', status='budget')
        with TemporaryDirectory(dir=self.root / 'cache') as directory:
            result, work, spec, checkpoints = self.execute(directory, run_loop=loop)
            self.assertIsNone(result['error'])
            self.assertEqual(result['cache']['cache_reads'], 1)
            self.assertEqual(result['cache']['components'], self.part['contract']['source_helper_usage'])
            self.assertEqual(result['new_delta']['requests'], 1)
            self.assertEqual(result['new_delta']['actions'], 1)
            baseline = self.part['contract']['source_controller_usage']
            helper_input = sum(row['known_input_tokens'] for row in self.part['contract']['source_helper_usage'].values())
            helper_output = sum(row['known_output_tokens'] for row in self.part['contract']['source_helper_usage'].values())
            expected_input = captured['usage']['reported_input_tokens'] + helper_input
            expected_output = captured['usage']['reported_output_tokens'] + helper_output
            self.assertEqual(result['campaign_known_cost_floor'], {'input_tokens': expected_input, 'output_tokens': expected_output})
            self.assertEqual(result['new_delta']['input_tokens'], captured['usage']['reported_input_tokens'] - baseline['reported_input_tokens'])
            self.assertEqual(result['new_delta']['output_tokens'], captured['usage']['reported_output_tokens'] - baseline['reported_output_tokens'])
            self.assertEqual(len(list((work / 'effects').glob('*/attempt.json'))), 29)
            review = read_json(work / 'terminal-review.json')
            self.assertTrue(review['query_contract']['resumed'])
            self.assertEqual(review['query_contract']['source_run_id'], core.SOURCE_RUN)
            self.assertFalse(review['gold_included'])

    def test_worker_reentry_keeps_original_paid_baseline_without_duplicate_import(self):
        def crash_before_provider(label):
            if label == 'catalog_recovery_original_baseline_before_provider':
                raise RuntimeError('offline worker interruption')
        def loop(engine, transport, trace, **kwargs):
            self.assertEqual(engine.state().usage()['requests'], 29)
            self.assertEqual(engine.prepare(admit=False)['status'], 'ready')
            self.assertEqual(engine._events()[1:], self.source_events[1:])
            engine.stop('offline_reentry_fixture', status='budget')
        with TemporaryDirectory(dir=self.root / 'cache') as directory:
            with self.assertRaisesRegex(RuntimeError, 'offline worker interruption'):
                self.execute(directory, checkpoint_hook=crash_before_provider)
            result, work, spec, checkpoints = self.execute(directory, run_loop=loop, restart=True)
            self.assertIsNone(result['error'])
            self.assertEqual(result['new_delta']['requests'], 0)
            self.assertEqual(result['new_delta']['input_tokens'], 0)
            self.assertEqual(result['new_delta']['output_tokens'], 0)
            self.assertEqual(result['cache']['ready_items'], 21)
            self.assertEqual(result['cache']['components'], self.part['contract']['source_helper_usage'])
            self.assertEqual(len(list((work / 'effects').glob('*/attempt.json'))), 29)
            self.assertIn('worker_restart_state_restored_before_provider', checkpoints)


if __name__ == '__main__':
    main()
