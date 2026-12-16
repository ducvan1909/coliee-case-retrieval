"""Independent tests for bounded offline expansion selection."""
from copy import deepcopy
from hashlib import sha256
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    ShortlistScope, bind_baseline_shortlist, select_offline_shortlist, select_baseline_shortlist,
)
from pipeline_v2.reviews.cm4_quality_r2_3.expansion_policy import (
    bind_scored_pool, select_expansion,
)


class ExpansionPolicyTests(unittest.TestCase):
    def scope(self, search_query='sq-fixture'):
        return ShortlistScope('run-fixture', 'query-fixture', search_query, 'prepared-fixture-binding')

    def rows(self, scores=None, extra=5):
        scores = scores or [.999, .998, .997, .984, .983, .982, .981, .980, .979, .978]
        rows = []
        # Ten B0 rows; B4a retains the first three, so several B0 candidates are dropped by B4a.
        for i, score in enumerate(scores, 1):
            case = f'candidate-b0-{i:02d}'
            digest = f'{i:064x}'
            span = [i * 100, i * 100 + 10]
            rows.append(self.row(case, digest, span, score, i))
        # This dropped seed candidate is still part of B0 and must never be re-added.
        rows.append(self.row('candidate-b0-04', f'{4:064x}', [450, 460], .86, 4))
        # Two distinct passages with the same text for one new candidate. Select its highest-ranked hit only.
        rows.append(self.row('candidate-new-x', f'{11:064x}', [1100, 1110], .90, 11, text='same text'))
        rows.append(self.row('candidate-new-x', f'{11:064x}', [1120, 1130], .89, 11, text='same text'))
        rows.append(self.row('candidate-new-y', f'{12:064x}', [1200, 1210], .88, 12, text='same text'))
        rows.append(self.row('candidate-new-z', f'{13:064x}', [1300, 1310], .87, 13, text='other text'))
        return rows

    @staticmethod
    def row(case, digest, span, score, case_rank, text=None):
        preview_text = text or '0123456789'
        preview_bytes = preview_text.encode('utf-8')
        return {'case_id': case, 'source_hash': digest, 'span_bytes': span,
                'hit_ref': fingerprint([case, digest, span]), 'score': score,
                'case_rank': case_rank,
                'open_ref': {'case_id': case, 'source_hash': digest, 'passage_ids': [f'{case}:{span[0]}']},
                'origins': [{'branch': 'issue', 'channel': 'dense_passage', 'rank': case_rank,
                             'open_ref': {'case_id': case, 'source_hash': digest}}],
                'preview': {'text': preview_text, 'span_bytes': [span[0], span[0] + len(preview_bytes)],
                            'text_sha256': sha256(preview_bytes).hexdigest()}}

    def bound(self, rows=None, review_limit=10, scope=None):
        scope = scope or self.scope()
        ranked = select_baseline_shortlist(self.rows() if rows is None else rows,
                                            review_limit=review_limit)
        return bind_baseline_shortlist(ranked, scope=scope, review_limit=review_limit)

    def pool(self, baseline, rows=None, scope=None):
        return bind_scored_pool(baseline, baseline.baseline.ranked_passages if rows is None else rows,
                                scope=scope or self.scope())

    def test_add_one_and_fill_slots_preserve_seed_and_cap_ten(self):
        rows = self.rows()
        b0 = self.bound(rows)
        b4a_seed = select_offline_shortlist(b0, scope=self.scope(), policy='b4a_p1')
        pool = self.pool(b0)
        before = deepcopy((b0, pool, rows, b4a_seed))

        once = select_expansion(b0, pool, scope=self.scope(), variant='add_one')
        filled = select_expansion(b0, pool, scope=self.scope(), variant='fill_slots')
        self.assertEqual(once.seed, b4a_seed)
        self.assertEqual(filled.seed, b4a_seed)
        self.assertEqual(len(once.seed.hits) + len(once.new_hits), 4)
        self.assertEqual(len(filled.seed.hits) + len(filled.new_hits), 6)
        self.assertLessEqual(len(filled.seed.hits) + len(filled.new_hits), 10)
        self.assertEqual([r['case_id'] for r in once.new_hits], ['candidate-new-x'])
        self.assertEqual([r['case_id'] for r in filled.new_hits],
                         ['candidate-new-x', 'candidate-new-y', 'candidate-new-z'])
        self.assertEqual(once.new_hit_source_ranks, (11,))
        self.assertEqual(filled.new_hit_source_ranks, (11, 13, 14))
        self.assertNotIn('candidate-b0-04', [r['case_id'] for r in filled.new_hits])
        self.assertEqual(filled.new_hits[0]['hit_ref'], pool.passages[10]['hit_ref'])
        self.assertEqual(filled.new_hits[0], pool.passages[10])
        self.assertFalse(any('receipt' in key.lower() for row in filled.new_hits for key in row))
        self.assertEqual((b0, pool, rows, b4a_seed), before)

    def test_seed_rows_full_order_refs_and_ranks_are_preserved(self):
        rows = self.rows()
        bound = self.bound(rows)
        pool = self.pool(bound)
        result = select_expansion(bound, pool, scope=self.scope(), variant='fill_slots')
        self.assertEqual(result.seed, select_offline_shortlist(bound, scope=self.scope(), policy='b4a_p1'))
        expected_seed = select_offline_shortlist(bound, scope=self.scope(), policy='b4a_p1')
        self.assertEqual([r['rank'] for r in result.seed.hits], [r['rank'] for r in expected_seed.hits])
        self.assertEqual([r['hit_ref'] for r in result.seed.hits],
                         [r['hit_ref'] for r in expected_seed.hits])
        self.assertEqual([r for r in result.new_hits], [deepcopy(r) for r in result.new_hits])
        self.assertTrue(all('rank' not in r for r in result.new_hits))
        pool = self.pool(bound)
        self.assertTrue(all('preview' in r and r == pool.passages[source_rank - 1]
                            for r, source_rank in zip(result.new_hits, result.new_hit_source_ranks)))

    def test_ties_are_deterministic_and_source_rank_order_is_stable(self):
        rows = self.rows()
        # Equal score new candidates are resolved by upstream R1 tie keys, then remain stable.
        rows[11]['score'] = rows[13]['score'] = .90
        rows = sorted(rows, key=lambda r: (-r['score'], r['case_rank'], r['hit_ref']))
        bound = self.bound(rows)
        pool = self.pool(bound)
        first = select_expansion(bound, pool, scope=self.scope(), variant='fill_slots')
        second = select_expansion(bound, pool, scope=self.scope(), variant='fill_slots')
        self.assertEqual(first, second)
        self.assertEqual(first.new_hit_source_ranks, tuple(sorted(first.new_hit_source_ranks)))

    def test_no_slots_empty_short_or_exhausted_new_case_pool(self):
        rows = self.rows(scores=[.999, .998, .997, .996, .995, .994, .993, .992, .991, .990])
        bound = self.bound(rows)
        pool = self.pool(bound)
        full = select_expansion(bound, pool, scope=self.scope(), variant='fill_slots')
        self.assertEqual(len(full.seed.hits), 10)
        self.assertEqual(full.status, 'NO_FREE_SLOTS')
        self.assertEqual(full.new_hits, [])

        short_rows = rows[:5]
        short_bound = self.bound(short_rows)
        short_pool = self.pool(short_bound, short_rows)
        short = select_expansion(short_bound, short_pool, scope=self.scope(), variant='fill_slots')
        self.assertLessEqual(len(short.seed.hits) + len(short.new_hits), 10)
        self.assertEqual(short.status, 'NO_NEW_CANDIDATE')

        empty_bound = self.bound([], scope=self.scope('empty'))
        empty_pool = self.pool(empty_bound, [], scope=self.scope('empty'))
        empty = select_expansion(empty_bound, empty_pool, scope=self.scope('empty'), variant='fill_slots')
        self.assertIn(empty.status, ('BASELINE_FALLBACK', 'NO_NEW_CANDIDATE'))
        self.assertEqual(empty.new_hits, [])

    def test_b0_dropped_candidates_and_all_b0_candidates_are_excluded(self):
        rows = self.rows()
        bound = self.bound(rows)
        pool = self.pool(bound)
        result = select_expansion(bound, pool, scope=self.scope(), variant='fill_slots')
        b0_cases = set(bound.baseline.candidate_case_ids)
        self.assertEqual(len(b0_cases), 10)
        self.assertTrue(all(row['case_id'] not in b0_cases for row in result.new_hits))

    def test_invalid_scores_dimensions_scope_binding_rank_and_pool_provenance_rejected(self):
        rows = self.rows()
        bound = self.bound(rows)
        invalid_sets = []
        canonical = deepcopy(self.pool(bound).passages)
        for bad in (True, None, float('nan'), float('inf'), float('-inf'), [], {}):
            candidate = deepcopy(canonical)
            candidate[10]['score'] = bad
            invalid_sets.append(candidate)
        candidate = deepcopy(canonical); candidate[10]['hit_ref'] = 'different'; invalid_sets.append(candidate)
        candidate = deepcopy(canonical); candidate[10]['source_hash'] = '0' * 64; invalid_sets.append(candidate)
        candidate = deepcopy(canonical); candidate[10]['rank'] = 999; invalid_sets.append(candidate)
        candidate = deepcopy(canonical); candidate[10]['span_bytes'] = None; invalid_sets.append(candidate)
        candidate = deepcopy(canonical); candidate[10].pop('score'); invalid_sets.append(candidate)
        for candidate in invalid_sets:
            with self.subTest(candidate=candidate[10]):
                with self.assertRaises(HarnessError):
                    bind_scored_pool(bound, candidate, scope=self.scope())
        pool = self.pool(bound)
        tampered = type(pool)(pool.scope, deepcopy(pool.passages), 'bad-binding')
        with self.assertRaises(HarnessError):
            select_expansion(bound, tampered, scope=self.scope(), variant='fill_slots')
        with self.assertRaises(HarnessError):
            select_expansion(bound, pool, scope=self.scope('other-sq'), variant='fill_slots')
        with self.assertRaises(HarnessError):
            select_expansion(bound, pool, scope=self.scope(), variant='unknown')


    def test_pool_over_fifty_distinct_candidate_cases_is_rejected(self):
        rows = []
        for i in range(51):
            rows.append(self.row(f'candidate-{i:02d}', f'{i + 1:064x}',
                                 [i * 20, i * 20 + 10], 1.0 - i * .001, i + 1))
        bound = self.bound(rows)
        with self.assertRaises(HarnessError):
            bind_scored_pool(bound, bound.baseline.ranked_passages, scope=self.scope())

    def test_fallback_keeps_r22_selection_and_rejects_bad_score_without_bypass(self):
        rows = self.rows(scores=[.99] * 10)
        for row in rows:
            row['score'] = .99
        bound = self.bound(rows)
        pool = self.pool(bound)
        result = select_expansion(bound, pool, scope=self.scope(), variant='fill_slots')
        self.assertEqual(result.seed, select_offline_shortlist(bound, scope=self.scope(), policy='b4a_p1'))
        self.assertEqual(result.status, 'BASELINE_FALLBACK')
        self.assertEqual(result.new_hits, [])

        invalid = deepcopy(self.pool(bound).passages); invalid[10]['score'] = float('nan')
        with self.assertRaises(HarnessError):
            bind_scored_pool(bound, invalid, scope=self.scope())


if __name__ == '__main__':
    unittest.main()
