"""Small fixtures exercise layered updates without copying the real 12 GB base."""
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import bundle

APP = 'pipeline_v2/deployments/modal_cm4_runtime/app.py'
DATA = 'data/cases/065831.txt'
CONFIG = 'pipeline_v2/configs/pinned.json'


class LayeredBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd()/'cache')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.root, self.base, self.output = self.home/'repo', self.home/'base', self.home/'update'
        self.base.mkdir()
        raw = {APP: b'original app code\n', DATA: b'original source bytes\r\n', CONFIG: b'{"pinned":true}'}
        for name, value in raw.items():
            path = self.root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(value)
        self.paths = list(raw)
        manifest = {'version': bundle.VERSION, 'origin_root': str(self.root),
                    'archive': 'bundle.tar', 'provider_execution_authorized': False,
                    'labels_included': False, 'old_unknowns_retained': True,
                    'campaign': {'unknown': 2}, 'file_count': len(raw),
                    'files': {n: {'sha256': sha256(v).hexdigest(), 'bytes': len(v)} for n, v in raw.items()},
                    'total_bytes': sum(map(len, raw.values())),
                    'code': {APP: sha256(raw[APP]).hexdigest()}}
        bundle.write_once(self.base/'manifest.json', manifest)
        self.tar(self.base/'bundle.tar', raw)
        self.before = {p.name: p.read_bytes() for p in self.base.iterdir()}
        self.base_hash = bundle.digest(self.base/'manifest.json')
        (self.root/APP).write_bytes(b'updated app code\n')

    @staticmethod
    def tar(path, files, *, link=False):
        with tarfile.open(path, 'w') as archive:
            for name, value in files.items():
                info = tarfile.TarInfo(name)
                if link:
                    info.type, info.linkname = tarfile.SYMTYPE, '../outside'
                    archive.addfile(info)
                else:
                    info.size = len(value)
                    archive.addfile(info, io.BytesIO(value))

    def prepare(self, **kwargs):
        with patch.object(bundle, 'selected_files', return_value=iter(self.paths)):
            return bundle.prepare_update(self.root, self.base/'manifest.json', self.output,
                                         expected_base_sha256=self.base_hash, **kwargs)

    def assert_base_unchanged(self):
        self.assertEqual(self.before, {p.name: p.read_bytes() for p in self.base.iterdir()})

    def test_roundtrip_updates_code_and_preserves_base_without_copy(self):
        result = self.prepare()
        self.assertEqual(result['changed_files'], [APP])
        self.assertFalse((self.output/'bundle.tar').exists())
        self.assertEqual(bundle.archive_source(self.output), self.base/'bundle.tar')
        target = bundle.extract_bundle(self.base/'bundle.tar', self.home/'extracted', self.output/'manifest.json')
        self.assertEqual((target/APP).read_bytes(), (self.root/APP).read_bytes())
        self.assertEqual((target/DATA).read_bytes(), b'original source bytes\r\n')
        self.assert_base_unchanged()

    def test_base_manifest_pin_mismatch_rejected(self):
        with patch.object(bundle, 'selected_files', return_value=iter(self.paths)), self.assertRaises(ValueError):
            bundle.prepare_update(self.root, self.base/'manifest.json', self.output, expected_base_sha256='0'*64)
        self.assertFalse(self.output.exists())
        self.assert_base_unchanged()

    def test_configuration_changes_cannot_be_hidden_in_update(self):
        (self.root/CONFIG).write_bytes(b'{"pinned":false}')
        with self.assertRaises(ValueError):
            self.prepare()
        self.assert_base_unchanged()

    def test_data_hash_is_inherited_from_archive_not_claimed_fresh(self):
        original = (self.root/DATA).read_bytes()
        (self.root/DATA).write_bytes(b'x'*len(original))
        self.prepare()
        manifest = bundle.read_json(self.output/'manifest.json')
        self.assertEqual(manifest['files'][DATA]['sha256'], sha256(original).hexdigest())
        self.assertIn('Inherited', manifest['layer']['data_verification'])
        target = bundle.extract_bundle(self.base/'bundle.tar', self.home/'extracted', self.output/'manifest.json')
        self.assertEqual((target/DATA).read_bytes(), original)

    def test_data_size_change_requires_full_review(self):
        (self.root/DATA).write_bytes(b'different length')
        with self.assertRaises(ValueError):
            self.prepare()

    def test_added_production_module_is_allowed(self):
        name = 'pipeline_v2/experiments/helper.py'
        (self.root/name).parent.mkdir(parents=True)
        (self.root/name).write_bytes(b'new_code = True\n')
        self.paths.append(name)
        self.prepare()
        target = bundle.extract_bundle(self.base/'bundle.tar', self.home/'extracted', self.output/'manifest.json')
        self.assertEqual((target/name).read_bytes(), b'new_code = True\n')

    def test_added_data_and_deleted_files_rejected(self):
        self.paths.remove(DATA)
        with self.assertRaises(ValueError):
            self.prepare()
        self.paths.append(DATA)
        name = 'data/cases/new.txt'
        (self.root/name).write_bytes(b'new')
        self.paths.append(name)
        with self.assertRaises(ValueError):
            self.prepare()

    def rewrite_overlay(self, files, *, link=False):
        self.tar(self.output/'overlay.tar', files, link=link)
        manifest = bundle.read_json(self.output/'manifest.json')
        manifest['layer']['overlay_sha256'] = bundle.digest(self.output/'overlay.tar')
        manifest['layer']['overlay_bytes'] = (self.output/'overlay.tar').stat().st_size
        (self.output/'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')

    def test_traversal_symlink_and_unlisted_overlay_members_rejected(self):
        self.prepare()
        for number, (name, link) in enumerate((('../outside.py', False), (APP, True), ('pipeline_v2/evil.py', False))):
            self.rewrite_overlay({name: (self.root/APP).read_bytes()}, link=link)
            with self.subTest(name=name), self.assertRaises(ValueError):
                bundle.extract_bundle(self.base/'bundle.tar', self.home/f'extracted-{number}', self.output/'manifest.json')
        self.assertFalse((self.home/'outside.py').exists())
        self.assert_base_unchanged()

    def test_campaign_mutation_rejected(self):
        self.prepare()
        manifest = bundle.read_json(self.output/'manifest.json')
        manifest['campaign']['unknown'] = 0
        (self.output/'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        with self.assertRaises(ValueError):
            bundle.extract_bundle(self.base/'bundle.tar', self.home/'extracted', self.output/'manifest.json')

    def test_wrong_overlay_payload_and_missing_member_rejected(self):
        self.prepare()
        for number, files in enumerate(({APP: b'z'*len((self.root/APP).read_bytes())}, {})):
            self.rewrite_overlay(files)
            with self.subTest(number=number), self.assertRaises(ValueError):
                bundle.extract_bundle(self.base/'bundle.tar', self.home/f'extracted-{number}', self.output/'manifest.json')

    def test_duplicate_overlay_member_rejected(self):
        self.prepare()
        raw = (self.root/APP).read_bytes()
        with tarfile.open(self.output/'overlay.tar', 'w') as archive:
            for _ in range(2):
                info = tarfile.TarInfo(APP)
                info.size = len(raw)
                archive.addfile(info, io.BytesIO(raw))
        manifest = bundle.read_json(self.output/'manifest.json')
        manifest['layer']['overlay_sha256'] = bundle.digest(self.output/'overlay.tar')
        manifest['layer']['overlay_bytes'] = (self.output/'overlay.tar').stat().st_size
        (self.output/'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        with self.assertRaises(ValueError):
            bundle.extract_bundle(self.base/'bundle.tar', self.home/'extracted', self.output/'manifest.json')

    def test_missing_code_binding_rejected(self):
        self.prepare()
        manifest = bundle.read_json(self.output/'manifest.json')
        manifest['code'] = {}
        (self.output/'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        with self.assertRaises(ValueError):
            bundle.extract_bundle(self.base/'bundle.tar', self.home/'extracted', self.output/'manifest.json')


if __name__ == '__main__':
    unittest.main()
