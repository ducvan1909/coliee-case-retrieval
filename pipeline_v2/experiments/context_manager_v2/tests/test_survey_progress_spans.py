"""Fetched interval groups must preserve query case provenance and unread gaps."""
from types import SimpleNamespace
import unittest

from pipeline_v2.experiments.context_manager_v2 import live, survey_progress


class SurveyProgressSpanTests(unittest.TestCase):
    def setUp(self):
        self.digest = 'query-source-hash'
        self.state = SimpleNamespace(config={'identity': {'query_id': 'query.txt'}})
        self.context = {'survey': {
            'integrity_source_hash': self.digest,
            'integrity_domain': [{'span_bytes': [0, 100]}],
        }}

    def record(self, span, *, case='query.txt', digest=None):
        return {'case_id': case, 'source_hash': digest or self.digest,
                'span_bytes': span, 'text': 'literal source'}

    def diagnostic(self, fetched, state=None, context=None):
        return survey_progress.diagnostic(
            state or self.state, context or self.context, fetched)

    def test_actual_producer_accepts_one_two_and_three_interval_groups(self):
        for spans, unread in (
            ([[10, 20]], [[0, 10], [20, 100]]),
            ([[10, 20], [30, 40]], [[0, 10], [20, 30], [40, 100]]),
            ([[10, 20], [30, 40], [50, 60]],
             [[0, 10], [20, 30], [40, 50], [60, 100]]),
        ):
            with self.subTest(interval_count=len(spans)):
                fetched = live._intervals([self.record(span) for span in spans])
                result = self.diagnostic(fetched)
                self.assertEqual(result['fetched_spans'], spans)
                self.assertEqual(result['new_source_read_spans'], unread)
                self.assertEqual(result['assessed_bytes'], 0)
                self.assertFalse(result['ready'])

    def test_grouped_and_delivered_intervals_union_before_unread_subtraction(self):
        self.state.delivered_excerpts = {
            'delivered': self.record([0, 10]),
            'overlap': self.record([8, 15]),
        }
        self.context['source_gate'] = {
            'settled': {'source_hash': self.digest, 'status': 'screened',
                        'decision': 'no_search_needed', 'settled_spans': [[0, 25]]},
        }
        fetched = live._intervals([self.record(span) for span in
                                  ([10, 20], [15, 30], [30, 40], [60, 70])])
        result = self.diagnostic(fetched)
        self.assertEqual(result['fetched_spans'], [[0, 40], [60, 70]])
        self.assertEqual(result['new_source_read_spans'], [[40, 60], [70, 100]])
        self.assertEqual(result['assessed_bytes'], 25)
        self.assertEqual(result['unassessed_spans'], [[25, 100]])

    def test_wrong_hash_and_candidate_case_with_same_hash_do_not_cover_query_case(self):
        records = [self.record([10, 20]),
                   self.record([0, 100], digest='different-source-hash'),
                   self.record([0, 100], case='candidate.txt')]
        self.state.delivered_excerpts = {
            'candidate': self.record([0, 100], case='candidate.txt'),
            'different-source': self.record([0, 100], digest='different-source-hash'),
        }
        result = self.diagnostic(live._intervals(records))
        self.assertEqual(result['fetched_spans'], [[10, 20]])
        self.assertEqual(result['new_source_read_spans'], [[0, 10], [20, 100]])

    def test_missing_query_source_hash_never_credits_fetched_coverage(self):
        self.context['survey'].pop('integrity_source_hash')
        self.state.delivered_excerpts = {'source': self.record([0, 100])}
        result = self.diagnostic(live._intervals([self.record([0, 100])]))
        self.assertEqual(result['fetched_spans'], [])
        self.assertEqual(result['new_source_read_spans'], [[0, 100]])

    def test_legacy_single_interval_and_tuple_shapes_remain_readable(self):
        for fetched, expected in (
            ([['query.txt', self.digest, [10, 20]]], [[10, 20]]),
            ([('query.txt', self.digest, (10, 20))], [[10, 20]]),
            ([('query.txt', self.digest, ((10, 20), (30, 40)))], [[10, 20], [30, 40]]),
        ):
            with self.subTest(fetched=fetched):
                result = self.diagnostic(fetched)
                self.assertEqual(result['fetched_spans'], expected)

    def test_malformed_offsets_are_not_coerced_or_counted_as_coverage(self):
        malformed = [None, 3, [], [1], [1, 2, 3], [True, 10], [1, False],
                     ['1', '10'], [1.5, 10.0], [-1, 10], [10, 10], [20, 10],
                     [[1, 2], [3, 4]], {'span_bytes': [0, 100]}]
        for span in malformed:
            with self.subTest(span=span):
                self.state.delivered_excerpts = {'invalid': self.record(span)}
                result = self.diagnostic([['query.txt', self.digest, [span]]])
                self.assertEqual(result['fetched_spans'], [])
                self.assertEqual(result['new_source_read_spans'], [[0, 100]])

    def test_malformed_group_rows_do_not_hide_valid_group_intervals(self):
        fetched = [None, [], ['query.txt'], ['query.txt', self.digest],
                   ['query.txt', self.digest, None],
                   ['query.txt', self.digest, [[10, 20], ['20', '90'], [30, 40]]]]
        result = self.diagnostic(fetched)
        self.assertEqual(result['fetched_spans'], [[10, 20], [30, 40]])
        self.assertEqual(result['new_source_read_spans'], [[0, 10], [20, 30], [40, 100]])


if __name__ == '__main__':
    unittest.main()
