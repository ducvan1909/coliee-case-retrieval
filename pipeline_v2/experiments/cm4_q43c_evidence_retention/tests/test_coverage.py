import unittest
from pipeline_v2.experiments.cm4_q43c_evidence_retention.coverage import compare, gaps


def row(lo, hi, ref='old', case='001001.txt', digest='one'):
    return dict(case_id=case, source_hash=digest, span_bytes=[lo, hi], ref=ref)


class CoverageTests(unittest.TestCase):
    def test_alias_change_is_not_source_loss(self):
        result = compare([row(10, 20)], [row(10, 20, ref='new')])
        self.assertTrue(result['preserved'])
        self.assertEqual(result['missing_ref_ids'], ['old'])

    def test_partial_and_full_cut_report_exact_unique_bytes(self):
        required = [row(0, 100), row(0, 20, ref='overlap')]
        partial = compare(required, [row(0, 40), row(60, 90)])
        self.assertEqual(partial['missing_unique_bytes'], 30)
        self.assertEqual(partial['losses'][0]['spans'], [[40, 60], [90, 100]])
        self.assertEqual(compare(required, [])['missing_unique_bytes'], 100)

    def test_wrong_source_or_hash_cannot_cover(self):
        required = [row(0, 100)]
        self.assertEqual(compare(required, [row(0, 100, case='001002.txt')])['missing_unique_bytes'], 100)
        self.assertEqual(compare(required, [row(0, 100, digest='two')])['missing_unique_bytes'], 100)

    def test_split_coverage_and_overlaps_cover_without_gap_filling(self):
        self.assertTrue(compare([row(0, 100)], [row(0, 40), row(30, 70), row(70, 100)])['preserved'])
        self.assertFalse(compare([row(0, 100)], [row(0, 40), row(41, 100)])['preserved'])

    def test_separate_sources_are_never_merged(self):
        required = [row(0, 100), row(0, 100, digest='two')]
        self.assertEqual(compare(required, [])['missing_unique_bytes'], 200)

    def test_invalid_span_is_rejected(self):
        for span in ([1, 1], [-1, 10], [True, 10], [10, 1]):
            with self.assertRaises(ValueError):
                gaps(span, [])

    def test_native_tuple_and_cached_json_list_spans_can_mix(self):
        required = [row(0, 100), row(0, 30, ref='overlap')]
        actual = [row(0, 20), row(20, 80)]
        actual[0]['span_bytes'] = (0, 20)
        result = compare(required, actual)
        self.assertEqual(result['missing_unique_bytes'], 20)
        self.assertEqual(gaps([0, 100], [(0, 40), [40, 100]]), [])
