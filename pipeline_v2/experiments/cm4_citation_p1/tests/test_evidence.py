"""Synthetic format/coverage checks, not legal citation correctness tests."""
from copy import deepcopy
import unittest

from pipeline_v2.experiments.cm4_citation_p1 import evidence


def row(ref, case, raw, left, right):
    return {'ref': ref, 'case_id': case, 'span_bytes': [left, right],
            'text': raw[left:right].decode('utf-8'), 'provenance': {'source_label': 'format fixture'},
            'structure': []}


def payload(a, b, a_span, b_span):
    return {'excerpts': [row('a', 'A', a, *a_span), row('b', 'B', b, *b_span)],
            'current_payload_source_refs': ['a', 'b'], 'unchanged_fixture': {'value': 'keep'},
            'm6': {'identity_check': {'roles': {'a_refs': ['a'],
                    'b_identity_refs': ['b'], 'b_rule_refs': ['b']}}}}


class EvidenceTests(unittest.TestCase):
    def test_union_and_subtraction_cover_exact_new_bytes_without_duplicate_original_bytes(self):
        a, b = b'a' * 8000, b'b' * 8000
        original = payload(a, b, [2000, 2200], [4000, 4300])
        original['excerpts'].append(row('b2', 'B', b, 4200, 4500))
        original['current_payload_source_refs'].append('b2')
        original['m6']['identity_check']['roles']['b_rule_refs'].append('b2')
        before = deepcopy(original)
        result, audit = evidence.expand(original, {'A': a, 'B': b})
        self.assertEqual(original, before)
        self.assertEqual(result['excerpts'][:3], original['excerpts'])
        self.assertEqual(result['unchanged_fixture'], original['unchanged_fixture'])
        added = result['excerpts'][3:]
        seen = set()
        for item in added:
            left, right = item['span_bytes']
            points = {(item['case_id'], n) for n in range(left, right)}
            self.assertFalse(points & seen)
            seen |= points
            for prior in original['excerpts']:
                if item['case_id'] == prior['case_id']:
                    self.assertFalse(max(left, prior['span_bytes'][0]) < min(right, prior['span_bytes'][1]))
        expected_a = set(range(800, 3400)) - set(range(2000, 2200))
        expected_b = set(range(2800, 5700)) - set(range(4000, 4500))
        self.assertEqual(seen, {('A', n) for n in expected_a} | {('B', n) for n in expected_b})
        self.assertEqual(result, evidence.expand(original, {'A': a, 'B': b})[0])
        self.assertEqual(audit['coverage_status'], 'offline_plan_not_historical_or_model_receipt')

    def test_utf8_windows_keep_literal_bytes_and_role_boundaries(self):
        a = ('éα中' * 1800).encode()
        b = ('ôβ文' * 1800).encode()
        original = payload(a, b, [1400, 1540], [2100, 2240])
        result, audit = evidence.expand(original, {'A': a, 'B': b})
        for item in result['excerpts']:
            raw = {'A': a, 'B': b}[item['case_id']]
            self.assertEqual(item['text'].encode(), raw[slice(*item['span_bytes'])])
        self.assertEqual(len({r['ref'] for r in result['excerpts']}), len(result['excerpts']))
        for record in audit['supplemental_planned_delivery']:
            self.assertEqual(record['source_hash'], evidence.digest({'A': a, 'B': b}[record['case_id']]))
            self.assertTrue(record['original_refs'])

    def test_bare_A_heading_and_new_context_pointer_do_not_trigger_B_pointer_reads(self):
        a = b'earlier at para. 99\n' + b'x' * 2000 + b'\n[78]\noriginal fragment\n' + b'x' * 2500
        b = b'[1]\n' + b'z' * 6000 + b'\n[99]\nunselected marker\n'
        at = a.index(b'[78]')
        original = payload(a, b, [at, at + 20], [0, 30])
        # Put an unseen pointer inside the expansion, still outside original.
        a = a[:at - 40] + b'at para. 99' + a[at - 29:]
        original = payload(a, b, [at, at + 20], [0, 30])
        _, audit = evidence.expand(original, {'A': a, 'B': b})
        self.assertEqual(audit['literal_pointers'], [])
        self.assertFalse(any(r['purpose'] == 'literal_A_pointer_B_marker_unverified'
                             for r in audit['requested_spans']))

    def test_explicit_pointer_can_open_quoted_B_marker_without_promoting_identity_role(self):
        a = b'original at para. 17 only'
        b = b'[1]\n' + b'x' * 5000 + b'\n"[17] quoted marker\n' + b'y' * 5000
        original = payload(a, b, [0, len(a)], [0, 30])
        result, audit = evidence.expand(original, {'A': a, 'B': b})
        requests = [r for r in audit['requested_spans']
                    if r['purpose'] == 'literal_A_pointer_B_marker_unverified']
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]['role'], 'b_rule_refs')
        pointer_refs = {r['ref'] for r in audit['supplemental_planned_delivery']
                        if 'literal_A_pointer_B_marker_unverified' in r['purposes']}
        self.assertTrue(pointer_refs)
        self.assertFalse(pointer_refs & set(result['m6']['identity_check']['roles']['b_identity_refs']))

    def test_missing_and_unsupported_pointer_lists_are_explicitly_logged(self):
        a = b'at para. 17; at paras. 2-4; at paras. 5 and 6'
        b = b'[1]\n' + b'x' * 5000
        _, audit = evidence.expand(payload(a, b, [0, len(a)], [0, 30]), {'A': a, 'B': b})
        self.assertEqual([p['number'] for p in audit['literal_pointers']], [17])
        self.assertTrue(any(r['reason'] == 'no_literal_B_marker' for r in audit['unfulfilled']))
        unsupported = [r for r in audit['unfulfilled'] if r['reason'] == 'unsupported_pointer_range_or_list']
        self.assertEqual(len(unsupported), 2)


if __name__ == '__main__':
    unittest.main()
