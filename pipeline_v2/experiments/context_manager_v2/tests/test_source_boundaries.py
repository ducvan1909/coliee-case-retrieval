"""Source boundary regressions, including the real 053591 reporter break."""
from hashlib import sha256
from pathlib import Path
import unittest

from pipeline_v2.experiments.context_manager_v2.source_boundaries import BoundaryIndex


ROOT = Path(__file__).resolve().parents[4]
SOURCE = ROOT / 'data/task1_train_files_2026/cases/053591.txt'


class SourceBoundariesTests(unittest.TestCase):
    def test_real_case_keeps_reporter_periods_inside_one_segment(self):
        if not SOURCE.exists():
            self.skipTest('Original 053591 source is unavailable')
        raw = SOURCE.read_bytes()
        index = BoundaryIndex(raw)
        digest = sha256(raw).hexdigest()
        self.assertEqual(index.source_hash, digest)
        # Preserve source paragraph [25], including its unusual CRLF split.
        start = raw.index(b'[25]')
        end = raw.index(b'[26]', start)
        spans = index.segment_spans(start, end)
        reporter_start = raw.index(b'D.L\r\n.\r\nR (4th', start, end)
        reporter_end = raw.index(b'139', reporter_start, end) + 3
        self.assertTrue(any(a <= reporter_start and reporter_end <= b for a, b in spans))
        self.assertEqual(b''.join(raw[a:b] for a, b in spans), raw[start:end])

    def test_1024_soft_target_ends_at_sentence_and_preserves_utf8(self):
        raw = ('Évidence and a long factual clause. Another factual statement. ' * 40 + 'Final sentence.').encode()
        index = BoundaryIndex(raw)
        end = index.window_end(0, len(raw), 1024)
        self.assertGreater(end, 0)
        self.assertLessEqual(end, 1024)
        self.assertTrue(raw[:end].decode('utf-8').endswith('. '))

    def test_unbroken_long_sentence_has_bounded_clause_then_word_progress_points(self):
        raw = ('A long clause with careful conditions; and a second clause ' + 'word ' * 1000 + 'tail.').encode()
        index = BoundaryIndex(raw)
        self.assertEqual(index.ends(0, len(raw)), [len(raw)])
        fragmented = index.ends(0, len(raw), fragments=True)
        self.assertTrue(fragmented)
        self.assertGreater(max(fragmented), 0)
        self.assertTrue(all(raw[:end].decode('utf-8') for end in fragmented))
        self.assertTrue(index.flags(1, fragmented[0], [0, len(raw)])['missing_prefix'])

    def test_common_legal_abbreviations_decimals_and_initials_are_not_sentence_cuts(self):
        raw = b'Dr. Smith considered s. 7 and 1.25. J. Doe quoted para. 4. Next sentence follows.'
        index = BoundaryIndex(raw)
        chunks = [raw[a:b].decode() for a, b in index.segment_spans(0, len(raw))]
        self.assertEqual(len(chunks), 3)
        self.assertIn('Dr. Smith', chunks[0])
        self.assertIn('s. 7 and 1.25.', chunks[0])
        self.assertIn('J. Doe quoted para. 4.', chunks[1])
        self.assertTrue(chunks[2].startswith('Next sentence'))


if __name__ == '__main__':
    unittest.main()
