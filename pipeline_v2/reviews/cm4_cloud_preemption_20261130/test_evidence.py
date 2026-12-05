from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import threading
import unittest
from unittest.mock import patch

from . import collect_evidence as evidence


class EvidenceTests(unittest.TestCase):
    def test_existing_gpu_result_is_observed_once_without_dispatch_or_resubmit(self):
        calls = []
        with TemporaryDirectory() as name:
            path = Path(name)/'gpu'
            def wait(call, receipt, **kwargs):
                calls.append(call)
                self.assertEqual(receipt['call_id'], evidence.GPU_CALL)
                return {'text': '{"unvalidated":"action"}', 'input_tokens': 6401}
            result = evidence.observe_gpu(path, 'same-call', wait)
            self.assertEqual(calls, ['same-call'])
            self.assertFalse(result['dispatch_authorized'])
            self.assertEqual(result['new_inference_calls'], 0)
            with self.assertRaises(ValueError):
                evidence.observe_gpu(path, 'same-call', wait)

    def test_missing_expired_result_is_unknown_not_zero_and_never_resent(self):
        with TemporaryDirectory() as name:
            def wait(*args, **kwargs):
                raise RuntimeError('expired result fixture')
            result = evidence.observe_gpu(Path(name)/'gpu', object(), wait)
            self.assertIsNone(result['model_usage'])
            self.assertFalse(result['resubmission_authorized'])

    def volume(self, *, latest=377, corrupt=False):
        blob = b'sealed fixture'
        h = sha256(blob).hexdigest()
        meta = {'version': 'cm4-cloud-checkpoint-v1', 'ordinal': 377,
            'binding': {'bundle_sha256': evidence.MANIFEST_SHA, 'run_id': evidence.RUN_ID},
            'files': {'work/a.json': {'sha256': h, 'bytes': len(blob)}}}
        raw = json.dumps(meta).encode()
        seal = sha256(raw).hexdigest()
        def read(path):
            if path.endswith('.sha256'):
                return iter([seal.encode()])
            if '/generations/' in path:
                return iter([raw])
            return iter([b'bad' if corrupt else blob])
        return SimpleNamespace(listdir=lambda path: [SimpleNamespace(path=f'{path}/{latest:020d}.json')], read_file=read), seal, blob

    def test_checkpoint_export_checks_seals_and_bytes_without_source_writes(self):
        volume, seal, blob = self.volume()
        with TemporaryDirectory() as name, patch.object(evidence, 'GENERATION_SHA', seal):
            path = Path(name)/'checkpoint'
            result = evidence.export_checkpoint(path, volume)
            self.assertEqual((path/'restored/work/a.json').read_bytes(), blob)
            self.assertFalse(result['source_modified'])
            self.assertEqual(result['files'], 1)

    def test_later_generation_or_corrupt_blob_rejected(self):
        for latest, corrupt in ((378, False), (377, True)):
            volume, seal, _ = self.volume(latest=latest, corrupt=corrupt)
            with self.subTest(latest=latest, corrupt=corrupt), TemporaryDirectory() as name, patch.object(evidence, 'GENERATION_SHA', seal):
                with self.assertRaises(ValueError):
                    evidence.export_checkpoint(Path(name)/'checkpoint', volume)

    def two_file_volume(self):
        blobs = {sha256(raw).hexdigest(): raw for raw in (b'first sealed file', b'second sealed file')}
        rows = list(blobs.items())
        meta = {'version': 'cm4-cloud-checkpoint-v1', 'ordinal': 377,
            'binding': {'bundle_sha256': evidence.MANIFEST_SHA, 'run_id': evidence.RUN_ID},
            'files': {name: {'sha256': h, 'bytes': len(raw)} for name, (h, raw) in zip(
                ('work/a/one.json', 'work/b/two.json'), rows)}}
        raw = json.dumps(meta).encode()
        seal, downloaded = sha256(raw).hexdigest(), []
        def read(path):
            if path.endswith('.sha256'):
                return iter([seal.encode()])
            if '/generations/' in path:
                return iter([raw])
            key = path.rsplit('/', 1)[-1]
            downloaded.append(key)
            return iter([blobs[key]])
        volume = SimpleNamespace(listdir=lambda path: [SimpleNamespace(path=path+'/00000000000000000377.json')], read_file=read)
        return volume, seal, raw, meta, blobs, downloaded

    def test_partial_resume_downloads_missing_only_preserves_old_failure_and_bytes(self):
        volume, seal, raw, meta, blobs, downloaded = self.two_file_volume()
        with TemporaryDirectory() as name, patch.object(evidence, 'GENERATION_SHA', seal):
            path = Path(name)/'checkpoint'
            (path/'restored/work/a').mkdir(parents=True)
            (path/'generation.json').write_bytes(raw)
            (path/'generation.sha256').write_text(seal)
            (path/'failure.json').write_bytes(b'original Windows race failure')
            old = path/'restored/work/a/one.json'
            old.write_bytes(blobs[meta['files']['work/a/one.json']['sha256']])
            before = old.read_bytes(), old.stat().st_mtime_ns, (path/'failure.json').read_bytes()
            result = evidence.export_checkpoint(path, volume, resume=True)
            self.assertEqual(result['verified_existing_files'], 1)
            self.assertEqual(result['downloaded_files'], 1)
            self.assertEqual(result['files'], 2)
            self.assertEqual(downloaded, [meta['files']['work/b/two.json']['sha256']])
            self.assertEqual(before, (old.read_bytes(), old.stat().st_mtime_ns, (path/'failure.json').read_bytes()))
            self.assertTrue((path/'resume-result-0001.json').exists())

    def test_path_checks_and_directory_creation_finish_before_threads(self):
        volume, seal, _, _, _, _ = self.two_file_volume()
        original = evidence.contained
        main_thread = threading.get_ident()
        checks = []
        def serial_contained(*args):
            self.assertEqual(threading.get_ident(), main_thread, 'Path resolution must never run in download threads')
            checks.append(args[1])
            return original(*args)
        original_read = volume.read_file
        with TemporaryDirectory() as name, patch.object(evidence, 'GENERATION_SHA', seal), patch.object(
                evidence, 'contained', side_effect=serial_contained):
            path = Path(name)/'checkpoint'
            def read(remote):
                if '/blobs/' in remote:
                    self.assertTrue((path/'restored/work/a').is_dir())
                    self.assertTrue((path/'restored/work/b').is_dir())
                    self.assertEqual(len(checks), 4)
                return original_read(remote)
            volume.read_file = read
            evidence.export_checkpoint(path, volume)

    def test_corrupt_existing_or_extra_file_never_overwritten_or_fetched(self):
        for kind in ('corrupt', 'extra', 'generation'):
            volume, seal, raw, _, _, downloaded = self.two_file_volume()
            with self.subTest(kind=kind), TemporaryDirectory() as name, patch.object(evidence, 'GENERATION_SHA', seal):
                path = Path(name)/'checkpoint'
                (path/'restored/work/a').mkdir(parents=True)
                (path/'generation.json').write_bytes(b'changed generation' if kind == 'generation' else raw)
                (path/'generation.sha256').write_text(seal)
                target = path/('restored/unknown.bin' if kind == 'extra' else 'restored/work/a/one.json')
                target.write_bytes(b'preserve this mismatched evidence')
                before = target.read_bytes()
                with self.assertRaises(ValueError):
                    evidence.export_checkpoint(path, volume, resume=True)
                self.assertEqual(target.read_bytes(), before)
                self.assertEqual(downloaded, [])


if __name__ == '__main__':
    unittest.main()
