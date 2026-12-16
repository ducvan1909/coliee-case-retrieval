"""Independent P1 evidence-selection contract tests."""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import unittest
import json

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    BoundBaselineShortlist, BaselineShortlist, ShortlistScope, bind_baseline_shortlist,
    select_baseline_shortlist, select_p1_evidence,
)


class ShortlistEvidenceTests(unittest.TestCase):
    def scope(self, query='sq-1'):
        return ShortlistScope('run-1', 'query-1', query, 'prep-binding-1')

    def passages(self):
        specs = [('A', 'a', .99), ('B', 'b', .98), ('A', 'c', .97),
                 ('C', 'd', .96), ('A', 'e', .95), ('D', 'f', .94)]
        rows = []
        for rank, (case, marker, score) in enumerate(specs, 1):
            digest = (marker * 64)[:64]
            span = [rank * 10, rank * 10 + 4]
            rows.append({'hit_ref': fingerprint([case, digest, span]), 'case_id': case,
                         'source_hash': digest, 'span_bytes': span, 'case_rank': rank,
                         'score': score, 'rank': rank,
                         'open_ref': {'case_id': case, 'source_hash': digest,
                                      'passage_ids': [f'{case}-{marker}']},
                         'preview': {'text': 'abcd', 'span_bytes': span[:],
                                     'text_sha256': sha256(b'abcd').hexdigest()},
                         'origins': [{'branch': 'issue', 'channel': 'passage_bm25', 'rank': rank,
                                      'open_ref': {'case_id': case, 'source_hash': digest}}],
                         'arbitrary_provenance': {'marker': marker}})
        # Candidate A must use one source across its multiple passages; refs stay distinct.
        for row in rows:
            if row['case_id'] == 'A':
                row['source_hash'] = 'a' * 64
                row['open_ref']['source_hash'] = 'a' * 64
                row['hit_ref'] = fingerprint(['A', 'a' * 64, row['span_bytes']])
                row['origins'][0]['open_ref']['source_hash'] = 'a' * 64
        return rows

    def baseline(self, rows=None, review_limit=10):
        return select_baseline_shortlist(self.passages() if rows is None else rows,
                                         review_limit=review_limit)

    def bind(self, baseline=None, scope=None, review_limit=10):
        return bind_baseline_shortlist(self.baseline() if baseline is None else baseline,
                                       scope=self.scope() if scope is None else scope,
                                       review_limit=review_limit)

    def test_p1_keeps_all_b0_passages_for_retained_cases_in_original_order(self):
        b0 = self.baseline()
        bound = self.bind(b0)
        before = deepcopy((b0, bound))
        result = select_p1_evidence(bound, ['C', 'A'], scope=self.scope())
        self.assertEqual([h['case_id'] for h in result.hits], ['A', 'A', 'C', 'A'])
        self.assertEqual([h['hit_ref'] for h in result.hits],
                         [b0.hits[i]['hit_ref'] for i in (0, 2, 3, 4)])
        self.assertEqual([h['rank'] for h in result.hits], [1, 3, 4, 5])
        self.assertEqual(result.candidate_case_ids, ('A', 'C'))
        self.assertEqual(result.evidence_hit_refs_by_candidate,
                         {'A': (b0.hits[0]['hit_ref'], b0.hits[2]['hit_ref'], b0.hits[4]['hit_ref']),
                          'C': (b0.hits[3]['hit_ref'],)})
        for got, original in zip(result.hits, (b0.hits[i] for i in (0, 2, 3, 4))):
            self.assertEqual(got, original)
        self.assertEqual((b0, bound), before)

    def test_retaining_every_candidate_reproduces_b0_and_empty_subset_is_empty(self):
        b0 = self.baseline()
        bound = self.bind(b0)
        all_kept = select_p1_evidence(bound, list(reversed(b0.candidate_case_ids)), scope=self.scope())
        self.assertEqual(all_kept, b0)
        self.assertEqual(fingerprint(asdict(all_kept)), fingerprint(asdict(b0)))
        empty = select_p1_evidence(bound, [], scope=self.scope())
        self.assertEqual(empty.ranked_passages, b0.ranked_passages)
        self.assertEqual(empty.hits, [])
        self.assertEqual(empty.candidate_case_ids, ())
        self.assertEqual(empty.evidence_hit_refs_by_candidate, {})


    def test_empty_source_and_small_cutoff_never_recover_below_top_k(self):
        empty = self.baseline(rows=[], review_limit=3)
        bound_empty = self.bind(empty, review_limit=3)
        self.assertEqual(select_p1_evidence(bound_empty, [], scope=self.scope()).hits, [])
        self.assertEqual(select_p1_evidence(bound_empty, [], scope=self.scope()).ranked_passages, [])

        b0 = self.baseline(review_limit=3)
        bound = self.bind(b0, review_limit=3)
        # Candidate A has another source hit at rank 5 in the input, below B0's K=3 cutoff.
        self.assertEqual([row['rank'] for row in b0.hits], [1, 2, 3])
        self.assertEqual([row['case_id'] for row in b0.hits], ['A', 'B', 'A'])
        p1 = select_p1_evidence(bound, ['A'], scope=self.scope())
        self.assertEqual([row['rank'] for row in p1.hits], [1, 3])
        self.assertEqual(len(p1.hits), 2)
        self.assertNotIn(self.baseline().hits[4]['hit_ref'], [row['hit_ref'] for row in p1.hits])

    def test_binding_rejects_invalid_passage_scores_even_if_baseline_is_constructed_directly(self):
        good = self.baseline()
        for bad_score in (float('nan'), float('inf'), float('-inf'), True, None, [], {}):
            rows = deepcopy(good.ranked_passages)
            rows[0]['score'] = bad_score
            # Construct without select_baseline_shortlist so bind itself must enforce score validity.
            hits = [dict(row, rank=i) for i, row in enumerate(rows[:10], 1)]
            cases = tuple(dict.fromkeys(row['case_id'] for row in hits))
            refs = {case: tuple(row['hit_ref'] for row in hits if row['case_id'] == case)
                    for case in cases}
            malformed = BaselineShortlist(rows, hits, cases, refs)
            with self.subTest(score=bad_score), self.assertRaises(HarnessError):
                self.bind(malformed)

    def test_host_bound_scope_round_trips_through_json_without_changing_selection(self):
        b0 = self.baseline()
        bound = self.bind(b0)
        payload = json.loads(json.dumps({
            'baseline': asdict(bound.baseline), 'scope': asdict(bound.scope),
            'review_limit': bound.review_limit, 'binding': bound.binding,
        }))
        restored_baseline = BaselineShortlist(
            ranked_passages=payload['baseline']['ranked_passages'],
            hits=payload['baseline']['hits'],
            candidate_case_ids=tuple(payload['baseline']['candidate_case_ids']),
            evidence_hit_refs_by_candidate={key: tuple(value) for key, value in
                                            payload['baseline']['evidence_hit_refs_by_candidate'].items()},
        )
        restored_scope = ShortlistScope(**payload['scope'])
        restored = BoundBaselineShortlist(restored_baseline, restored_scope,
                                          payload['review_limit'], payload['binding'])
        expected = select_p1_evidence(bound, ['A', 'C'], scope=self.scope())
        actual = select_p1_evidence(restored, ['A', 'C'], scope=self.scope())
        self.assertEqual(actual, expected)

    def test_binding_is_query_scoped_and_post_bind_mutation_is_rejected(self):
        bound = self.bind()
        with self.assertRaises(HarnessError):
            select_p1_evidence(bound, ['A'], scope=self.scope('sq-other'))
        bound.baseline.hits[0]['preview']['text'] = 'mutated'
        with self.assertRaises(HarnessError):
            select_p1_evidence(bound, ['A'], scope=self.scope())

    def test_unknown_duplicate_and_malformed_retained_ids_are_rejected(self):
        bound = self.bind()
        for ids in (['missing'], ['A', 'A'], [None], 'A'):
            with self.subTest(ids=ids), self.assertRaises(HarnessError):
                select_p1_evidence(bound, ids, scope=self.scope())

    def test_invalid_scope_and_baseline_rows_are_rejected(self):
        valid = self.passages()
        invalid_rows = []
        bad = deepcopy(valid); bad[0]['source_hash'] = 'not-a-hash'; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['span_bytes'] = [-1, 4]; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['hit_ref'] = 'wrong-ref'; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['case_id'] = 'query-1'; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['open_ref']['case_id'] = 'other'; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['preparation_binding'] = 'wrong-prep'; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['search_query_id'] = 'other-sq'; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[1]['hit_ref'] = bad[0]['hit_ref']; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[2]['source_hash'] = 'c' * 64; bad[2]['open_ref']['source_hash'] = 'c' * 64
        bad[2]['hit_ref'] = fingerprint(['A', 'c' * 64, bad[2]['span_bytes']]); invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['origins'][0]['open_ref']['case_id'] = 'other'; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['origins'][0]['open_ref']['source_hash'] = 'f' * 64; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['preview']['text_sha256'] = '0' * 64; invalid_rows.append(bad)
        bad = deepcopy(valid); bad[0]['preview']['span_bytes'] = [bad[0]['span_bytes'][0] - 1,
                                                                  bad[0]['span_bytes'][1]]; invalid_rows.append(bad)
        for rows in invalid_rows:
            with self.subTest(rows=rows[0]):
                with self.assertRaises(HarnessError):
                    self.bind(self.baseline(rows))
        with self.assertRaises(HarnessError):
            self.bind(scope=ShortlistScope('run-1', '', 'sq-1', 'prep-binding-1'))


if __name__ == '__main__':
    unittest.main()
