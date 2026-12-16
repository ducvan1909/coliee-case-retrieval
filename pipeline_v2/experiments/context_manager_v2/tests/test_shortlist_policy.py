"""Independent parity tests for the baseline shortlist policy."""
from copy import deepcopy
import json
import unittest

from pipeline_v2.experiments.context_manager_v2.shortlist_policy import select_baseline_shortlist
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
import subprocess
import types
from pathlib import Path
from functools import lru_cache


def legacy_selection(rows, review_limit):
    """Frozen behavior copied from DualSearch.finish at base f9c1ce4."""
    ranked = deepcopy(rows)
    ranked.sort(key=lambda row: (-row['score'], row['case_rank'], row['hit_ref']))
    hits = [{**row, 'rank': rank} for rank, row in enumerate(ranked[:review_limit], 1)]
    return ranked, hits, tuple(dict.fromkeys(row['case_id'] for row in hits))


@lru_cache(maxsize=1)
def base_dual_search_module():
    """Load the exact implementation from the fixed Git base."""
    root = Path(__file__).resolve().parents[4]
    source = subprocess.check_output(
        ['git', 'show', 'f9c1ce48657b69310db10ee5475dcdac61e7fac2:'
         'pipeline_v2/experiments/context_manager_v2/dual_search.py'],
        cwd=root, text=True)
    module = types.ModuleType('pipeline_v2.experiments.context_manager_v2._base_dual_search')
    module.__package__ = 'pipeline_v2.experiments.context_manager_v2'
    exec(compile(source, '<git-base-dual-search>', 'exec'), module.__dict__)
    return module


def legacy_finish(prepared, scores, *, review_limit, pool_limit):
    return base_dual_search_module().DualSearch(
        lambda *_: None, review_limit=review_limit, pool_limit=pool_limit).finish(prepared, scores)


class ShortlistPolicyTests(unittest.TestCase):
    def rows(self):
        # Equal scores intentionally exercise case_rank and then hit_ref ties.
        return [
            {'hit_ref': 'z-ref', 'case_id': 'candidate-z', 'score': 0.8, 'case_rank': 2,
             'span_bytes': [8, 15], 'source_hash': 'h-z', 'open_ref': {'case_id': 'candidate-z', 'source_hash': 'h-z'},
             'preview': {'text': 'z', 'span_bytes': [8, 9]}, 'origins': [{'branch': 'issue'}]},
            {'hit_ref': 'b-ref', 'case_id': 'candidate-b', 'score': 0.9, 'case_rank': 1,
             'span_bytes': [2, 7], 'source_hash': 'h-b', 'open_ref': {'case_id': 'candidate-b', 'source_hash': 'h-b'},
             'preview': {'text': 'b', 'span_bytes': [2, 3]}, 'origins': [{'branch': 'verbatim'}]},
            {'hit_ref': 'a-ref', 'case_id': 'candidate-a', 'score': 0.9, 'case_rank': 1,
             'span_bytes': [1, 6], 'source_hash': 'h-a', 'open_ref': {'case_id': 'candidate-a', 'source_hash': 'h-a'},
             'preview': {'text': 'a', 'span_bytes': [1, 2]}, 'origins': [{'branch': 'issue'}]},
            {'hit_ref': 'c-ref', 'case_id': 'candidate-b', 'score': 0.9, 'case_rank': 1,
             'span_bytes': [9, 14], 'source_hash': 'h-b', 'open_ref': {'case_id': 'candidate-b', 'source_hash': 'h-b'},
             'preview': {'text': 'c', 'span_bytes': [9, 10]}, 'origins': [{'branch': 'issue'}]},
            {'hit_ref': 'd-ref', 'case_id': 'candidate-d', 'score': 0.1, 'case_rank': 3,
             'span_bytes': [0, 5], 'source_hash': 'h-d', 'open_ref': {'case_id': 'candidate-d', 'source_hash': 'h-d'},
             'preview': {'text': 'd', 'span_bytes': [0, 1]}, 'origins': []},
        ]

    def test_matches_frozen_base_for_empty_short_and_custom_limits(self):
        for rows, limit in (([], 10), (self.rows()[:2], 10), (self.rows(), 2), (self.rows(), 4)):
            with self.subTest(limit=limit, count=len(rows)):
                expected_ranked, expected_hits, expected_cases = legacy_selection(rows, limit)
                actual = select_baseline_shortlist(rows, review_limit=limit)
                self.assertEqual(actual.ranked_passages, expected_ranked)
                self.assertEqual(actual.hits, expected_hits)
                self.assertEqual(actual.candidate_case_ids, expected_cases)

    def test_limit_counts_passages_before_candidate_case_dedup(self):
        result = select_baseline_shortlist(self.rows(), review_limit=3)
        self.assertEqual([h['hit_ref'] for h in result.hits], ['a-ref', 'b-ref', 'c-ref'])
        self.assertEqual(result.candidate_case_ids, ('candidate-a', 'candidate-b'))
        self.assertEqual(result.evidence_hit_refs_by_candidate,
                         {'candidate-a': ('a-ref',), 'candidate-b': ('b-ref', 'c-ref')})
        # A lower-ranked hit for candidate-z is below the cutoff and cannot leak into evidence.
        self.assertNotIn('candidate-z', result.evidence_hit_refs_by_candidate)

    def test_ties_and_complete_passage_provenance_match_legacy_and_are_deterministic(self):
        rows = self.rows()
        before = deepcopy(rows)
        expected = legacy_selection(rows, 10)
        first = select_baseline_shortlist(rows, review_limit=10)
        second = select_baseline_shortlist(rows, review_limit=10)
        self.assertEqual((first.ranked_passages, first.hits, first.candidate_case_ids), expected)
        self.assertEqual((second.ranked_passages, second.hits, second.candidate_case_ids), expected)
        self.assertEqual(first.evidence_hit_refs_by_candidate['candidate-b'], ('b-ref', 'c-ref'))
        self.assertEqual(rows, before)
        self.assertEqual([h['rank'] for h in first.hits], [1, 2, 3, 4, 5])
        self.assertEqual(first.hits[0]['preview'], rows[2]['preview'])
        self.assertEqual(first.hits[0]['open_ref'], rows[2]['open_ref'])
        self.assertEqual(len(first.ranked_passages), len(rows))

    def test_evidence_is_query_local_and_outputs_round_trip_as_json(self):
        rows = self.rows()
        one = select_baseline_shortlist(rows, review_limit=2)
        other_query = select_baseline_shortlist(rows[2:], review_limit=1)
        self.assertEqual(one.evidence_hit_refs_by_candidate, {'candidate-a': ('a-ref',), 'candidate-b': ('b-ref',)})
        self.assertEqual(other_query.evidence_hit_refs_by_candidate, {'candidate-a': ('a-ref',)})
        encoded = json.dumps({'hits': one.hits, 'cases': one.candidate_case_ids,
                              'evidence': one.evidence_hit_refs_by_candidate}, sort_keys=True)
        self.assertEqual(json.loads(encoded)['hits'], one.hits)

    def prepared(self, *, review_limit=2, pool_limit=4):
        value = {'version': 'cm4-dual-prepared-v1', 'query': 'q', 'documents': ['a', 'b'],
                 'passages': self.rows()[:2], 'need': {}, 'query_case': 'query-case',
                 'branch_records': {}, 'case_order': ['candidate-a', 'candidate-b'],
                 'case_scores': {'candidate-a': 1.0, 'candidate-b': 0.5}, 'missing': [],
                 'review_limit': review_limit, 'pool_limit': pool_limit}
        value['binding'] = fingerprint(value)
        return value

    def compare_finish(self, prepared, scores, review_limit=2, pool_limit=4):
        expected = legacy_finish(prepared, scores, review_limit=review_limit, pool_limit=pool_limit)
        actual = DualSearch(lambda *_: None, review_limit=review_limit, pool_limit=pool_limit).finish(prepared, scores)
        self.assertEqual(actual, expected)

    def test_finish_preserves_validation_errors_and_does_not_mutate_preparation(self):
        instance = DualSearch(lambda *_: None, review_limit=2, pool_limit=4)
        for bad_scores in ([0.5], [0.5, None], [0.5, True], [0.5, []], [0.5, {}], [0.5, 'bad'],
                           [0.5, float('nan')], [0.5, float('inf')], [0.5, float('-inf')], [0.5, 0.6, 0.7]):
            with self.subTest(scores=bad_scores):
                prepared = self.prepared()
                before = deepcopy(prepared)
                def capture(call):
                    try:
                        call()
                    except Exception as exc:
                        return type(exc), str(exc)
                    return None
                base_error = capture(lambda: legacy_finish(prepared, bad_scores, review_limit=2, pool_limit=4))
                actual_error = capture(lambda: instance.finish(prepared, bad_scores))
                self.assertEqual(actual_error, base_error)
                self.assertEqual(prepared, before)

        prepared = self.prepared()
        before = deepcopy(prepared)
        first = instance.finish(prepared, [0.6, 0.7])
        second = instance.finish(prepared, [0.6, 0.7])
        self.assertEqual(first, second)
        self.assertEqual(first, legacy_finish(prepared, [0.6, 0.7], review_limit=2, pool_limit=4))
        self.assertEqual(prepared, before)

        # Whole ToolResult parity: hits, full diagnostics, candidate order and counters.
        prepared = self.prepared()
        expected = legacy_finish(prepared, [0.6, 0.7], review_limit=2, pool_limit=4)
        actual = instance.finish(prepared, [0.6, 0.7])
        self.assertEqual(actual, expected)

    def test_finish_rejects_changed_binding_version_and_limits(self):
        instance = DualSearch(lambda *_: None, review_limit=2, pool_limit=4)
        for mutate in (
            lambda p: p.__setitem__('query', 'tampered'),
            lambda p: p.__setitem__('version', 'unknown'),
            lambda p: p.__setitem__('review_limit', 3),
            lambda p: p.__setitem__('pool_limit', 3),
        ):
            prepared = self.prepared()
            mutate(prepared)
            with self.assertRaisesRegex(HarnessError, 'preparation binding changed'):
                instance.finish(prepared, [0.6, 0.7])

        # A correctly rebound but unsupported version/limit still fails its contract.
        for field, value in (('version', 'future-version'), ('review_limit', 3), ('pool_limit', 3)):
            prepared = self.prepared()
            prepared[field] = value
            prepared['binding'] = fingerprint({key: val for key, val in prepared.items() if key != 'binding'})
            with self.subTest(rebound_field=field), self.assertRaisesRegex(HarnessError, 'preparation binding changed'):
                instance.finish(prepared, [0.6, 0.7])

    def test_custom_review_limit_may_exceed_pool_limit(self):
        prepared = self.prepared(review_limit=5, pool_limit=4)
        result = DualSearch(lambda *_: None, review_limit=5, pool_limit=4).finish(prepared, [0.6, 0.7])
        self.assertEqual(len(result.observation['hits']), 2)

    def test_binding_error_precedes_invalid_score_error(self):
        instance = DualSearch(lambda *_: None, review_limit=2, pool_limit=4)
        prepared = self.prepared()
        prepared['query'] = 'tampered'
        with self.assertRaisesRegex(HarnessError, 'preparation binding changed'):
            instance.finish(prepared, [float('nan')])

        class MustNotIterate:
            def __iter__(self):
                raise AssertionError('scores consumed before binding validation')
        self.assertEqual(
            self.error_signature(lambda: instance.finish(prepared, MustNotIterate())),
            self.error_signature(lambda: legacy_finish(prepared, MustNotIterate(), review_limit=2, pool_limit=4)))

    @staticmethod
    def error_signature(call):
        try:
            call()
        except Exception as exc:
            return type(exc), str(exc)
        return None

    def test_full_finish_oracle_across_empty_short_equal_duplicates_and_custom_limit(self):
        prepared = self.prepared()
        cases = [
            ([], [], 2, 4),
            (self.rows()[:1], [0.3], 2, 4),
            (self.rows(), [0.5] * len(self.rows()), 3, 4),
            (self.rows(), [0.1, 0.9, 0.8, 0.7, 0.6], 4, 4),
            (self.rows(), [0.1, 0.9, 0.8, 0.7, 0.6], 7, 4),
        ]
        for passages, scores, review_limit, pool_limit in cases:
            with self.subTest(count=len(passages), review_limit=review_limit):
                item = deepcopy(prepared)
                item['passages'] = deepcopy(passages)
                item['review_limit'] = review_limit
                item['pool_limit'] = pool_limit
                item['documents'] = ['doc'] * len(passages)
                item['binding'] = fingerprint({key: val for key, val in item.items() if key != 'binding'})
                self.compare_finish(item, scores, review_limit, pool_limit)

    def test_constructor_limit_errors_match_git_base(self):
        base = base_dual_search_module().DualSearch
        for review, pool in ((0, 1), (True, 1), (1, 0), (1, 51), (1, False)):
            def capture(factory):
                try:
                    factory()
                except Exception as exc:
                    return type(exc), str(exc)
                return None
            with self.subTest(review=review, pool=pool):
                self.assertEqual(capture(lambda: base(lambda *_: None, review_limit=review, pool_limit=pool)),
                                 capture(lambda: DualSearch(lambda *_: None, review_limit=review, pool_limit=pool)))


if __name__ == '__main__':
    unittest.main()
