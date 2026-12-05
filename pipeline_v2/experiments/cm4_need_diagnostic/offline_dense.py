"""Exact CPU cosine over immutable cached corpus vectors; no Qdrant or provider."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from .core import contained, require

INVENTORY = 'cache/f053591b/manifest.json'
INVENTORY_SHA256 = '48db6ff83182ea36c05b844b112ed612c09998ca6ba32812b3c9654a48f8bce9'


class OfflineDenseSession:
    """Same corpus and 4096-raw/100-case limits, CPU cosine tie order by passage ID.

    Exact CPU cosine is a diagnostic backend, not bit-exact Qdrant replay.
    Streams shards per query instead of retaining the 4GB vector matrix in RAM.
    """

    def __init__(self, plan, root):
        from pipeline_v2.sparse_bm25.index import SparseSession
        from pipeline_v2.full_search.hybrid import HybridSession
        from .retrieval import corpus_pins
        self.root = Path(root)
        self.lexical = None
        self._dense_cache = {}
        self.batch_statistics = None
        require(plan['corpus_pins'] == corpus_pins(root), 'retrieval corpus pins changed')
        self.inventory_path = contained(root, INVENTORY)
        raw = self.inventory_path.read_bytes()
        require(sha256(raw).hexdigest() == INVENTORY_SHA256, 'original vector inventory differs')
        inventory = json.loads(raw)
        try:
            self.lexical = SparseSession(root)
            self.manifest = self.lexical.manifest
            self.profile = self.manifest['profile']
            self.fingerprint = self.manifest['embedding_fingerprint']
            self.dimensions = self.profile['embedding']['dimensions']
            expected = plan['execution']['configuration']['models']['embedding']
            require(all(expected[k] == self.profile['embedding'][k] for k in ('model', 'revision')),
                    'configured embedding differs from corpus encoding')
            prefix = self.lexical.directory.relative_to(self.root).as_posix() + '/vectors/'
            self.pins = {name: pin for name, pin in inventory['files'].items() if name.startswith(prefix)}
            self.shards = sorted(name for name in self.pins if name.endswith('.npz'))
            actual = {p.relative_to(self.root).as_posix() for p in (self.lexical.directory / 'vectors').iterdir() if p.is_file()}
            require(set(self.pins) == actual and len(self.pins) == 2 * len(self.shards)
                    and bool(self.shards), 'vector inventory membership differs')
            channel = self.lexical.reader.channels['passage']
            codes = {v: k for k, v in channel['case_codes'].items()}
            self.cases = {str(pid): codes[int(code)] for pid, code in zip(channel['ids'], channel['cases'], strict=True)}
            seen = set()
            started = perf_counter()
            for index, name in enumerate(self.shards, 1):
                ids, _vectors = self._shard(name)
                require(not seen.intersection(ids), 'duplicate vector IDs')
                seen.update(ids)
                if index % 1000 == 0:
                    print(json.dumps({'phase': 'offline_vector_preflight', 'shards': index,
                                      'total': len(self.shards), 'elapsed_seconds': perf_counter() - started}), flush=True)
            require(seen == set(self.cases) and len(seen) == self.manifest['passages'],
                    'cached vectors differ from sealed lexical membership')
            self._compatibility()
            self._guard()
        except BaseException:
            self.close()
            raise

    def _checked(self, name):
        raw = contained(self.root, name).read_bytes()
        pin = self.pins[name]
        require(len(raw) == pin['bytes'] and sha256(raw).hexdigest() == pin['sha256'],
                'vector file differs from original inventory: ' + name)
        return raw

    def _shard(self, name):
        raw = self._checked(name)
        metadata = json.loads(self._checked(name[:-4] + '.json'))
        require(metadata['array_sha256'] == sha256(raw).hexdigest()
                and metadata['fingerprint'] == self.fingerprint, 'vector shard binding differs')
        with np.load(BytesIO(raw), allow_pickle=False) as saved:
            ids = saved['ids'].tolist()
            require(ids == metadata['ids'] and saved['input_hashes'].tolist() == metadata['input_hashes']
                    and str(saved['fingerprint']) == self.fingerprint, 'vector shard identity differs')
            vectors = np.asarray(saved['vectors'], dtype=np.float64)
        require(vectors.shape == (len(ids), self.dimensions) and np.isfinite(vectors).all(),
                'invalid vector shape or values')
        norms = np.linalg.norm(vectors, axis=1)
        require(np.allclose(norms, 1, atol=.002, rtol=0), 'invalid corpus vector normalization')
        return ids, vectors / norms[:, None]

    def _guard(self):
        self.lexical.guard()
        require(sha256(self.inventory_path.read_bytes()).hexdigest() == INVENTORY_SHA256,
                'original inventory changed')

    def _compatibility(self):
        from pipeline_v2.full_search.hybrid import HybridSession
        HybridSession._compatibility(self)

    def _lexical(self, query, query_case):
        from pipeline_v2.full_search.hybrid import HybridSession
        return HybridSession._lexical(self, query, query_case)

    def _dense(self, vector, query_case):
        self._guard()
        q = np.array(vector, dtype=np.float64, copy=True)
        require(q.shape == (self.dimensions,) and np.isfinite(q).all()
                and np.linalg.norm(q) > 0, 'invalid query vector')
        q /= np.linalg.norm(q)
        key = (query_case, sha256(q.tobytes()).hexdigest())
        if key in getattr(self, '_dense_cache', {}):
            return self._dense_cache[key]
        started = perf_counter()
        scores = []
        for name in self.shards:
            ids, vectors = self._shard(name)
            values = vectors @ q
            scores.extend((float(score), pid) for pid, score in zip(ids, values, strict=True)
                          if self.cases[pid] != query_case)
        return self._rank(scores, query_case, started)

    def _rank(self, scores, query_case, started):
        from pipeline_v2.full_search.hybrid import _best_cases
        scores.sort(key=lambda row: (-row[0], row[1]))
        top = scores[:4096]
        metadata = self.lexical.reader.get_many('passage', [pid for _score, pid in top])
        hits = []
        for (score, pid), row in zip(top, metadata, strict=True):
            require(row['passage_id'] == pid and row['case_id'] == self.cases[pid], 'dense metadata differs')
            hits.append({**row, 'score': score})
        best = _best_cases(hits)
        capped = len(scores) > len(top)
        near = bool(capped and best and abs(best[-1]['score'] - top[-1][0]) <= 1e-6)
        self._guard()
        return best, {'requested_unique_cases': 100, 'returned_unique_cases': len(best),
            'raw_hits': len(top), 'eligible_points': len(scores), 'scan_limit': len(top),
            'scan_capped': capped, 'universe_exhausted': not capped,
            'budget_shortfall': len(best) < 100,
            'complete_for_requested_budget': len(best) == 100 and not near,
            'retained_case_boundary_tie_possible': near,
            'backend': 'exact_cpu_float64_cosine_checked_original_inventory',
            'qdrant_bit_exact_claim': False}, {'dense_cpu_seconds': perf_counter() - started}

    def prepare_dense_batch(self, requests):
        """Score <=56 unique query vectors in one corpus read, bounded score RAM."""
        self._guard()
        require(len(requests) <= 56, 'offline dense batch exceeds allowance')
        unique = {}
        for vector, query_case in requests:
            q = np.array(vector, dtype=np.float64, copy=True)
            require(q.shape == (self.dimensions,) and np.isfinite(q).all()
                    and np.linalg.norm(q) > 0, 'invalid batch query vector')
            q = q / np.linalg.norm(q)
            key = (query_case, sha256(q.tobytes()).hexdigest())
            if key not in self._dense_cache:
                unique[key] = q
        if not unique:
            return
        started = perf_counter()
        keys = list(unique)
        queries = np.stack(list(unique.values()), axis=1)
        # At the admitted maximum:415693*56*8 bytes (~178MiB).
        values = np.empty((len(self.cases), len(keys)), dtype=np.float64)
        ids = []
        offset = 0
        for index, name in enumerate(self.shards, 1):
            shard_ids, vectors = self._shard(name)
            right = offset + len(shard_ids)
            require(right <= len(self.cases), 'vector batch membership grew')
            values[offset:right] = vectors @ queries
            ids.extend(shard_ids)
            offset = right
            if index % 1000 == 0:
                print(json.dumps({'phase': 'offline_dense_batch', 'shards': index,
                    'total': len(self.shards), 'queries': len(keys),
                    'elapsed_seconds': perf_counter() - started}), flush=True)
        require(offset == len(self.cases), 'vector batch membership shrank')
        for column, key in enumerate(keys):
            query_case = key[0]
            scores = [(float(values[i, column]), pid) for i, pid in enumerate(ids)
                      if self.cases[pid] != query_case]
            ranked = self._rank(scores, query_case, perf_counter())
            self._dense_cache[key] = ranked
        self.batch_statistics = {'backend': 'exact_cpu_float64_cosine_checked_original_inventory',
            'unique_vectors': len(keys), 'corpus_scans': 1,
            'score_matrix_bytes': values.nbytes, 'batch_seconds': perf_counter() - started,
            'ranking_seconds_in_per_query_timings': True,
            'batch_time_is_once_per_batch_not_per_query': True}
        self._guard()

    def close(self):
        if self.lexical is not None:
            self.lexical.close()


def make_offline_session(plan, root):
    return OfflineDenseSession(plan, root)
