from contextlib import closing
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from pipeline_v2.experiments.cm4_modal_runtime.bundle import (
    VERSION, safe_relative, project_origin_path, extract_bundle, write_once)
from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal, FunctionProxy, UnknownEffectError
from pipeline_v2.deployments.modal_cm4_runtime.checkpoints import Checkpoints
from pipeline_v2.experiments.cm4_modal_runtime.native import prepare_native_spec, validate_native_spec


class MigrationChecks(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd()/'cache')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_unsafe_paths_rejected_on_any_os(self):
        for path in ('../outside', '/abs', 'G:\\data\\x', 'G:/data/x', 'a/../b', 'a\\b', '.', ''):
            with self.subTest(path=path), self.assertRaises(ValueError):
                safe_relative(path)

    def test_only_declared_origin_paths_projected(self):
        manifest = {'origin_root': 'G:\\Git\\repo', 'files': {'cache/a.json': {}}}
        self.assertEqual(project_origin_path('G:\\Git\\repo\\cache\\a.json', manifest, self.root),
                         self.root/'cache/a.json')
        for value in ('G:\\Git\\other\\cache\\a.json', 'G:\\Git\\repo\\cache\\b.json'):
            with self.assertRaises(ValueError):
                project_origin_path(value, manifest, self.root)

    def test_archive_roundtrip_and_hash_validation(self):
        content = b'original source bytes\r\n'
        manifest = {'version': VERSION, 'provider_execution_authorized': False, 'labels_included': False,
                    'file_count': 1, 'total_bytes': len(content),
                    'files': {'source/a.txt': {'sha256': sha256(content).hexdigest(), 'bytes': len(content)}}}
        write_once(self.root/'manifest.json', manifest)
        with tarfile.open(self.root/'bundle.tar', 'w') as archive:
            info = tarfile.TarInfo('source/a.txt')
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
        destination = extract_bundle(self.root/'bundle.tar', self.root/'out', self.root/'manifest.json')
        self.assertEqual((destination/'source/a.txt').read_bytes(), content)

    def test_archive_links_and_unlisted_members_rejected(self):
        manifest = {'version': VERSION, 'files': {}}
        write_once(self.root/'manifest.json', manifest)
        with tarfile.open(self.root/'bad.tar', 'w') as archive:
            info = tarfile.TarInfo('link')
            info.type = tarfile.SYMTYPE
            info.linkname = '../outside'
            archive.addfile(info)
        with self.assertRaises(ValueError):
            extract_bundle(self.root/'bad.tar', self.root/'out', self.root/'manifest.json')

    def test_checkpoint_sqlite_backup_locks_excluded_and_latest_restored(self):
        work = self.root/'work'
        work.mkdir()
        for name in ('events.sqlite3', 'embedding_events.sqlite3'):
            with closing(sqlite3.connect(work/name)) as db:
                db.execute('CREATE TABLE values_seen(value INT)')
                db.execute('INSERT INTO values_seen VALUES(42)')
                db.commit()
        (work/'writer.sqlite3').write_bytes(b'coordination lock, not state')
        checkpoints = Checkpoints(self.root/'checkpoints', {'work': work}, lambda: None, {'id': 'one'})
        checkpoints.write('before')
        (work/'admission.json').write_text('{"unknown":true}')
        checkpoints.write('after admission')
        other = self.root/'restored'
        restore = Checkpoints(self.root/'checkpoints', {'work': other}, lambda: None, {'id': 'one'})
        value = restore.restore()
        self.assertEqual(value['ordinal'], 2)
        self.assertTrue((other/'admission.json').exists())
        self.assertFalse((other/'writer.sqlite3').exists())
        for name in ('events.sqlite3', 'embedding_events.sqlite3'):
            with closing(sqlite3.connect(other/name)) as db:
                self.assertEqual(db.execute('SELECT value FROM values_seen').fetchone()[0], 42)
        with self.assertRaises(ValueError):
            restore.restore()

    def test_incomplete_latest_checkpoint_never_rewinds(self):
        cp = Checkpoints(self.root/'state', {'work': self.root/'work'}, lambda: None, {})
        cp.write('one')
        (self.root/'state/generations/00000000000000000002.json').write_text('{}')
        with self.assertRaises((FileNotFoundError, ValueError)):
            cp.latest()

    def test_commit_failure_prevents_spawn(self):
        calls = []
        def fail(reason):
            raise RuntimeError('simulated commit failure')
        journal = EffectJournal(self.root/'effects', fail)
        proxy = FunctionProxy(SimpleNamespace(spawn=lambda *a: calls.append(a)), journal, 'controller')
        with self.assertRaises(RuntimeError):
            proxy.spawn('prompt', {}, 1024)
        self.assertFalse(calls)
        self.assertEqual(len(journal.unresolved()), 1)

    def test_spawn_gap_is_unknown_and_never_retried(self):
        calls = []
        def spawn(*args):
            calls.append(args)
            raise RuntimeError('connection lost after possible spawn')
        journal = EffectJournal(self.root/'effects', lambda reason: {})
        proxy = FunctionProxy(SimpleNamespace(spawn=spawn), journal, 'controller')
        with self.assertRaises(RuntimeError):
            proxy.spawn('prompt')
        with self.assertRaises(UnknownEffectError):
            proxy.spawn('prompt')
        self.assertEqual(len(calls), 1)

    def test_same_call_get_and_raw_are_checkpointed_once(self):
        checkpoints, gets = [], []
        remote = SimpleNamespace(object_id='fc-same', get=lambda **kw: gets.append(kw) or {'tokens': 2})
        journal = EffectJournal(self.root/'effects', lambda reason: checkpoints.append(reason))
        proxy = FunctionProxy(SimpleNamespace(spawn=lambda *a: remote), journal, 'controller')
        call = proxy.spawn('p')
        self.assertEqual(call.object_id, 'fc-same')
        self.assertEqual(call.get(timeout=30), {'tokens': 2})
        self.assertFalse(journal.unresolved())
        self.assertEqual(checkpoints, ['provider_attempt:controller', 'provider_submitted', 'provider_returned'])

    def test_blocked_parent_embedding_not_sent(self):
        calls = []
        query = 'canonical original query'
        journal = EffectJournal(self.root/'effects', lambda reason: None,
                                blocked_query_hashes=[sha256(query.encode()).hexdigest()])
        proxy = FunctionProxy(SimpleNamespace(remote=lambda *args: calls.append(args)), journal, 'embedding')
        with self.assertRaises(UnknownEffectError):
            proxy.remote([query], 'query')
        self.assertFalse(calls)

    def native_fixture(self):
        parent = {'query_id': '065831.txt', 'settings': {'embedding_budget': {'max_requests': 2}},
                  'options': {'wait_seconds': None}, 'model_pin': {'model': 'pinned'},
                  'expected_snapshot': {'collection': 'pinned'}, 'expected_sources': {'065831.txt': 'hash'},
                  'expected_structured_outputs_policy': {'config': 'pinned'}}
        write_once(self.root/'parent.json', parent)
        manifest = {'parent_spec': 'parent.json', 'code': {},
                    'campaign': {'old_unknowns': 2}, 'blocked_queries': [{'query_sha256': 'unknown'}],
                    'remaining_budgets': {'controller': {'max_requests': 3, 'max_output_tokens': 1024},
                                          'embedding': {'max_requests': 2}, 'reranker': {'max_requests': 1}}}
        write_once(self.root/'manifest.json', manifest)
        return manifest

    def test_legacy_factory_is_retired_before_creating_spec(self):
        self.native_fixture()
        with self.assertRaisesRegex(ValueError,'retired'):
            prepare_native_spec(self.root,self.root/'manifest.json',self.root/'work',self.root/'spec.json')
        self.assertFalse((self.root/'spec.json').exists())

    def test_direct_legacy_fresh_spec_is_rejected(self):
        manifest=self.native_fixture()
        for version in ('cm4-cloud-native-v1','cm4-independent-fresh-case-v1'):
            with self.subTest(version=version),self.assertRaisesRegex(ValueError,'retired'):
                validate_native_spec({'version':version},manifest,self.root,self.root/'work')

    def test_failed_collect_preserves_same_call_and_unknown_cpu_usage(self):
        from unittest.mock import patch
        from pipeline_v2.experiments.cm4_modal_runtime.cli import collect
        write_once(self.root/'submission.json', {'run_id': 'cpu-fixture', 'call_id': 'fc-fixture'})
        with patch('modal.FunctionCall.from_id', return_value=object()), patch(
                'pipeline_v2.agent_harness.modal_qwen.ModalQwenTransport._wait_for_result',
                side_effect=RuntimeError('recorded CPU failure')):
            with self.assertRaises(RuntimeError):
                collect(self.root)
        failure = json.loads((self.root/'collect-failure-0001.json').read_bytes())
        self.assertEqual(failure['call_id'], 'fc-fixture')
        self.assertIsNone(failure['cpu_usage'])
        self.assertFalse(failure['resubmission_authorized'])

    def test_cloud_stage_failure_keeps_diagnostic_checkpoint(self):
        from pipeline_v2.deployments.modal_cm4_runtime.app import persist_failure
        work = self.root/'work'
        cp = Checkpoints(self.root/'state', {'work': work}, lambda: None, {})
        log = self.root/'server.log'
        log.write_bytes(b'original Qdrant failure log')
        with self.assertRaisesRegex(RuntimeError, 'restore failed'):
            with persist_failure(work, cp, log):
                raise RuntimeError('restore failed')
        value = cp.latest()
        self.assertEqual(value['reason'], 'stage_failed')
        self.assertTrue((work/'stage-failure-0001.json').exists())
        self.assertEqual((work/'qdrant-tail-0001.log').read_bytes(), log.read_bytes())


if __name__ == '__main__':
    unittest.main()
