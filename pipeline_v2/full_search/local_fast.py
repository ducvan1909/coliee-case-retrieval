"""Opt-in local retrieval adapter; exact search and sealed inputs stay unchanged.

The byte budget covers cached arrays, selected vector copies and conservative
worker buffer reservations. It is not a process-RSS limit (Python/ZIP/library
allocator overhead is outside that accounting). No persistent cache is written.
"""

from collections import OrderedDict, defaultdict
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from hashlib import sha256
from io import BytesIO
import json
from time import perf_counter
from zipfile import ZipFile

import numpy as np

from ..retrieval.cache import validate_vectors
from ..retrieval.common import M3Error
from ..source.core import canonical, digest
from .query_attestation import AttestedSparseHybridSession


DEFAULT_CACHE_BYTES = 128 * 1024**2
MAX_METADATA_BYTES = 1024**2


def _read_bounded(path, expected_size):
    with path.open('rb') as stream:
        raw = stream.read(expected_size + 1)
    if len(raw) != expected_size:
        raise M3Error('Vector shard changed size during checked read')
    return raw


def _checked_load(cache, ids, hashes, base, size, cached):
    """Worker-only file reads: never access the SQLite reader here."""
    started = perf_counter()
    meta_path, array_path = base.with_suffix('.json'), base.with_suffix('.npz')
    meta_size = meta_path.stat().st_size
    if meta_size > MAX_METADATA_BYTES:
        raise M3Error('Vector shard metadata exceeds the managed buffer bound')
    metadata = _read_bounded(meta_path, meta_size)
    raw = _read_bounded(array_path, size)
    array_hash = sha256(raw).hexdigest()
    expected = {'fingerprint': cache.fp, 'ids': ids, 'input_hashes': hashes,
                'array_sha256': array_hash}
    if json.loads(metadata) != expected:
        raise M3Error('Cache identity/content drift')
    identity = (sha256(metadata).hexdigest(), array_hash)
    if cached is not None:
        if cached['identity'] != identity or cached['ids'] != ids or cached['hashes'] != hashes:
            raise M3Error('Cached vector shard identity/content drift')
        vectors = cached['vectors']
    else:
        # Reject oversized archive members before NumPy allocates their arrays.
        with ZipFile(BytesIO(raw)) as archive:
            if sum(info.file_size for info in archive.infolist()) > len(ids) * cache.dimensions * 4 + MAX_METADATA_BYTES:
                raise M3Error('Vector shard archive exceeds the managed buffer bound')
        with np.load(BytesIO(raw), allow_pickle=False) as arrays:
            if (arrays['ids'].tolist() != ids or arrays['input_hashes'].tolist() != hashes
                    or str(arrays['fingerprint']) != cache.fp):
                raise M3Error('Cache embedded identity drift')
            vectors = validate_vectors(arrays['vectors'], len(ids), cache.dimensions).copy()
        vectors.setflags(write=False)
    return ({'ids': ids, 'hashes': hashes, 'identity': identity, 'vectors': vectors,
             'offsets': {ident: row for row, ident in enumerate(ids)}},
            len(raw) + len(metadata), perf_counter() - started)


class FastScheduleVectors:
    """Bounded, parallel checked reads of sealed vector shards.

    Every reuse rehashes the raw shard and its metadata. Cached arrays therefore
    cannot conceal an on-disk replacement. All SQLite work runs in select's
    calling thread; only independent file reads/hash/decode run in workers.
    """

    def __init__(self, reader, cache, *, max_bytes=DEFAULT_CACHE_BYTES, workers=2):
        if type(max_bytes) is not int or max_bytes < 1 or type(workers) is not int or not 1 <= workers <= 4:
            raise M3Error('Expected a positive vector buffer bound and 1..4 workers')
        self.reader, self.cache = reader, cache
        self.max_bytes, self.workers = max_bytes, workers
        self.shards = OrderedDict()
        self.stats = {'shard_loads': 0, 'cache_hits': 0, 'raw_bytes_read': 0,
                      'load_seconds': 0., 'cache_hit_verify_seconds': 0.,
                      'schedule_lookup_seconds': 0., 'shard_metadata_seconds': 0.,
                      'cached_bytes': 0, 'peak_managed_bytes': 0}

    def clear(self):
        self.shards.clear()
        self.stats['cached_bytes'] = 0

    def _evict(self, available):
        while self.shards and self.stats['cached_bytes'] > available:
            _, entry = self.shards.popitem(last=False)
            self.stats['cached_bytes'] -= entry['vectors'].nbytes

    def select(self, ids):
        ids = list(ids)
        if len(set(ids)) != len(ids):
            raise M3Error('Duplicate passage in vector selection')
        groups = defaultdict(list)
        schedule_started = perf_counter()
        for offset in range(0, len(ids), 256):
            block = ids[offset:offset + 256]
            placeholders = ','.join('?' for _ in block)
            for ident, batch in self.reader.db.execute(
                    f'SELECT passage_id,batch FROM schedule WHERE passage_id IN ({placeholders})', block):
                groups[batch].append(ident)
        self.stats['schedule_lookup_seconds'] += perf_counter() - schedule_started
        if sum(map(len, groups.values())) != len(ids):
            raise M3Error('Passage missing from sealed vector schedule')
        output_bytes = len(ids) * self.cache.dimensions * 4
        if output_bytes > self.max_bytes:
            raise M3Error('Selected vectors exceed the managed buffer bound')
        selected, pending = {}, {}
        work = iter(groups.items())
        next_work = next(work, None)
        reserved = 0
        try:
            with ThreadPoolExecutor(max_workers=self.workers) as executor:
                while next_work is not None or pending:
                    while next_work is not None and len(pending) < self.workers:
                        batch, members = next_work
                        schedule_started = perf_counter()
                        shard_ids = [row[0] for row in self.reader.db.execute(
                            'SELECT passage_id FROM schedule WHERE batch=? ORDER BY ordinal', (batch,))]
                        self.stats['schedule_lookup_seconds'] += perf_counter() - schedule_started
                        metadata_started = perf_counter()
                        docs = self.reader.get_many('passage', shard_ids)
                        self.stats['shard_metadata_seconds'] += perf_counter() - metadata_started
                        hashes = [doc['exact_input_sha256'] for doc in docs]
                        base = self.cache.run / 'vectors' / digest(canonical([self.cache.fp, shard_ids]))
                        meta_path, array_path = base.with_suffix('.json'), base.with_suffix('.npz')
                        if not meta_path.exists() or not array_path.exists():
                            raise M3Error('Missing committed vector shard')
                        size = array_path.stat().st_size
                        # Includes raw/BytesIO copies, validation temporaries, metadata,
                        # the final array and a cache-hit array held by the worker.
                        reservation = size * 2 + len(shard_ids) * self.cache.dimensions * 4 * 4 + MAX_METADATA_BYTES
                        if output_bytes + reservation > self.max_bytes:
                            raise M3Error('One vector shard exceeds the managed buffer bound')
                        if output_bytes + reserved + reservation > self.max_bytes:
                            break
                        cached = self.shards.pop(batch, None)
                        if cached is not None:
                            self.stats['cached_bytes'] -= cached['vectors'].nbytes
                        self._evict(self.max_bytes - output_bytes - reserved - reservation)
                        future = executor.submit(_checked_load, self.cache, shard_ids, hashes, base, size, cached)
                        pending[future] = (batch, members, reservation, cached is not None)
                        # The worker owns any popped cache entry until completion.
                        # Do not retain a second local reference after LRU eviction.
                        del cached
                        reserved += reservation
                        self.stats['peak_managed_bytes'] = max(self.stats['peak_managed_bytes'],
                            output_bytes + reserved + self.stats['cached_bytes'])
                        next_work = next(work, None)
                    done, _ = wait(pending, return_when=FIRST_COMPLETED)
                    while done:
                        future = done.pop()
                        batch, members, reservation, was_cached = pending.pop(future)
                        entry, bytes_read, seconds = future.result()
                        for ident in members:
                            selected[ident] = entry['vectors'][entry['offsets'][ident]].copy()
                        reserved -= reservation
                        self._evict(self.max_bytes - output_bytes - reserved - entry['vectors'].nbytes)
                        self.shards[batch] = entry
                        self.stats['cached_bytes'] += entry['vectors'].nbytes
                        self.stats['cache_hits' if was_cached else 'shard_loads'] += 1
                        self.stats['raw_bytes_read'] += bytes_read
                        self.stats['cache_hit_verify_seconds' if was_cached else 'load_seconds'] += seconds
                        self.stats['peak_managed_bytes'] = max(self.stats['peak_managed_bytes'],
                            output_bytes + reserved + self.stats['cached_bytes'])
                        # A Future retains its result: release it immediately so
                        # later LRU eviction really releases the managed array.
                        del entry, future
        except BaseException:
            self.clear()
            raise
        return selected


class FastAttestedSparseHybridSession(AttestedSparseHybridSession):
    """Same exact retrieval policy, with parallel checked vector-shard loading."""

    def __init__(self, root, index_dir=None, *, vector_cache_bytes=DEFAULT_CACHE_BYTES, vector_workers=2):
        super().__init__(root, index_dir)
        try:
            self.vectors = FastScheduleVectors(self.lexical.reader, self.vectors.cache,
                max_bytes=vector_cache_bytes, workers=vector_workers)
        except BaseException:
            self.close()
            raise

    def close(self):
        if isinstance(getattr(self, 'vectors', None), FastScheduleVectors):
            self.vectors.clear()
        super().close()
