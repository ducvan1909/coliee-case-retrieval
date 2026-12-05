from types import SimpleNamespace
import unittest

import numpy as np

from pipeline_v2.experiments.cm4_need_diagnostic.offline_dense import OfflineDenseSession


class OfflineDenseBatchTests(unittest.TestCase):
    def make_session(self):
        rng = np.random.default_rng(83)
        vectors = rng.normal(size=(4500, 8))
        vectors /= np.linalg.norm(vectors, axis=1)[:, None]
        ids = [f'p{i:05d}' for i in range(len(vectors))]
        cases = {pid: f'{i % 151:06d}.txt' for i, pid in enumerate(ids)}
        rows = {pid: {'passage_id': pid, 'case_id': case} for pid, case in cases.items()}
        session = object.__new__(OfflineDenseSession)
        session.dimensions, session.cases = 8, cases
        session.shards = ['one', 'two']
        session._dense_cache = {}
        session.batch_statistics = None
        session._guard = lambda: None
        reads = []

        def shard(name):
            reads.append(name)
            lo, hi = (0, 2300) if name == 'one' else (2300, 4500)
            return ids[lo:hi], vectors[lo:hi]

        session._shard = shard
        session.lexical = SimpleNamespace(reader=SimpleNamespace(
            get_many=lambda kind, selected: [rows[pid] for pid in selected]))
        return session, vectors, ids, cases, reads

    def test_batch_matches_exhaustive_oracle_and_reuses_single_scan(self):
        session, vectors, ids, cases, reads = self.make_session()
        queries = [np.arange(1., 9.), np.arange(8., 0., -1.)]
        originals = [q.copy() for q in queries]
        session.prepare_dense_batch([(q, '000000.txt') for q in queries])
        self.assertEqual(reads, ['one', 'two'])
        for query in queries:
            hits, coverage, _timings = session._dense(query, '000000.txt')
            cosine = vectors @ (query / np.linalg.norm(query))
            ranked = sorted(((float(cosine[i]), pid) for i, pid in enumerate(ids)
                             if cases[pid] != '000000.txt'), key=lambda r: (-r[0], r[1]))[:4096]
            expected, seen = [], set()
            for score, pid in ranked:
                if cases[pid] not in seen:
                    seen.add(cases[pid])
                    expected.append((cases[pid], pid, score))
                if len(expected) == 100:
                    break
            self.assertEqual([(h['case_id'], h['passage_id']) for h in hits],
                             [(case, pid) for case, pid, _ in expected])
            np.testing.assert_allclose([h['score'] for h in hits], [s for _, _, s in expected], atol=1e-14)
            self.assertEqual(coverage['raw_hits'], 4096)
        self.assertEqual(reads, ['one', 'two'])
        for before, after in zip(originals, queries):
            np.testing.assert_array_equal(before, after)
        self.assertEqual(session.batch_statistics['corpus_scans'], 1)

    def test_bad_query_and_excess_batch_rejected_before_read(self):
        session, _vectors, _ids, _cases, reads = self.make_session()
        for vector in (np.zeros(8), np.full(8, np.nan), np.ones(7)):
            with self.assertRaises(ValueError):
                session.prepare_dense_batch([(vector, '000000.txt')])
        with self.assertRaises(ValueError):
            session.prepare_dense_batch([(np.ones(8), '000000.txt')] * 57)
        self.assertEqual(reads, [])


if __name__ == '__main__':
    unittest.main()
