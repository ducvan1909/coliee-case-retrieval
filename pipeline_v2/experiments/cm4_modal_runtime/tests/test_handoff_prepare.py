"""Independent contracts for the local one-command CM4 handoff builder.

These tests deliberately use a tiny synthetic base and never make Modal calls.
"""
from hashlib import sha256
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import bundle


CODE = 'pipeline_v2/experiments/cm4_modal_runtime/sample_runtime.py'
DATA = 'data/cases/sample.txt'
BASE_ID = 'a' * 24


def digest_bytes(value):
    return sha256(value).hexdigest()


class HandoffPrepareTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd()/'cache')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.root = self.home/'repo'
        self.output = self.home/'prepared'
        self.base = self.root/'cache'/'base'
        self.code_bytes = b'RUNTIME_REVISION = 2\n'
        self.data_bytes = b'synthetic source case\n'
        (self.root/CODE).parent.mkdir(parents=True, exist_ok=True)
        (self.root/CODE).write_bytes(self.code_bytes)
        (self.root/DATA).parent.mkdir(parents=True, exist_ok=True)
        (self.root/DATA).write_bytes(self.data_bytes)
        self.base.mkdir(parents=True)
        files = {
            CODE: {'sha256': digest_bytes(b'RUNTIME_REVISION = 1\n'), 'bytes': len(b'RUNTIME_REVISION = 1\n')},
            DATA: {'sha256': digest_bytes(self.data_bytes), 'bytes': len(self.data_bytes)},
        }
        manifest = {
            'version': bundle.VERSION,
            'archive': 'bundle.tar',
            'provider_execution_authorized': False,
            'labels_included': False,
            'files': files,
            'file_count': len(files),
            'total_bytes': sum(item['bytes'] for item in files.values()),
            'code': {CODE: files[CODE]['sha256']},
            'source_contract': {'contract': 'preserve-this', 'limit': 23},
        }
        self.base_manifest = self.base/'manifest.json'
        self.base_manifest.write_text(json.dumps(manifest, sort_keys=True), encoding='utf-8')
        self.archive = self.base/'bundle.tar'
        self.archive.write_bytes(b'small immutable synthetic archive')
        self.base_sha = bundle.digest(self.base_manifest)
        self.base_manifest_bytes = self.base_manifest.read_bytes()
        self.archive_bytes = self.archive.read_bytes()
        self.request = self.home/'request.json'
        self.write_request()

    def write_request(self, **changes):
        request = {
            'version': 'cm4-prepare-request-v1',
            'base_manifest': self.base_manifest.relative_to(self.root).as_posix(),
            'base_manifest_sha256': self.base_sha,
            'reuse_archive_bundle_id': BASE_ID,
            'profile': 'vanmmm400',
            'workspace': 'vanmmm400',
            'environment': 'main',
            'stage': 'rehearsal',
        }
        request.update(changes)
        self.request.write_text(json.dumps(request, sort_keys=True), encoding='utf-8')

    def selected_names(self):
        return iter((CODE, DATA))

    def test_deploy_uses_package_module_mode(self):
        result=self.prepare()
        self.assertEqual(result['plan']['commands']['deploy_cpu'],[
            '.venv/Scripts/modal.exe','deploy','-m','pipeline_v2.deployments.modal_cm4_runtime.app'])

    def test_legacy_sealed_plan_is_collectable_but_not_approved_for_new_execution(self):
        from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare
        original=handoff_prepare._commands
        with patch.object(handoff_prepare,'_commands',side_effect=lambda path,**kw:original(path,legacy_deploy=True)):
            result=self.prepare()
        package=Path(result['package']);before={str(p.relative_to(package)):p.read_bytes()
            for p in package.rglob('*')if p.is_file()}
        self.assertEqual(self.inspect(package,require_worktree=False)['bundle_id'],result['plan']['bundle_id'])
        with self.assertRaisesRegex(ValueError,'closed derivation'):
            self.inspect(package,require_worktree=True)
        self.assertEqual(before,{str(p.relative_to(package)):p.read_bytes()for p in package.rglob('*')if p.is_file()})

    def prepare(self, **kwargs):
        from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare
        with patch.object(handoff_prepare, 'selected_files', side_effect=lambda _root: self.selected_names()), \
             patch.object(bundle, 'selected_files', side_effect=lambda _root: self.selected_names()):
            return handoff_prepare.prepare(self.root, request_path=self.request,
                                           output_root=self.output, **kwargs)

    def inspect(self, package, **kwargs):
        from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare
        with patch.object(handoff_prepare, 'selected_files', side_effect=lambda _root: self.selected_names()), \
             patch.object(bundle, 'selected_files', side_effect=lambda _root: self.selected_names()):
            return handoff_prepare.inspect_package(package, root=self.root, **kwargs)

    @staticmethod
    def snapshot(directory):
        return {p.relative_to(directory).as_posix(): p.read_bytes()
                for p in directory.rglob('*') if p.is_file()}

    def test_prepare_is_local_zero_provider_and_reuses_base_archive(self):
        from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare
        with patch.object(socket.socket, 'connect', side_effect=AssertionError('network forbidden')):
            result = self.prepare()
        package = Path(result['package'])
        self.assertEqual(result['provider_calls'], 0)
        self.assertTrue(package.is_dir())
        self.assertFalse((package/'bundle'/'bundle.tar').exists())
        self.assertEqual((package/'bundle'/'archive-source.json').exists(), True)
        self.assertEqual(self.base_manifest.read_bytes(), self.base_manifest_bytes)
        self.assertEqual(self.archive.read_bytes(), self.archive_bytes)
        plan = self.inspect(package, require_worktree=True)
        self.assertEqual(plan['model_calls_authorized'], 0)
        self.assertEqual(plan['stage'], 'rehearsal')
        self.assertFalse(plan['allowance_reset'])
        self.assertTrue(plan['upload_items'])
        self.assertEqual(plan['upload_bytes'], sum(x['bytes'] for x in plan['upload_items']))
        manifest = json.loads((package/'bundle'/'manifest.json').read_bytes())
        self.assertEqual(manifest['source_contract'], {'contract': 'preserve-this', 'limit': 23})

    def test_same_code_and_request_reuses_identical_package_bytes(self):
        first = self.prepare()
        admitted = Path(first['package'])/'execution'/'admission.json'
        admitted.parent.mkdir()
        admitted.write_bytes(b'preserve an existing admission exactly')
        before = self.snapshot(Path(first['package']))
        second = self.prepare()
        self.assertEqual(first['package'], second['package'])
        self.assertEqual(second['reused'], True)
        self.assertEqual(before, self.snapshot(Path(second['package'])))

    def test_default_run_identity_is_repeatable_and_zero_provider(self):
        request = json.loads(self.request.read_bytes())
        request.pop('stage')
        request.pop('run_id', None)
        self.request.write_text(json.dumps(request, sort_keys=True), encoding='utf-8')
        first = self.prepare()
        second = self.prepare()
        self.assertEqual(first['package'], second['package'])
        self.assertEqual(first['plan']['target_run_id'], second['plan']['target_run_id'])
        self.assertEqual(first['plan']['stage'], 'rehearsal')
        self.assertEqual(first['plan']['model_calls_authorized'], 0)

    def test_code_change_gets_new_package_without_rewriting_old_one(self):
        first = self.prepare()
        first_path = Path(first['package'])
        old = self.snapshot(first_path)
        (self.root/CODE).write_bytes(b'RUNTIME_REVISION = 3\n')
        second = self.prepare()
        self.assertNotEqual(first['package'], second['package'])
        self.assertEqual(old, self.snapshot(first_path))

    def test_sealed_package_remains_collectable_after_source_tree_changes(self):
        result = self.prepare()
        package = Path(result['package'])
        (self.root/CODE).write_bytes(b'RUNTIME_REVISION = 99\n')
        self.assertEqual(self.inspect(package, require_worktree=False)['bundle_id'], result['plan']['bundle_id'])
        with self.assertRaises(ValueError):
            self.inspect(package, require_worktree=True)

    def test_rejects_base_pin_or_non_code_source_drift(self):
        self.write_request(base_manifest_sha256='0'*64)
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.prepare()
        self.write_request()
        (self.root/DATA).write_bytes(b'different length from base')
        with self.assertRaises(ValueError):
            self.prepare()
        self.assertEqual(self.base_manifest.read_bytes(), self.base_manifest_bytes)
        self.assertEqual(self.archive.read_bytes(), self.archive_bytes)

    def test_rejects_escaping_and_symlinked_inputs(self):
        self.write_request(base_manifest='../outside/manifest.json')
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.prepare()
        self.write_request()
        outside = self.home/'outside.py'
        outside.write_bytes(b'not inside source tree')
        link = self.root/'pipeline_v2'/'experiments'/'cm4_modal_runtime'/'link.py'
        try:
            link.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable on this Windows volume')
        with patch('pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare.selected_files',
                   side_effect=lambda _root: iter((CODE, DATA, 'pipeline_v2/experiments/cm4_modal_runtime/link.py'))), \
             patch.object(bundle, 'selected_files',
                   side_effect=lambda _root: iter((CODE, DATA, 'pipeline_v2/experiments/cm4_modal_runtime/link.py'))):
            from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare
            with self.assertRaises(ValueError):
                handoff_prepare.prepare(self.root, request_path=self.request, output_root=self.output)

    def test_request_rejects_unsafe_stage_and_nonzero_provider_template(self):
        self.write_request(stage='survey-b-resume')
        with self.assertRaises(ValueError):
            self.prepare()
        self.write_request(stage='rehearsal', launch_template={'provider_execution_authorized': True})
        with self.assertRaises(ValueError):
            self.prepare()

    def test_inspection_rejects_tampered_payload_plan_and_unlisted_file(self):
        result = self.prepare()
        package = Path(result['package'])
        targets = [package/'bundle'/'overlay.tar', package/'plan.json']
        for target in targets:
            original = target.read_bytes()
            target.write_bytes(original+b'\ntamper')
            with self.subTest(target=target.name), self.assertRaises(ValueError):
                self.inspect(package)
            target.write_bytes(original)
        extra = package/'upload-items'/'unlisted'
        extra.parent.mkdir(exist_ok=True)
        extra.write_bytes(b'injected')
        with self.assertRaises(ValueError):
            self.inspect(package)

    def test_inspection_rejects_edited_plan_even_with_recomputed_plan_seal(self):
        # A self-consistent seal is not enough if the plan violates derived caps.
        result = self.prepare()
        package = Path(result['package'])
        plan_path = package/'plan.json'
        seal_path = package/'plan.sha256'
        plan = json.loads(plan_path.read_bytes())
        plan['model_calls_authorized'] = 1
        raw = (json.dumps(plan, sort_keys=True, indent=2)+'\n').encode()
        plan_path.write_bytes(raw)
        seal_path.write_text(digest_bytes(raw)+'\n', encoding='ascii')
        complete_path = package/'complete.json'
        complete = json.loads(complete_path.read_bytes())
        complete['artifacts']['plan.json'] = {'sha256': digest_bytes(raw), 'bytes': len(raw)}
        seal = seal_path.read_bytes()
        complete['artifacts']['plan.sha256'] = {'sha256': digest_bytes(seal), 'bytes': len(seal)}
        complete_path.write_text(json.dumps(complete, sort_keys=True, indent=2)+'\n', encoding='utf-8')
        with self.assertRaises(ValueError):
            self.inspect(package)

    def test_failed_build_does_not_publish_complete_package(self):
        # An invalid request fails before the package can be treated as complete.
        self.write_request(run_id='../escape')
        with self.assertRaises(ValueError):
            self.prepare()
        if self.output.exists():
            for path in self.output.rglob('*'):
                self.assertFalse(path.name == 'complete.json', path)


if __name__ == '__main__':
    unittest.main()
