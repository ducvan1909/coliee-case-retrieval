"""Structural automatic-evidence tests; none asserts legal identity or gold labels."""
from hashlib import sha256
from types import SimpleNamespace
import unittest

from pipeline_v2.agent_harness.contracts import SourceExcerpt, HarnessError
from pipeline_v2.agent_harness.evidence import SourceDrift
from pipeline_v2.experiments.cm4_citation_last.evidence import automatic_evidence


class _Engine:
    def __init__(self, a, b):
        self.raw = {'A.txt': a, 'B.txt': b}
        self.harness = SimpleNamespace(identity=SimpleNamespace(
            query_id='A.txt', query_source_hash=sha256(a).hexdigest()))
        self.store = SimpleNamespace(raw_reader=self.raw.__getitem__)


def _span(raw, value):
    start = raw.index(value)
    return [start, start + len(value)]


def _case(a, b, anchor, hit=b'hit'):
    engine = _Engine(a, b)
    query = {'hits': [{'case_id': 'B.txt', 'source_hash': sha256(b).hexdigest(),
                       'span_bytes': _span(b, hit)}],
             'source_need': {'a_anchor': {'span_bytes': _span(a, anchor)}, 'a_supports': []}}
    return engine, query


class AutomaticEvidenceTests(unittest.TestCase):
    def test_pointer_comes_from_original_anchor_not_own_A_marker(self):
        a = b'[2]\nA discusses the issue and cites the authority at para. 17.\n[17]\nA own text.\n'
        b = b'header\n[17]\nB paragraph body.\n[18]\nother\nhit\n'
        engine, query = _case(a, b, b'A discusses the issue and cites the authority at para. 17.')
        packet = automatic_evidence(engine, query, 'B.txt')
        pointers = packet['metadata']['pointers']
        self.assertEqual([row['number'] for row in pointers], [17])
        self.assertTrue(all(row['a_span_bytes'][0] >= packet['metadata']['original_A_anchor'][0]
                            and row['a_span_bytes'][1] <= packet['metadata']['original_A_anchor'][1]
                            for row in pointers))
        self.assertTrue(any(row['kind'] == 'B_literal_pointer_block'
                            and row.get('pointer', {}).get('number') == 17
                            for row in packet['metadata']['targets']))
        self.assertTrue(all(row.get('semantic_status') == 'unverified' for row in pointers))

    def test_duplicate_literal_paragraphs_are_both_exposed_without_identity_claim(self):
        a = b'A cites this authority at para. 7.'
        b = b'[7]\nfirst content\n[7]\nsecond content\nhit\n'
        engine, query = _case(a, b, a)
        packet = automatic_evidence(engine, query, 'B.txt')
        rows = [row for row in packet['metadata']['targets']
                if row['kind'] == 'B_literal_pointer_block']
        self.assertEqual([row['occurrence'] for row in rows], [1, 2])
        self.assertNotEqual(rows[0]['requested_span_bytes'], rows[1]['requested_span_bytes'])
        self.assertIn('no semantic attribution', packet['metadata']['limits'])

    def test_missing_pointer_marker_is_reported_and_small_B_source_is_literal_context(self):
        a = b'A cites that authority at para. 9.'
        b = b'header\n[1]\nsmall source\nhit\n'
        engine, query = _case(a, b, a)
        packet = automatic_evidence(engine, query, 'B.txt')
        pointer = packet['metadata']['pointers'][0]
        self.assertEqual(pointer['status'], 'marker_not_found')
        whole = [row for row in packet['metadata']['targets']
                 if row['kind'] == 'B_whole_small_source_after_absent_pointer']
        self.assertEqual(len(whole), 1)
        self.assertEqual(whole[0]['requested_span_bytes'], [0, len(b)])
        covered = sorted(row['span_bytes'] for row in packet['rows'] if row['case_id'] == 'B.txt')
        cursor = 0
        for lo, hi in covered:
            self.assertLessEqual(lo, cursor)
            cursor = max(cursor, hi)
        self.assertEqual(cursor, len(b))
        self.assertEqual(whole[0]['side'], 'B')

    def test_ranges_remain_unresolved_and_are_not_treated_as_explicit_targets(self):
        a = b'A cites the source at paras. 7-9.'
        b = b'[7]\ncontent\n[8]\ncontent\nhit\n'
        engine, query = _case(a, b, a)
        packet = automatic_evidence(engine, query, 'B.txt')
        self.assertEqual(packet['metadata']['pointers'][0]['status'], 'unsupported_range_or_list')
        self.assertFalse(any(row['kind'] == 'B_literal_pointer_block'
                             for row in packet['metadata']['targets']))

    def test_provenance_hashes_and_utf8_offsets_match_original_source_bytes(self):
        a = 'A é cites B at para. 3.'.encode('utf-8')
        b = 'head\n[3]\nβ body\nhit'.encode('utf-8')
        anchor = 'A é cites B at para. 3.'.encode('utf-8')
        engine, query = _case(a, b, anchor, b'hit')
        packet = automatic_evidence(engine, query, 'B.txt')
        by_ref = {row['ref']: row for row in packet['rows']}
        for target in packet['metadata']['targets']:
            if 'ref' not in target:
                continue
            row = by_ref[target['ref']]
            raw = engine.raw[row['case_id']]
            start, end = row['span_bytes']
            text = raw[start:end]
            self.assertEqual(row['source_hash'], sha256(raw).hexdigest())
            self.assertEqual(row['text'].encode('utf-8'), text)
            self.assertEqual(row['text_sha256'], sha256(text).hexdigest())
            self.assertEqual(row['provenance']['extraction_method'],
                             packet['metadata']['version'])
            self.assertEqual(row['provenance']['semantic_status'], 'unverified')

    def test_source_drift_and_invalid_utf8_offsets_fail_closed(self):
        a = b'A cites B at para. 3.'
        b = b'[3]\nhit\n'
        engine, query = _case(a, b, a)
        engine.raw['B.txt'] = b + b'drift'
        with self.assertRaises(SourceDrift):
            automatic_evidence(engine, query, 'B.txt')

        utf8 = 'A é cites B at para. 3.'.encode('utf-8')
        engine, query = _case(utf8, b, utf8)
        query['source_need']['a_anchor']['span_bytes'] = [2, 3]
        with self.assertRaises(HarnessError):
            automatic_evidence(engine, query, 'B.txt')

    def test_caps_keep_originals_and_report_supplemental_omissions(self):
        refs = ' '.join(f'para. {n}.' for n in range(1, 32)).encode()
        a = b'A cites these authorities: ' + refs
        blocks = b''.join(f'[{n}]\n'.encode() + b'x' * 1200 + b'\n' for n in range(1, 32))
        b = blocks + b'hit'
        engine, query = _case(a, b, refs)
        packet = automatic_evidence(engine, query, 'B.txt')
        metadata = packet['metadata']
        self.assertTrue(metadata['omitted_targets'])
        self.assertEqual(metadata['original_A_anchor'], _span(a, refs))
        self.assertEqual(metadata['original_B_hits'], [_span(b, b'hit')])
        self.assertTrue(all(row.get('reason') in ('target_cap', 'supplement_byte_cap')
                            for row in metadata['omitted_targets']))
        self.assertLessEqual(metadata['supplement_bytes']['A'], metadata['caps']['A'])
        self.assertLessEqual(metadata['supplement_bytes']['B'], metadata['caps']['B'])
        self.assertFalse(any(key in metadata for key in ('complete_coverage', 'coverage_complete')))


if __name__ == '__main__':
    unittest.main()
