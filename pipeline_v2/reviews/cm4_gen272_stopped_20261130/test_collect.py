"""Offline regression tests for gen272 short-path checkpoint handling."""
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, main

from pipeline_v2.reviews.cm4_account_submission_unknown_20261130 import export_checkpoint
from pipeline_v2.reviews.cm4_checkpoint_failure_diagnostics_20261130.seed_export import seed
from . import collect_checkpoint as collector


class FakeVolume:
    """Small gen272 source; records reads and never contacts Modal."""
    def __init__(self, source, files):
        self.files = files
        self.blobs = {sha256(data).hexdigest(): data for data in files.values()}
        self.meta = {
            'version': 'cm4-cloud-checkpoint-v1', 'ordinal': source.generation,
            'binding': {'bundle_sha256': source.bundle_sha256, 'run_id': source.run_id},
            'files': {name: {'sha256': sha256(data).hexdigest(), 'bytes': len(data)}
                      for name, data in files.items()},
        }
        self.raw = json.dumps(self.meta, sort_keys=True).encode()
        self.generation_sha = sha256(self.raw).hexdigest()
        self.source = replace(source, generation_sha256=self.generation_sha,
                              files=len(files), bytes=sum(map(len, files.values())))
        self.paths = []

    def listdir(self, path):
        return [SimpleNamespace(path=f'{path}/{self.source.generation:020d}.json')]

    def read_file(self, path):
        self.paths.append(path)
        if path.endswith(f'/{self.source.generation:020d}.json'):
            yield self.raw
        elif path.endswith(f'/{self.source.generation:020d}.sha256'):
            yield self.generation_sha.encode('ascii')
        elif '/blobs/' in path:
            yield self.blobs[path.rsplit('/', 1)[1]]
        else:
            raise AssertionError(f'unexpected volume read: {path}')


class CollectTests(TestCase):
    def node(self, status='TERMINATED', call=None,
             input_id='in-01M8NZKJBB1RTYZ8GZR4KMVTK5'):
        return SimpleNamespace(input_id=input_id, function_call_id=call or collector.SOURCE.cpu_call_id,
            status=SimpleNamespace(name=status), function_name='execute', module_name='module',
            task_id='task', children=[])

    def test_exact_terminated_call_passes_without_authorizing_resend(self):
        self.assertEqual(collector.terminal_proof([self.node()])[0]['status'], 'TERMINATED')

    def test_pending_unknown_foreign_or_missing_root_fail(self):
        rows = ([], [self.node('PENDING')], [self.node('UNKNOWN')],
                [self.node(call='fc-foreign')], [self.node(input_id='other')])
        for graph in rows:
            with self.subTest(graph=graph), self.assertRaises(ValueError):
                collector.terminal_proof(graph)

    def test_gen272_inventory_fits_short_root_and_reproduces_old_max_path(self):
        stats = collector.path_preflight()
        self.assertEqual(stats['files'], 7046)
        self.assertEqual(Path(stats['output']), collector.OUTPUT.resolve())
        self.assertEqual(collector.OUTPUT, collector.ROOT / 'cache' / 'g272')
        self.assertLess(stats['max_file_path_units'], 260)
        self.assertLess(stats['max_directory_path_units'], 248)

        inventory = json.loads((collector.DIRECTORY / 'source-metadata' / 'generation.json').read_bytes())
        old_root = (collector.ROOT / 'cache/cm4-gen272-evidence-20261130/checkpoint/restored').resolve()
        long_name = max(inventory['files'], key=lambda name: len(str(old_root / name)))
        old_path = old_root / long_name
        self.assertEqual(len(str(old_path)), 282)
        short_root = collector.OUTPUT.resolve() / 'restored'
        self.assertEqual(len(str(short_root / long_name)), 247)

    def test_legacy_nested_root_is_rejected_before_creating_target(self):
        with TemporaryDirectory(prefix='p', dir=collector.ROOT / 'cache') as temp:
            output = Path(temp) / 'cm4-gen272-evidence-20261130' / 'checkpoint'
            with self.assertRaisesRegex(ValueError, 'MAX_PATH|creation limit'):
                collector.path_preflight(output)
            self.assertFalse(output.exists())

    def test_seed_copies_and_hashes_longest_real_inventory_name_on_windows_filesystem(self):
        inventory = json.loads((collector.DIRECTORY / 'source-metadata' / 'generation.json').read_bytes())
        short_root = collector.OUTPUT.resolve() / 'restored'
        name = max(inventory['files'], key=lambda n: len(str(short_root / n)))
        payload = b'gen272 long path filesystem roundtrip'
        digest = sha256(payload).hexdigest()
        # Put a fresh output directly under cache (no extra /out layer) so even
        # the longest real key stays below Win32 MAX_PATH during the OS operation.
        with TemporaryDirectory(prefix='', dir=collector.ROOT / 'cache') as temp:
            root = Path(temp) / 'o'
            self._exercise_longest_path_seed(root, name, payload, digest)

    def _exercise_longest_path_seed(self, root, name, payload, digest):
        with TemporaryDirectory(prefix='g272-fixture-') as scratch:
            scratch_path = Path(scratch)
            target_inventory = scratch_path / 'target-meta'
            source_inventory = scratch_path / 'source-meta'
            target_inventory.mkdir()
            source_inventory.mkdir()
            target_raw = json.dumps({'files': {name: {'sha256': digest, 'bytes': len(payload)}}}).encode()
            target_pin = sha256(target_raw).hexdigest()
            (target_inventory / 'generation.json').write_bytes(target_raw)
            (target_inventory / 'generation.sha256').write_text(target_pin, encoding='ascii')
            source_raw = json.dumps({'files': {'old/file': {'sha256': digest, 'bytes': len(payload)}}}).encode()
            source_pin = sha256(source_raw).hexdigest()
            (source_inventory / 'generation.json').write_bytes(source_raw)
            (source_inventory / 'generation.sha256').write_text(source_pin, encoding='ascii')
            old_file = source_inventory / 'restored' / 'old' / 'file'
            old_file.parent.mkdir(parents=True)
            old_file.write_bytes(payload)

            output = root
            result = seed(output, target_inventory,
                          [(source_inventory, 'restored', source_pin)],
                          target_sha=target_pin, generation=272)
            copied = output / 'restored' / name
            self.assertEqual(result['status'], 'PREFILLED_LOCAL_GEN272_BACKUP_REMOTE_REMAINDER_PENDING')
            self.assertEqual(result['copied_files'], 1)
            self.assertEqual(copied.read_bytes(), payload)
            self.assertEqual(sha256(copied.read_bytes()).hexdigest(), digest)

    def test_fake_volume_export_resumes_gen272_using_verified_bytes_and_one_download(self):
        source = collector.SOURCE
        volume = FakeVolume(source, {'work/reused.bin': b'reuse', 'work/download.bin': b'download'})
        with TemporaryDirectory(prefix='g272-export-') as temp:
            output = Path(temp) / 'export'
            output.mkdir()
            (output / 'generation.json').write_bytes(volume.raw)
            (output / 'generation.sha256').write_text(volume.generation_sha, encoding='ascii')
            reused = output / 'restored/work/reused.bin'
            reused.parent.mkdir(parents=True)
            reused.write_bytes(b'reuse')
            before = reused.stat().st_mtime_ns

            result = export_checkpoint.export_checkpoint(
                output, volume, source=volume.source, resume=True)

            self.assertEqual(result['status'], 'EXPORTED_SEALED_GEN272_ALL_FILES')
            self.assertEqual((result['verified_existing_files'], result['downloaded_files'],
                              result['downloaded_bytes']), (1, 1, len(b'download')))
            self.assertEqual((reused.read_bytes(), reused.stat().st_mtime_ns), (b'reuse', before))
            self.assertEqual((output / 'restored/work/download.bin').read_bytes(), b'download')
            self.assertEqual(len([p for p in volume.paths if '/blobs/' in p]), 1)

    def test_latest_source_is_gen272_v1_not_oldgen88(self):
        self.assertEqual((collector.SOURCE.generation, collector.SOURCE.files,
                          collector.SOURCE.bytes), (272, 7046, 2010031338))
        self.assertEqual(collector.SOURCE.run_id, 'cpu-pre-effect-20261130-01')


if __name__ == '__main__':
    main()
