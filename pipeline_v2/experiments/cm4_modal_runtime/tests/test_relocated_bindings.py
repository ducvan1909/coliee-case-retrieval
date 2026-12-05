"""Real relocated fresh bindings and entrypoints; all network is forbidden."""
from copy import deepcopy
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import shutil
import socket
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_modal_runtime import cache_bridge as bridge
from pipeline_v2.experiments.cm4_modal_runtime import fresh_case, worker, matched_retrieval as matched
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
from pipeline_v2.deployments.modal_cm4_runtime.checkpoints import Checkpoints
from .test_fresh_case_worker import ROOT, current_manifest
from .test_recovery_worker import frozen_local_plan


class RelocatedBindingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory(prefix='rb', dir=ROOT/'cache')
        cls.root = Path(cls.temp.name)/'r'
        cls.root.mkdir()
        cls.manifest = current_manifest()
        cls.manifest['origin_root'] = 'G:/Git/coliee-case-retrieval'
        # Copy real source/config/corpus bytes. The large read-only index is opened
        # from its original location by the worker test; no symlink/hardlink aliases.
        for name in cls.manifest['files']:
            if not (name in cls.manifest['code'] or name == cls.manifest['parent_spec']
                    or name in ('cache/gw3/plan.json', 'cache/gw3/plan.json.sha256')
                    or name == cls.manifest['retrieval']['full_run']+'/manifest.json'
                    or name.startswith(('pipeline_v2/configs/', 'cache/tokenizers/',
                                            'data/task1_train_files_2026/cases/'))):
                continue
            src = ROOT/name
            if not src.is_file():
                continue  # Explicit archived compatibility files are not active sources.
            dst = cls.root/name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        cls.template = read_json(cls.root/'cache/gw3/plan.json')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        for name in ('connect', 'connect_ex'):
            p = patch.object(socket.socket, name, side_effect=AssertionError('Network forbidden'))
            p.start()
            self.addCleanup(p.stop)

    def test_real_bindings_relocate_without_origin_projection(self):
        before = deepcopy(self.template)
        result = bridge.fresh_compute_bindings(self.root, self.manifest, self.template)
        self.assertEqual(self.template, before)
        self.assertEqual(result['code_key_kind'], bridge.FRESH_CODE_KEY_KIND)
        self.assertEqual(set(result['code']), source_closure(self.root))
        self.assertTrue(all(not PurePosixPath(n).is_absolute() and '\\' not in n for n in result['code']))
        self.assertEqual(bridge.verify_fresh_bindings(self.root, self.manifest,
            {'bindings': result, 'runtime': self.template['runtime']}), result)
        # This is the old Linux failure: a runtime-root path is outside the Windows origin.
        with self.assertRaises(ValueError):
            bridge.project_origin_path('/tmp/cm4-runtime/pipeline_v2/m3_opt_v2.py', self.manifest, self.root)

    def test_fresh_unknown_outside_inventory_encoding_and_tamper_reject(self):
        bindings = bridge.fresh_compute_bindings(self.root, self.manifest, self.template)
        for key in ('/tmp/foreign.py', '../foreign.py', 'G:/foreign.py', 'pipeline_v2/unknown.py'):
            changed = deepcopy(bindings)
            changed['code'][key] = 'a'*64
            with self.subTest(key=key), self.assertRaises(HarnessError):
                bridge.verify_fresh_bindings(self.root, self.manifest, {'bindings': changed})
        name = next(iter(bindings['code']))
        missing = deepcopy(self.manifest)
        missing['code'].pop(name)
        with self.assertRaises(HarnessError):
            bridge.verify_fresh_bindings(self.root, missing, {'bindings': bindings})
        path = self.root/name
        original = path.read_bytes()
        try:
            path.write_bytes(original+b'\n# relocation tamper fixture\n')
            with self.assertRaises(HarnessError):
                bridge.verify_fresh_bindings(self.root, self.manifest, {'bindings': bindings})
        finally:
            path.write_bytes(original)

    def test_actual_t3_worker_prepare_at_relocated_root_zero_provider(self):
        with TemporaryDirectory(prefix='w', dir=self.root) as d:
            work = Path(d)/'work'
            work.mkdir()
            mp = Path(d)/'manifest.json'
            write_once(mp, self.manifest)
            spec = fresh_case.make_spec(self.root, mp, work, authorized=False)
            from pipeline_v2.experiments.context_manager_v2 import live
            original_sparse = live.SparseSession
            original_sources = live.SourceToolsSession
            with (patch('pipeline_v2.sparse_bm25.index.load_plan', side_effect=frozen_local_plan),
                    patch.object(live, 'SparseSession', side_effect=lambda _: original_sparse(ROOT)),
                    patch.object(live, 'SourceToolsSession', side_effect=lambda _, **kw: original_sources(ROOT, **kw))):
                result = worker.execute(spec, self.root, work, lambda _: None,
                    manifest=self.manifest, mode='prepare', allow_materialization=False)
            self.assertEqual(result['status'], 'PASS_CLOUD_FRESH_CASE_PREFLIGHT')
            self.assertEqual(result['provider_calls'], 0)
            self.assertFalse(list((work/'helper-rpc').glob('calls/*/admission.json')))

    def test_actual_t1_checkpoint_prepare_real_bindings_zero_provider(self):
        # Actual accepted legal survey, repackaged as an explicitly marked offline checkpoint.
        spec = read_json(next((ROOT/'cache/c3full/jobs').glob('*/spec.json')))
        dbpath = Path(spec['job_dir'])/'session/events.sqlite3'
        with closing(sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro', uri=True)) as db:
            rows = list(db.execute('SELECT seq,record FROM events ORDER BY seq'))
        with TemporaryDirectory(prefix='t', dir=self.root) as d:
            base = Path(d)
            session = base/'original/native/session'
            session.mkdir(parents=True)
            with closing(sqlite3.connect(session/'events.sqlite3')) as db:
                db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY,record TEXT NOT NULL)')
                db.executemany('INSERT INTO events(seq,record)VALUES(?,?)', rows)
                db.commit()
            marker = b'offline checkpoint fixture; not a new semantic judgment'
            (base/'original/terminal-review.json').write_bytes(marker)
            binding = {'bundle_sha256': matched.SOURCE_BUNDLE, 'run_id': matched.SOURCE_RUN}
            Checkpoints(base/'checkpoint', {'work': base/'original'}, lambda: None, binding).write('fixture')
            original = matched.frozen_survey
            with (patch.object(matched, 'QUERY', '065831.txt'),
                    patch.object(matched, 'SOURCE_REVIEW_SHA', sha256(marker).hexdigest()),
                    patch.object(matched, 'frozen_survey', side_effect=lambda events, raw:
                        original(events, raw, query_case='065831.txt'))):
                result = matched.prepare_from_checkpoint(self.root, base/'checkpoint',
                    base/'target', self.manifest, source_restore_root=base/'restore')
            self.assertEqual(result['controller_requests'], 0)
            self.assertGreater(len(result['items']), 0)
            self.assertEqual(result['bindings']['code_key_kind'], bridge.FRESH_CODE_KEY_KIND)
            self.assertFalse(list((base/'target').rglob('admission.json')))


if __name__ == '__main__':
    unittest.main()
