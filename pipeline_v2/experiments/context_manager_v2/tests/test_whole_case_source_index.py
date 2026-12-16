"""Contract tests for the standalone CPU whole query case source index."""
from hashlib import sha256
from pathlib import Path
import unittest

from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index


def build(raw, case_id='012345.txt', version='fixture-v1'):
    return build_index(case_id, version, sha256(raw).hexdigest(), raw)


class WholeCaseSourceIndexTests(unittest.TestCase):
    def test_lossless_partition_preserves_crlf_unicode_french_and_unclassified_edges(self):
        raw = (b'Header: dossier\r\n\r\nJUGEMENT\r\n'
               b'[1] L\xe2\x80\x99\xc3\xa9quit\xc3\xa9 est importante. Deuxi\xc3\xa8me phrase.\r\n'
               b'  \t\r\n\xe2\x80\x9cCitation imbriqu\xc3\xa9e \xe2\x80\x9cinner\xe2\x80\x9d fin\xe2\x80\x9d\r\n'
               b'<FRAGMENT_SUPPRESSED>\r\nFootnote\r\n1. Voir plus loin.\r\n'
               b'Signed: J. Doe\r\n[End of document]\r\n')
        index = build(raw)
        self.assertEqual(index.raw_bytes, raw)
        self.assertEqual(b''.join(raw[a:b] for a, b in (r.span_bytes for r in index.partition)), raw)
        self.assertEqual(index.slice(0, len(raw)), raw)
        self.assertEqual(index.source_hash, sha256(raw).hexdigest())
        self.assertTrue(all(a < b for a, b in (r.span_bytes for r in index.partition)))
        self.assertTrue(all(index.slice(*r.span_bytes) for r in index.partition))

    def test_repeated_paragraph_markers_keep_occurrences_and_lookup_is_half_open(self):
        raw = b'[18] First marker.\r\n[18] Second marker.\r\n[21] Third marker.'
        index = build(raw)
        all_18 = index.paragraph(18)
        self.assertEqual(len(all_18), 2)
        self.assertEqual([dict(r.attributes)['occurrence'] for r in all_18], [1, 2])
        self.assertEqual(index.paragraph(18, 2), (all_18[1],))
        self.assertEqual(index.slice(*all_18[0].span_bytes), b'[18] First marker.')
        self.assertEqual(index.slice(*all_18[1].span_bytes), b'[18] Second marker.')
        self.assertTrue(index.lookup(all_18[0].span_bytes[1], all_18[0].span_bytes[1] + 1))
        self.assertEqual(index.lookup(0, 0), ())

    def test_lookups_reach_distant_regions_and_neighborhood_returns_partition(self):
        raw = (b'Header line.\r\n' + b'[1] Body text.\r\n' * 120 +
               b'Footnotes\r\n1. Distant source note.\r\nSigned: Judge X\r\n[End of document]')
        index = build(raw)
        footnote_byte = raw.index(b'Footnotes')
        found = index.lookup(footnote_byte, len(raw), kinds={'footnote', 'signature', 'footer'})
        self.assertEqual({r.kind for r in found}, {'footnote', 'signature', 'footer'})
        self.assertTrue(any(b'1. Distant source note.' in index.slice(*r.span_bytes) for r in found if r.kind == 'footnote'))
        near = index.neighborhood(footnote_byte, footnote_byte + 5, before=1, after=2)
        self.assertTrue(near)
        self.assertTrue(any(r.span_bytes[0] <= footnote_byte < r.span_bytes[1] for r in near))
        self.assertTrue(all(r in index.partition for r in near))

    def test_overlapping_signals_have_provenance_confidence_and_no_verdict(self):
        raw = ('[1] The Court stated: “Justice Martin held the test in [2008] F.C.J. No 12 '
               'at paras. 3-4. “quoted words” remain. <CITATION_SUPPRESSED>\r\n').encode()
        index = build(raw)
        kinds = {r.kind for r in index.signals}
        self.assertTrue({'paragraph', 'sentence', 'quotation', 'citation_marker', 'attribution', 'suppression'} <= kinds)
        for row in index.signals:
            self.assertTrue(row.id and row.source_hash == index.source_hash)
            self.assertEqual(row.query_case_id, index.query_case_id)
            self.assertEqual(row.source_version, index.source_version)
            self.assertTrue(row.method and row.confidence)
            self.assertNotIn(row.kind, {'citation_identity', 'verdict', 'evidence_delivered'})
            self.assertTrue(index.slice(*row.span_bytes))
        quote_rows = [r for r in index.signals if r.kind == 'quotation']
        self.assertTrue(any(dict(r.attributes).get('depth', 0) >= 2 for r in quote_rows))

    def test_unclosed_quote_is_uncertain_to_eof_and_suppression_is_only_a_marker(self):
        raw = b'[1] The Court said: \xe2\x80\x9cquoted <DATE_SUPPRESSED> text'
        index = build(raw)
        quote = [r for r in index.signals if r.kind == 'quotation' and not dict(r.attributes)['closed']]
        self.assertTrue(quote)
        self.assertTrue(all(r.span_bytes[1] == len(raw) and r.confidence == 'uncertain_extent' for r in quote))
        suppression = [r for r in index.signals if r.kind == 'suppression']
        self.assertEqual(len(suppression), 1)
        self.assertEqual(index.slice(*suppression[0].span_bytes), b'<DATE_SUPPRESSED>')

    def test_utf8_boundaries_hash_and_source_identity_fail_closed(self):
        raw = 'Équité and citation'.encode()
        index = build(raw)
        with self.assertRaises(ValueError):
            index.slice(1, 3)
        with self.assertRaises(ValueError):
            index.lookup(0, len(raw) + 1)
        with self.assertRaises(ValueError):
            build_index('012345.txt', 'v1', '0' * 64, raw)
        with self.assertRaises(ValueError):
            build_index('not-a-source.txt', 'v1', sha256(raw).hexdigest(), raw)
        with self.assertRaises(ValueError):
            build_index('012345.txt', '', sha256(raw).hexdigest(), raw)

    def test_stable_ids_are_bound_to_source_version_and_position(self):
        raw = b'[1] Same bytes.\r\n[2] More bytes.'
        first, same, newer = build(raw), build(raw), build(raw, version='fixture-v2')
        self.assertEqual([r.id for r in first.partition], [r.id for r in same.partition])
        self.assertEqual([r.id for r in first.signals], [r.id for r in same.signals])
        self.assertNotEqual([r.id for r in first.partition], [r.id for r in newer.partition])
        self.assertEqual(first.raw_bytes, newer.raw_bytes)

    def test_records_are_frozen_and_json_export_does_not_alias_index(self):
        index = build(b'[1] Some text.\r\n')
        with self.assertRaises((AttributeError, TypeError)):
            index.partition[0].kind = 'verdict'
        exported = index.to_dict()
        exported['partition'][0]['attributes']['tamper'] = True
        exported['signals'].clear()
        self.assertNotIn('tamper', dict(index.partition[0].attributes))
        self.assertTrue(index.signals)
        self.assertEqual(index.to_dict()['evidence_status'], 'index_only_not_delivered')

    def test_empty_source_is_indexable_without_fabricated_segments(self):
        index = build(b'')
        self.assertEqual(index.raw_bytes, b'')
        self.assertEqual(index.partition, ())
        self.assertEqual(index.signals, ())
        self.assertEqual(index.lookup(0, 0), ())
        self.assertEqual(index.neighborhood(0, 0), ())

    def test_unmarked_source_keeps_complete_partition_without_inventing_paragraphs(self):
        raw = b'Preamble\r\nFrench: l\xc3\xa9galit\xc3\xa9.\r\n\r\nUnmarked body and trailing bytes  '
        index = build(raw)
        self.assertEqual(b''.join(index.slice(*r.span_bytes) for r in index.partition), raw)
        self.assertEqual(index.paragraph(1), ())
        self.assertEqual(index.paragraph(18), ())
        self.assertEqual(index.slice(len(raw) - 2, len(raw)), b'  ')
        self.assertEqual(len({r.id for r in index.partition}), len(index.partition))

    def test_mutable_input_is_copied_and_bom_whitespace_partition_roundtrips(self):
        source = bytearray(b'\xef\xbb\xbf \r\n\t')
        original = bytes(source)
        index = build(source)
        source[:] = b'changed'
        self.assertEqual(index.raw_bytes, original)
        self.assertEqual(b''.join(index.slice(*row.span_bytes) for row in index.partition), original)
        view = memoryview(bytearray(original))
        self.assertEqual(build_index('012345.txt', 'fixture-v1', sha256(original).hexdigest(), view).raw_bytes,
                         original)

    def test_invalid_utf8_and_invalid_interval_types_are_rejected(self):
        raw = b'plain bytes'
        with self.assertRaises(ValueError):
            build(b'\xc3(')
        index = build(raw)
        with self.assertRaises(ValueError):
            index.slice(True, 2)
        with self.assertRaises(ValueError):
            index.neighborhood(0, 1, before=-1)
        with self.assertRaises(ValueError):
            index.neighborhood(0, 1, after=True)

    def test_historical_query_case_sources_keep_hash_and_reach_expected_annotations(self):
        root = Path('E:/Git/coliee-case-retrieval/data/task1_train_files_2026/cases')
        expected = {
            '024310.txt': '3b86d1f7b2da73d9e7156fbdbeed3805b19b66df1007289a4b362cc9b5d3faed',
            '053591.txt': '3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989',
        }
        for case_id, digest in expected.items():
            path = root / case_id
            if not path.exists():
                self.skipTest(f'Historical source unavailable: {case_id}')
            raw = path.read_bytes()
            self.assertEqual(sha256(raw).hexdigest(), digest)
            index = build_index(case_id, 'historical-source-fixture', digest, raw)
            self.assertEqual(index.raw_bytes, raw)
            self.assertEqual(b''.join(raw[a:b] for a, b in (r.span_bytes for r in index.partition)), raw)
            if case_id == '024310.txt':
                footnotes = [r for r in index.signals if r.kind == 'footnote']
                self.assertTrue(footnotes, 'Expected distant footnote signal')
                self.assertTrue(any(b'footnote 1' in index.slice(*r.span_bytes).lower() for r in footnotes),
                    'Expected query case footnote introduction to be discoverable')
                self.assertTrue(any(b'1.' in index.slice(*r.span_bytes) for r in footnotes),
                    'Expected footnote entry to be discoverable outside the body')
            else:
                self.assertTrue(any(r.kind == 'header' for r in index.signals), 'Expected pre-paragraph header signal')
                self.assertEqual(len(index.paragraph(18)), 1)
                self.assertEqual(len(index.paragraph(21)), 1)


if __name__ == '__main__':
    unittest.main()
