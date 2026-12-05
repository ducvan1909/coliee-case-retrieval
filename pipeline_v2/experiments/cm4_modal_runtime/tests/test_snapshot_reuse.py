from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once, digest
from pipeline_v2.experiments.cm4_modal_runtime.snapshots import (
    data_binding, find_verified_snapshot, METHOD, SnapshotReuseError, SPARSE_ROOT)


class SnapshotReuseTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd()/'cache')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.inputs, self.state = self.root/'inputs', self.root/'state'
        full = 'pipeline_v2/artifacts/full'
        names = [full+'/'+n for n in ('manifest.json', 'seal.json', 'lexical.sqlite3', 'execution_state.json', 'vectors/one.bin')]
        names += [SPARSE_ROOT+'manifest.json', 'data/task1_train_files_2026/cases/a.txt',
                  'pipeline_v2/experiments/solver.py', 'cache/run/events.sqlite3']
        files = {n: {'sha256': sha256(n.encode()).hexdigest(), 'bytes': 10} for n in names}
        self.manifest = {'version': 'cm4-modal-bundle-v1', 'files': files,
            'retrieval': {'full_run': full, 'collection': 'coliee_test', 'points': 3,
                'embedding_fingerprint': 'a'*64, 'expected_snapshot': {
                    'collection': 'coliee_test', 'embedding_fingerprint': 'a'*64,
                    'full_manifest_sha256': files[full+'/manifest.json']['sha256'],
                    'sparse_manifest_sha256': files[SPARSE_ROOT+'manifest.json']['sha256']}}}
        # Bind a real old manifest, snapshot and complete verification receipt.
        staging = self.root/'old-manifest.json'
        write_once(staging, self.manifest)
        self.old_id = digest(staging)[:24]
        self.old = self.inputs/'bundles'/self.old_id
        write_once(self.old/'manifest.json', self.manifest)
        folder = self.state/'verified-snapshots'/self.old_id
        folder.mkdir(parents=True)
        self.snapshot = folder/'collection.snapshot'
        self.snapshot.write_bytes(b'original verified snapshot')
        proof = {'manifest_sha256': digest(staging), 'snapshot_sha256': digest(self.snapshot),
            'bytes': self.snapshot.stat().st_size, 'verification': {
                'status': 'PASS', 'method': METHOD, 'qdrant_version': '1.20.0',
                'collection': 'coliee_test', 'points': 3, 'embedding_fingerprint': 'a'*64,
                'source_manifest_sha256': self.manifest['retrieval']['expected_snapshot']['full_manifest_sha256'],
                'new_embedding_calls': 0, 'new_provider_calls': 0}}
        self.proof = folder/'verified.json'
        write_once(self.proof, proof)

    def test_code_and_runtime_changes_reuse_original_snapshot_without_copy(self):
        new = deepcopy(self.manifest)
        new['files']['pipeline_v2/experiments/solver.py']['sha256'] = 'b'*64
        new['files']['cache/run/events.sqlite3']['sha256'] = 'c'*64
        before = self.snapshot.read_bytes(), self.proof.read_bytes()
        commits = []
        hit = find_verified_snapshot(new, self.inputs, self.state, commit=lambda: commits.append(1))
        self.assertEqual(hit['path'], self.snapshot)
        self.assertEqual(hit['lookup_kind'], 'legacy_data_match')
        self.assertEqual(commits, [1])
        hit2 = find_verified_snapshot(new, self.inputs, self.state)
        self.assertEqual(hit2['lookup_kind'], 'data_key_reference')
        self.assertEqual(before, (self.snapshot.read_bytes(), self.proof.read_bytes()))
        self.assertEqual(len(list(self.state.rglob('*.snapshot'))), 1)

    def test_changed_corpus_does_not_reuse_snapshot(self):
        changed = deepcopy(self.manifest)
        changed['files']['data/task1_train_files_2026/cases/a.txt']['sha256'] = 'd'*64
        self.assertNotEqual(data_binding(changed)['data_key'], data_binding(self.manifest)['data_key'])
        self.assertIsNone(find_verified_snapshot(changed, self.inputs, self.state))

    def test_corrupt_snapshot_is_error_never_silent_reingest(self):
        self.snapshot.write_bytes(b'original verified SNAPSHOT')
        with self.assertRaises(SnapshotReuseError):
            find_verified_snapshot(self.manifest, self.inputs, self.state)

    def test_full_proof_required_and_corrupt_reference_rejected(self):
        find_verified_snapshot(self.manifest, self.inputs, self.state, commit=lambda: None)
        self.proof.write_bytes(self.proof.read_bytes().replace(b'"PASS"', b'"FAIL"'))
        with self.assertRaises(SnapshotReuseError):
            find_verified_snapshot(self.manifest, self.inputs, self.state)

    def mount_links(self):
        """Use real directory links where supported, never silently mock a PASS."""
        inputs, state = self.root/'input-mount', self.root/'state-mount'
        try:
            inputs.symlink_to(self.inputs, target_is_directory=True)
            state.symlink_to(self.state, target_is_directory=True)
        except OSError as exc:
            self.skipTest('Creating real mount symlinks is unavailable: '+str(exc))
        return inputs, state

    def test_actual_mount_symlinks_reuse_and_adopt_original_snapshot(self):
        inputs, state = self.mount_links()
        before = self.snapshot.read_bytes(), self.proof.read_bytes()
        commits = []
        hit = find_verified_snapshot(self.manifest, inputs, state, commit=lambda: commits.append(1))
        self.assertEqual(hit['path'], self.snapshot)
        self.assertEqual(commits, [1])
        indexed = find_verified_snapshot(self.manifest, inputs, state)
        self.assertEqual(indexed['lookup_kind'], 'data_key_reference')
        self.assertEqual(before, (self.snapshot.read_bytes(), self.proof.read_bytes()))
        self.assertEqual(len(list(self.state.rglob('*.snapshot'))), 1)

    def test_actual_mount_symlinks_do_not_allow_snapshot_file_link(self):
        inputs, state = self.mount_links()
        escaped = self.root/'outside.snapshot'
        escaped.write_bytes(self.snapshot.read_bytes())
        self.snapshot.unlink()
        self.snapshot.symlink_to(escaped)
        with self.assertRaises(ValueError):
            find_verified_snapshot(self.manifest, inputs, state)

    def test_trusted_mount_link_does_not_disable_descendant_checks(self):
        # This platform-neutral guard also runs on Windows without symlink
        # creation privileges. Descendant link policy must stay independent.
        real_is_symlink = Path.is_symlink
        def marked_link(path):
            return path in (self.inputs, self.state, self.snapshot) or real_is_symlink(path)
        with patch.object(Path, 'is_symlink', marked_link):
            with self.assertRaises(ValueError):
                find_verified_snapshot(self.manifest, self.inputs, self.state)

    def test_platform_mount_root_flag_is_not_a_descendant_link(self):
        real_is_symlink = Path.is_symlink
        def mount_flag(path):
            return path in (self.inputs, self.state) or real_is_symlink(path)
        with patch.object(Path, 'is_symlink', mount_flag):
            hit = find_verified_snapshot(self.manifest, self.inputs, self.state)
        self.assertEqual(hit['path'], self.snapshot)
        self.assertEqual(hit['lookup_kind'], 'legacy_data_match')

    def test_missing_or_file_mount_root_rejected_before_snapshot_work(self):
        with self.assertRaises(SnapshotReuseError):
            find_verified_snapshot(self.manifest, self.root/'missing-input', self.state)
        plain_file = self.root/'not-a-mount'
        plain_file.write_bytes(b'file')
        with self.assertRaises(SnapshotReuseError):
            find_verified_snapshot(self.manifest, plain_file, self.state)


if __name__ == '__main__':
    unittest.main()
