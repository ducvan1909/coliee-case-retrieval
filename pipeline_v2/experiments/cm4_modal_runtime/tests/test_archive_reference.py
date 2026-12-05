from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.archive_reference import reference, resolve_archive
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once, digest


class ArchiveReferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd()/'cache')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        base = self.root/'base.json'
        write_once(base, {'original': 'base'})
        base_hash = digest(base)
        old = {'layer': {'base_manifest_sha256': base_hash}}
        staged = self.root/'staged.json'
        write_once(staged, old)
        self.old_id = digest(staged)[:24]
        self.origin = self.root/'bundles'/self.old_id
        write_once(self.origin/'manifest.json', old)
        write_once(self.origin/'base-manifest.json', {'original': 'base'})
        self.archive = self.origin/'bundle.tar'
        self.archive.write_bytes(b'old archive')
        self.source = self.root/'bundles'/('b'*24)
        self.manifest = {'layer': {'base_manifest_sha256': base_hash, 'base_archive_bytes': 11}}
        write_once(self.source/'manifest.json', self.manifest)
        write_once(self.source/'archive-reference.json', reference(self.manifest, self.old_id))

    def test_resolves_physical_old_archive_without_copy(self):
        before = self.archive.read_bytes()
        self.assertEqual(resolve_archive(self.source, self.root), self.archive)
        self.assertFalse((self.source/'bundle.tar').exists())
        self.assertEqual(self.archive.read_bytes(), before)

    def test_unsafe_id_rejected(self):
        for value in ('../old', 'x'*24, '', None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                reference(self.manifest, value)

    def test_wrong_base_and_ambiguous_archive_rejected(self):
        original = (self.origin/'base-manifest.json').read_bytes()
        (self.origin/'base-manifest.json').write_bytes(b'changed base')
        with self.assertRaises(ValueError):
            resolve_archive(self.source, self.root)
        (self.origin/'base-manifest.json').write_bytes(original)
        (self.source/'bundle.tar').write_bytes(b'other tar')
        with self.assertRaises(ValueError):
            resolve_archive(self.source, self.root)

    def test_upload_reference_never_uploads_the_large_archive(self):
        from pipeline_v2.experiments.cm4_modal_runtime.cli import upload
        from contextlib import nullcontext
        manifest = {**self.manifest, 'archive': 'bundle.tar', 'total_bytes': 11}
        (self.source/'manifest.json').write_text(__import__('json').dumps(manifest), encoding='utf-8')
        # Remove the fixture pointer: upload must write its own exact descriptor.
        (self.source/'archive-reference.json').unlink()
        uploaded = []
        batch = SimpleNamespace(put_file=lambda path, remote: uploaded.append((Path(path), remote)))
        volume = SimpleNamespace(batch_upload=lambda **kw: nullcontext(batch))
        with patch('pipeline_v2.experiments.cm4_modal_runtime.cli.archive_source', return_value=self.archive), patch(
                'modal.Volume.from_name', return_value=volume):
            result = upload(self.source, reuse_bundle=self.old_id)
        self.assertEqual(result['archive_upload_bytes'], 0)
        self.assertEqual(result['archive_reused_from'], self.old_id)
        self.assertFalse(any(remote.endswith('/bundle.tar') for _, remote in uploaded))
        self.assertEqual(len(uploaded), 4)

    def test_preflight_submission_admits_zero_providers_before_spawn_and_never_resends(self):
        from pipeline_v2.experiments.cm4_modal_runtime.cli import submit
        from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
        directory = self.root/'launch'
        calls = []
        def spawn(bundle_id, run_id, stage):
            admission = read_json(directory/'admission.json')
            self.assertEqual(admission['gpu_provider_calls_authorized'], 0)
            self.assertEqual(stage, 'continuation-preflight')
            calls.append((bundle_id, run_id, stage))
            return SimpleNamespace(object_id='fc-one')
        with patch('modal.Function.from_name', return_value=SimpleNamespace(spawn=spawn)):
            submit('a'*24, 'cpu-preflight', directory, stage='continuation-preflight')
            with self.assertRaises(ValueError):
                submit('a'*24, 'cpu-preflight', directory, stage='continuation-preflight')
        self.assertEqual(len(calls), 1)
        self.assertEqual(read_json(directory/'submission.json')['call_id'], 'fc-one')


if __name__ == '__main__':
    unittest.main()
