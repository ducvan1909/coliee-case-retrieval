"""Adversarial tests for Q3.1.2 Source Index target resolution."""
from hashlib import sha256
import unittest

from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index
from pipeline_v2.experiments.cm4_q312_review.resolver import resolve_target


def index(raw, case_id='111111.txt'):
    digest = sha256(raw).hexdigest()
    return build_index(case_id, 'q312-fixture-v1', digest, raw), digest


class TargetResolutionTests(unittest.TestCase):
    def test_exact_case_hash_subject_and_unique_marker_locate_metadata_only(self):
        raw = b'Header\r\n[7] The Court considered the issue.\r\n'
        source, digest = index(raw)
        result = resolve_target(source, '111111.txt', digest, '111111.txt', [7])
        expected = [raw.index(b'[7]'), len(raw) - 2]
        self.assertEqual(result['status'], 'LOCATED_METADATA_ONLY')
        self.assertEqual(result['spans'], [expected])
        self.assertFalse(result['content_returned'])

    def test_wrong_case_hash_or_subject_is_unknown(self):
        source, digest = index(b'[3] A source paragraph.')
        cases = (
            ('222222.txt', digest, '111111.txt', 'SOURCE_BINDING_MISMATCH'),
            ('111111.txt', '0' * 64, '111111.txt', 'SOURCE_BINDING_MISMATCH'),
            ('111111.txt', digest, 'third-case.txt', 'SUBJECT_UNKNOWN_OR_OTHER_CASE'),
        )
        for case_id, source_hash, subject, reason in cases:
            with self.subTest(case=case_id, subject=subject):
                result = resolve_target(source, case_id, source_hash, subject, [3])
                self.assertEqual(result['status'], 'UNKNOWN')
                self.assertEqual(result['spans'], [])
                self.assertEqual(result['reason'], reason)
                self.assertFalse(result['content_returned'])

    def test_repeated_paragraph_number_is_ambiguous_without_occurrence_binding(self):
        source, digest = index(b'[18] First occurrence.\r\n[18] Second occurrence.')
        result = resolve_target(source, '111111.txt', digest, '111111.txt', [18])
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertEqual(result['reason'], 'AMBIGUOUS_PARAGRAPH_MARKER')
        self.assertEqual(result['spans'], [])

    def test_paragraph_inside_quote_has_unresolved_ownership(self):
        source, digest = index('[7] The Court quoted “paragraph [3] from another case”.'.encode())
        result = resolve_target(source, '111111.txt', digest, '111111.txt', [7])
        self.assertEqual(result['status'], 'UNKNOWN')
        self.assertEqual(result['reason'], 'QUOTED_TARGET_OWNERSHIP_UNRESOLVED')
        self.assertEqual(result['spans'], [])
        self.assertFalse(result['content_returned'])

    def test_missing_marker_unmarked_source_and_heading_are_not_resolved_as_paragraph(self):
        sources = (
            b'Unmarked body with paragraph 4 mentioned.',
            b'JUGEMENT\r\nReasons for judgment\r\n',
            b'Header: paragraph 9\r\n[2] Actual paragraph.\r\n',
        )
        for raw in sources:
            source, digest = index(raw)
            result = resolve_target(source, '111111.txt', digest, '111111.txt', [4 if b'unmarked' in raw.lower() else 9])
            self.assertEqual(result['status'], 'UNKNOWN')
            self.assertEqual(result['reason'], 'MISSING_PARAGRAPH_MARKER')
            self.assertEqual(result['spans'], [])

    def test_french_paragraph_marker_keeps_original_utf8_byte_offsets(self):
        raw = 'JUGEMENT\r\n[12] L’équité est importante. Voir paragraphes 4-5.\r\n'.encode('utf-8')
        source, digest = index(raw)
        result = resolve_target(source, '111111.txt', digest, '111111.txt', [12])
        self.assertEqual(result['status'], 'LOCATED_METADATA_ONLY')
        self.assertEqual(result['spans'], [[raw.index(b'[12]'), len(raw) - 2]])
        self.assertEqual(raw[slice(*result['spans'][0])], b'[12] L\xe2\x80\x99\xc3\xa9quit\xc3\xa9 est importante. Voir paragraphes 4-5.')
        self.assertFalse(result['content_returned'])

    def test_invalid_or_duplicate_requested_markers_fail_closed(self):
        source, digest = index(b'[1] First.\r\n[2] Second.')
        for paragraphs, reason in (([], 'UNRESOLVED_PARAGRAPH_RANGE'),
                                   ([1, 1], 'DUPLICATE_REQUESTED_MARKER'),
                                   ([999], 'MISSING_PARAGRAPH_MARKER'),
                                   (['1'], 'UNRESOLVED_PARAGRAPH_RANGE')):
            with self.subTest(paragraphs=paragraphs):
                result = resolve_target(source, '111111.txt', digest, '111111.txt', paragraphs)
                self.assertEqual(result['status'], 'UNKNOWN')
                self.assertEqual(result['reason'], reason)
                self.assertEqual(result['spans'], [])
                self.assertFalse(result['content_returned'])


if __name__ == '__main__':
    unittest.main()
