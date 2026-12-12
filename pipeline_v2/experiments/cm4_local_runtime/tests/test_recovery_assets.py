import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.experiments.cm4_local_runtime import campaign, retrieval_preflight
from pipeline_v2.source.core import canonical, digest


class RecoveryAssetTests(unittest.TestCase):
    def test_only_missing_result_and_seal_means_no_export(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = {'run_relative': '.'}
            self.assertIsNone(campaign._result(root, row))
            (root / 'RESULT.json.sha256').write_text('f' * 64, encoding='ascii')
            with self.assertRaises(FileNotFoundError):
                campaign._result(root, row)

    def test_committed_schedule_rejects_missing_and_corrupt_shards(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            full, sparse = root / 'full', root / 'sparse'
            (full / 'vectors').mkdir(parents=True)
            sparse.mkdir()
            lexical = full / 'lexical.sqlite3'
            db = sqlite3.connect(lexical)
            db.execute('CREATE TABLE schedule(batch, ordinal, passage_id)')
            db.execute("INSERT INTO schedule VALUES (1, 1, 'a')")
            db.commit()
            db.close()
            (full / 'manifest.json').write_bytes(b'{}')
            manifest = json.dumps({'database_sha256': digest(lexical.read_bytes())}).encode()
            (sparse / 'manifest.json').write_bytes(manifest)
            seal = {}
            for channel in ('case', 'passage'):
                for suffix in ('cases.npy', 'catalog.json', 'indices.npy', 'indptr.npy', 'values.npy'):
                    name = channel + '.' + suffix
                    (sparse / name).write_bytes(b'asset')
                    seal[name] = {'sha256': digest(b'asset')}
            (sparse / 'seal.json').write_text(json.dumps(seal), encoding='utf-8')
            base = full / 'vectors' / digest(canonical(['fp', ['a']]))
            base.with_suffix('.json').write_text(json.dumps({
                'ids': ['a'], 'fingerprint': 'fp', 'array_sha256': digest(b'vector')
            }), encoding='utf-8')
            retrieval = {'embedding_fingerprint': 'fp', 'points': 1,
                         'full_run': 'full', 'sparse_run': 'sparse',
                         'expected_snapshot': {'full_manifest_sha256': digest(b'{}'),
                                               'sparse_manifest_sha256': digest(manifest)}}
            with self.assertRaises(FileNotFoundError):
                retrieval_preflight.verify_assets(root, retrieval)
            base.with_suffix('.npz').write_bytes(b'vector')
            retrieval_preflight.verify_assets(root, retrieval)
            base.with_suffix('.npz').write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                retrieval_preflight.verify_assets(root, retrieval)
