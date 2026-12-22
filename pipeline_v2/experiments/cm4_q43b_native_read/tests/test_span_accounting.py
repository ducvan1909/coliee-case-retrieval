import unittest
from pipeline_v2.reviews.cm4_q43b_native_read.analyze import gaps, unique_bytes


class SpanAccountingTests(unittest.TestCase):
    def test_partial_coverage_keeps_only_uncovered_bytes(self):
        self.assertEqual(gaps([0, 100], [[10, 30], [20, 40], [80, 120]]), [[0, 10], [40, 80]])

    def test_overlapping_old_refs_are_counted_once_per_source(self):
        rows = [dict(case_id='001001.txt', source_hash='one', spans=[[0, 20], [10, 30]]),
                dict(case_id='001001.txt', source_hash='one', spans=[[0, 20]])]
        self.assertEqual(unique_bytes(rows), 30)

    def test_equal_offsets_do_not_merge_across_case_or_hash(self):
        rows = [dict(case_id='001001.txt', source_hash='one', spans=[[0, 20]]),
                dict(case_id='001002.txt', source_hash='one', spans=[[0, 20]]),
                dict(case_id='001001.txt', source_hash='two', spans=[[0, 20]])]
        self.assertEqual(unique_bytes(rows), 60)

    def test_alias_changes_or_covered_revisit_have_zero_missing_bytes(self):
        self.assertEqual(gaps([10, 30], [[0, 20], [20, 40]]), [])
        self.assertEqual(unique_bytes([]), 0)
