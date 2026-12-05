"""Cache protocol against actual sealed run evidence; no provider or Qdrant."""
from copy import deepcopy
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager,verify_legacy_bindings
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage

ROOT = Path(__file__).resolve().parents[4]


class CloudCacheBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest = ROOT/'cache/cm4-modal-overlay-20261129-diskfix/manifest.json'
        if not manifest.exists() or not (ROOT/'cache/gw3/plan.json').exists():
            raise unittest.SkipTest('Actual sealed legacy artifacts unavailable')
        try:
            from pipeline_v2.experiments.cm4_gpu_schedule.tests.test_runtime import RuntimeTests
            RuntimeTests.setUpClass()
        except (ModuleNotFoundError, FileNotFoundError, StopIteration):
            raise unittest.SkipTest('Historical source fixture is archived; explicit historical reconstruction required')
        cls.context = RuntimeTests.context
        cls.manifest = json.loads(manifest.read_bytes())
        # This fixture intentionally runs historical context/cache under its
        # exact sealed solver. New survey code is not that solver, even when
        # the old files remain locally available. Do not weaken the production
        # binding check or rewrite the historical manifest to make it pass.
        try:
            verify_legacy_bindings(ROOT,cls.manifest,json.loads((ROOT/'cache/gw3/plan.json').read_bytes()))
        except HarnessError as exc:
            if str(exc).startswith('Legacy compute code differs: '):
                raise unittest.SkipTest('Historical cache fixture requires its sealed compute code: '+str(exc))
            raise

    def test_actual_four_hits_sixteen_misses_one_blocked_and_native_only_publication(self):
        context = deepcopy(self.context)
        before = deepcopy(context)
        state = SimpleNamespace(in_flight=None, pending_action=None, active_action=None, final=None)
        backend = SimpleNamespace(remaining=lambda: {'requests': 0, 'input_tokens': 0},
                                  usage=lambda: {}, close=lambda: None)
        old_dual = lambda *_: None
        engine = SimpleNamespace(state=lambda: state, context=lambda: context,
            dual_search=old_dual, _events=lambda: [], harness=SimpleNamespace(
                identity=SimpleNamespace(query_id='065831.txt'), hybrid_search=backend))
        visible_before = source_gate.visible_permits
        oldpaths = [ROOT/'cache/gw3/plan.json', *sorted((ROOT/'cache/gw3/items').glob('*/result.json'))]
        hashes = {p: storage.digest(p) for p in oldpaths}
        with TemporaryDirectory() as temp, patch.object(socket.socket, 'connect',
                side_effect=AssertionError('Network forbidden in cache-only test')):
            manager = CloudCacheManager(engine, ROOT, self.manifest, temp, lambda reason: None).install()
            try:
                usage = manager.usage()
                self.assertEqual((usage['ready_items'], usage['current_missing_items'], usage['blocked_items']), (4, 16, 1))
                self.assertEqual(engine.harness.hybrid_search.remaining()['requests'], 4)
                payload = {'query_source_hash': manager.legacy_plan['source_hash'],
                    'm6': {'a_paragraphs': {}, 'source_survey': {'phase': 'retrieval'}}}
                self.assertEqual(len(source_gate.visible_permits(payload, context)), 4)
                # Merely showing the menu must not copy any hidden B result into context.
                self.assertEqual(context, before)
                for item in manager.registry.ready(context).values():
                    result = engine.dual_search(item['action'], None, None)
                    self.assertIsNotNone(result)
                    self.assertFalse(result.excerpts)
                    self.assertFalse(result.source_requests)
                self.assertEqual(context, before)
                self.assertFalse(manager.boundary(engine))
                self.assertEqual(manager.usage()['known_input_tokens'], 0)
                self.assertEqual(manager.usage()['cache_reads'], 4)
                self.assertFalse(list(Path(temp).glob('helper-rpc/calls/*/admission.json')))
                with self.assertRaises(HarnessError):
                    engine.harness.hybrid_search.search('no on-demand GPU')
            finally:
                manager.close()
        self.assertIs(source_gate.visible_permits, visible_before)
        self.assertIs(engine.dual_search, old_dual)
        self.assertIs(engine.harness.hybrid_search, backend)
        self.assertFalse(engine._gpu_wave_installed)
        self.assertEqual(hashes, {p: storage.digest(p) for p in oldpaths})


if __name__ == '__main__':
    unittest.main()
