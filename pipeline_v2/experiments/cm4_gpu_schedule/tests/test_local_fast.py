"""Independent adversarial cases supplied by the read-only tester; no model calls."""
import io
import json
import sqlite3
from types import SimpleNamespace
import unittest

import numpy as np

from pipeline_v2.full_search.local_fast import FastScheduleVectors
from pipeline_v2.retrieval.common import M3Error
from pipeline_v2.source.core import canonical, digest


class MemoryPath:
    def __init__(self, path, files):
        self.path, self.files = path, files

    def __truediv__(self, name):
        return MemoryPath(self.path+'/'+name, self.files)

    def with_suffix(self, suffix):
        return MemoryPath(self.path+suffix, self.files)

    def exists(self):
        return self.path in self.files

    def stat(self):
        return SimpleNamespace(st_size=len(self.files[self.path]))

    def open(self, mode):
        assert mode == 'rb'
        return io.BytesIO(self.files[self.path])


class CheckedLocalVectorsTests(unittest.TestCase):
    def setUp(self):
        self.files, self.metadata = {}, {}
        self.db = sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.db.execute('CREATE TABLE schedule(passage_id TEXT PRIMARY KEY,batch INT,ordinal INT)')
        self.cache = SimpleNamespace(run=MemoryPath('mem', self.files), fp='fp', dimensions=2)
        self.reader = SimpleNamespace(db=self.db, get_many=lambda kind, ids:
                                      [self.metadata[i].copy() for i in ids])
        self.base = self.save_shard(1, ['a', 'b'], [[1, 0], [0, 1]])
        self.adapter = FastScheduleVectors(self.reader, self.cache, max_bytes=3*1024**2, workers=2)

    def save_shard(self, batch, ids, vectors):
        hashes = ['h-'+i for i in ids]
        for n, ident in enumerate(ids):
            self.db.execute('INSERT OR IGNORE INTO schedule VALUES(?,?,?)', (ident, batch, n))
            self.metadata[ident] = {'exact_input_sha256': hashes[n]}
        base = self.cache.run/'vectors'/digest(canonical([self.cache.fp, ids]))
        stream = io.BytesIO()
        np.savez_compressed(stream, ids=np.array(ids), input_hashes=np.array(hashes),
                            fingerprint=np.array(self.cache.fp), vectors=np.array(vectors, dtype=np.float32))
        raw = stream.getvalue()
        self.files[base.with_suffix('.npz').path] = raw
        self.files[base.with_suffix('.json').path] = json.dumps({
            'fingerprint': self.cache.fp, 'ids': ids, 'input_hashes': hashes,
            'array_sha256': digest(raw)}).encode()
        return base

    def test_exact_selection_across_shards_and_independent_output_copies(self):
        self.save_shard(2, ['c'], [[.6, .8]])
        actual = self.adapter.select(['c', 'b', 'a'])
        np.testing.assert_array_equal(actual['c'], np.array([.6, .8], dtype=np.float32))
        np.testing.assert_array_equal(actual['b'], [0, 1])
        actual['a'][:] = 0
        np.testing.assert_array_equal(self.adapter.select(['a'])['a'], [1, 0])
        self.assertGreater(self.adapter.stats['cache_hits'], 0)
        self.assertLessEqual(self.adapter.stats['peak_managed_bytes'], self.adapter.max_bytes)

    def test_duplicate_and_missing_schedule_rejected(self):
        for ids in (['a', 'a'], ['absent']):
            with self.subTest(ids=ids), self.assertRaises(M3Error):
                self.adapter.select(ids)

    def test_consistent_disk_replacement_after_cache_is_detected_and_cleared(self):
        self.adapter.select(['a'])
        self.save_shard(1, ['a', 'b'], [[0, 1], [1, 0]])
        with self.assertRaises(M3Error):
            self.adapter.select(['a'])
        self.assertFalse(self.adapter.shards)
        self.assertEqual(self.adapter.stats['cached_bytes'], 0)

    def test_missing_metadata_after_cache_is_rejected(self):
        self.adapter.select(['a'])
        self.files.pop(self.base.with_suffix('.json').path)
        with self.assertRaises(M3Error):
            self.adapter.select(['a'])

    def test_too_small_budget_rejected_before_loading(self):
        tiny = FastScheduleVectors(self.reader, self.cache, max_bytes=1, workers=1)
        with self.assertRaises(M3Error):
            tiny.select(['a'])
        self.assertEqual(tiny.stats['shard_loads'], 0)

    def test_invalid_norm_and_shape_rejected(self):
        for batch, ident, vector in ((2, 'bad', [0, 0]), (3, 'shape', [1, 0, 0])):
            self.save_shard(batch, [ident], [vector])
            with self.subTest(ident=ident), self.assertRaises(M3Error):
                self.adapter.select([ident])

    def test_sqlite_metadata_drift_after_cache_is_rejected(self):
        self.adapter.select(['a'])
        self.metadata['a']['exact_input_sha256'] = 'changed'
        with self.assertRaises(M3Error):
            self.adapter.select(['a'])

    def test_empty_selection_and_explicit_clear(self):
        self.assertEqual(self.adapter.select([]), {})
        self.adapter.select(['a'])
        self.adapter.clear()
        self.assertFalse(self.adapter.shards)
        self.assertEqual(self.adapter.stats['cached_bytes'], 0)

    def test_forced_eviction_keeps_exact_outputs_within_buffer_budget(self):
        self.cache.dimensions = 4096
        vectors = np.zeros((64, 4096), dtype=np.float32)
        vectors[:, 0] = 1
        chosen = []
        for batch in range(10, 14):
            ids = [f'p{batch}_{n}' for n in range(64)]
            self.save_shard(batch, ids, vectors)
            chosen.append(ids[0])
        adapter = FastScheduleVectors(self.reader, self.cache, max_bytes=6*1024**2, workers=2)
        first = adapter.select(chosen)
        self.assertEqual(set(first), set(chosen))
        self.assertEqual(adapter.stats['shard_loads'], 4)
        self.assertLess(len(adapter.shards), 4)
        second = adapter.select(chosen)
        self.assertGreater(adapter.stats['shard_loads'], 4)
        self.assertLessEqual(adapter.stats['peak_managed_bytes'], adapter.max_bytes)
        for key in chosen:
            np.testing.assert_array_equal(first[key], second[key])


if __name__ == '__main__':
    unittest.main()
