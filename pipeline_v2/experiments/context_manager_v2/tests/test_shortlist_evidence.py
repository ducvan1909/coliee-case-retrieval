"""Independent P1 evidence-selection contract tests."""
from copy import deepcopy
from dataclasses import asdict
from hashlib import sha256
import unittest
import json

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    BoundBaselineShortlist, BaselineShortlist, ShortlistScope, bind_baseline_shortlist,
    select_baseline_shortlist, select_p1_evidence, select_offline_shortlist,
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


    def bind_scored_rows(self, specs, review_limit=10):
        rows = []
        case_digests = {}
        for i, (case, score) in enumerate(specs, 1):
            digest = case_digests.setdefault(case, format(i, '064x'))
            span = [i * 10, i * 10 + 4]
            rows.append({'hit_ref': fingerprint([case, digest, span]), 'case_id': case,
                         'source_hash': digest, 'span_bytes': span, 'case_rank': i,
                         'score': score,
                         'open_ref': {'case_id': case, 'source_hash': digest},
                         'origins': [{'open_ref': {'case_id': case, 'source_hash': digest}}]})
        b0 = select_baseline_shortlist(rows, review_limit=review_limit)
        return rows, b0, self.bind(b0, review_limit=review_limit)

    def test_offline_b4a_threshold_boundary_minimum_and_p1_restore(self):
        specs = [('candidate-a', .999), ('candidate-b', .998), ('candidate-c', .986),
                 ('candidate-d', .985), ('candidate-e', .984999), ('candidate-a', .90)]
        rows, b0, bound = self.bind_scored_rows(specs)
        before = deepcopy((rows, bound))
        selected = select_offline_shortlist(bound, scope=self.scope(), policy='b4a_p1')
        # .985 is inclusive. First below-threshold passage stops candidate selection.
        # P1 then restores candidate-a's later B0 hit while retaining original rank 6.
        self.assertEqual(selected.candidate_case_ids,
                         ('candidate-a', 'candidate-b', 'candidate-c', 'candidate-d'))
        self.assertEqual([hit['rank'] for hit in selected.hits], [1, 2, 3, 4, 6])
        self.assertEqual([hit['case_id'] for hit in selected.hits],
                         ['candidate-a', 'candidate-b', 'candidate-c', 'candidate-d', 'candidate-a'])
        self.assertNotIn('candidate-e', selected.candidate_case_ids)
        self.assertEqual((rows, bound), before)

        just_below = [('candidate-a', .999), ('candidate-b', .998), ('candidate-c', .986),
                      ('candidate-d', .984999)]
        _, _, bound_below = self.bind_scored_rows(just_below)
        result_below = select_offline_shortlist(bound_below, scope=self.scope(), policy='b4a_p1')
        self.assertEqual(result_below.candidate_case_ids, ('candidate-a', 'candidate-b', 'candidate-c'))

    def test_offline_b4a_top_ten_cap_and_default_b0(self):
        specs = [(f'candidate-{i:02d}', .999 - i * .0001) for i in range(12)]
        _, b0, bound = self.bind_scored_rows(specs)
        default = select_offline_shortlist(bound, scope=self.scope())
        explicit_b0 = select_offline_shortlist(bound, scope=self.scope(), policy='b0')
        self.assertEqual(default, b0)
        self.assertEqual(explicit_b0, b0)
        selected = select_offline_shortlist(bound, scope=self.scope(), policy='b4a_p1')
        self.assertLessEqual(len(selected.hits), 10)
        self.assertLessEqual(len(selected.candidate_case_ids), 10)
        self.assertEqual(len(b0.hits), 10)

    def test_offline_policy_falls_back_to_b0_on_degenerate_scores_or_nonstandard_k(self):
        degenerate = [('candidate-a', .99), ('candidate-b', .99), ('candidate-c', .99),
                      ('candidate-d', .99)]
        _, b0, bound = self.bind_scored_rows(degenerate)
        self.assertEqual(select_offline_shortlist(bound, scope=self.scope(), policy='b4a_p1'), b0)

        specs = [('candidate-a', .999), ('candidate-b', .998), ('candidate-c', .97),
                 ('candidate-d', .96)]
        _, custom_b0, custom_bound = self.bind_scored_rows(specs, review_limit=3)
        selected = select_offline_shortlist(custom_bound, scope=self.scope(), policy='b4a_p1')
        self.assertEqual(selected, custom_b0)

    def test_offline_policy_never_bypasses_scope_binding_or_invalid_score_validation(self):
        _, _, bound = self.bind_scored_rows([('candidate-a', .999), ('candidate-b', .998),
                                             ('candidate-c', .97)])
        with self.assertRaises(HarnessError):
            select_offline_shortlist(bound, scope=self.scope('other-sq'), policy='b4a_p1')
        tampered = BoundBaselineShortlist(bound.baseline, bound.scope, bound.review_limit, 'tampered')
        for policy in ('b0', 'b4a_p1'):
            with self.subTest(policy=policy), self.assertRaises(HarnessError):
                select_offline_shortlist(tampered, scope=self.scope(), policy=policy)
        with self.assertRaises(HarnessError):
            select_offline_shortlist(self.bind(), scope=self.scope(), policy='unknown')

        # Rebind malformed score rows so only the offline policy's own validation can reject them.
        good_rows, _, _ = self.bind_scored_rows([('candidate-a', .999), ('candidate-b', .998),
                                                 ('candidate-c', .97)])
        for bad_score in (float('nan'), float('inf'), float('-inf'), True, None):
            invalid_rows = deepcopy(good_rows)
            invalid_rows[0]['score'] = bad_score
            valid = self.baseline(good_rows)
            malformed_rows = deepcopy(valid.ranked_passages)
            malformed_rows[0]['score'] = bad_score
            malformed_hits = deepcopy(valid.hits)
            malformed_hits[0]['score'] = bad_score
            malformed = BaselineShortlist(malformed_rows, malformed_hits,
                                          valid.candidate_case_ids,
                                          deepcopy(valid.evidence_hit_refs_by_candidate))
            # Model a malformed host object with a consistent wrapper digest so the
            # offline entry point itself must validate, even on the B0/default path.
            malformed_scope = self.scope()
            try:
                binding = fingerprint({'scope': asdict(malformed_scope), 'review_limit': 10,
                                       'baseline': asdict(malformed)})
            except ValueError:  # canonical fingerprint rejects NaN and infinities
                binding = 'stale-binding'
            malformed_bound = BoundBaselineShortlist(malformed, malformed_scope, 10, binding)
            for policy in ('b0', 'b4a_p1'):
                with self.subTest(score=bad_score, policy=policy), self.assertRaises(HarnessError):
                    select_offline_shortlist(malformed_bound, scope=self.scope(), policy=policy)

    def test_offline_policy_is_deterministic_and_rejects_unknown_names(self):
        _, _, bound = self.bind_scored_rows([('candidate-a', .999), ('candidate-b', .998),
                                             ('candidate-c', .97), ('candidate-a', .90)])
        first = select_offline_shortlist(bound, scope=self.scope(), policy='b4a_p1')
        second = select_offline_shortlist(bound, scope=self.scope(), policy='b4a_p1')
        self.assertEqual(first, second)
        with self.assertRaises(HarnessError):
            select_offline_shortlist(bound, scope=self.scope(), policy='b4d')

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
