"""Independent presentation/boundary checks runnable without native packages.

These exercise the actual stdlib-only production module; they do not mock or
replace jsonschema/rpds, and do not establish integrated schema/runtime parity.
Run directly with the project's .venv Python when integration imports are blocked.
"""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest

MODULE = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'survey_budget.py'))


def packet(remote_count=0):
    return {'query_id': 'A', 'excerpts': [
        {'case_id': 'A', 'span_bytes': [100, 120]},
        {'case_id': 'B', 'span_bytes': [9000, 9010]}],
        'last_action_feedback': {'next_options': ['read'],
            'tool_repair': {'fallback': 'single_assessment'}, 'blocker': 'missing speaker'},
        'm6': {'a_paragraphs': {'support': {'span_bytes': [150, 170]}},
            'settled_source_spans': [[0, 10], [10, 20], [101, 104], [105, 109], [155, 160]] +
                [[2000+i*3, 2001+i*3] for i in range(remote_count)],
            'survey_browser': {'needs': {'items': {'need': {'status': 'approved',
                'preview': 'A' * 320, 'preview_truncated': False, 'members': ['m1', 'm2'],
                'stable_source_id': 'stable', 'decision_revision': 8}},
                'selected_group_root': {'source_need_ref': 'root', 'preview': 'root',
                                       'members': ['r1', 'r2', 'r3']}}},
            'source_context_request': {'status': 'pending', 'paragraph_handle': 'p',
                'target_span': [100, 120], 'evidence_span': [100, 110],
                'reason': 'speaker unclear', 'blocker': 'missing preceding text',
                'evidence_binding': 'host-only', 'replacement_context_parents': ['internal']}}}


class SurveyBudgetStandaloneAcceptance(unittest.TestCase):
    def test_history_outside_active_and_support_windows_does_not_grow_interval_list(self):
        small, large = packet(10), packet(1000)
        MODULE['project'](small)
        MODULE['project'](large)
        self.assertEqual(small['m6']['settled_source_spans'], [[101, 104], [105, 109], [155, 160]])
        self.assertEqual(large['m6']['settled_source_spans'], small['m6']['settled_source_spans'])
        self.assertEqual(large['m6']['settled_source_summary']['bytes'], 1032)
        self.assertEqual(large['m6']['settled_source_summary']['interval_count'], 1004)

    def test_union_does_not_screen_holes_or_mutate_source_intervals(self):
        spans = [[8, 10], [1, 3], [3, 5], [9, 12], [7, 7]]
        old = deepcopy(spans)
        self.assertEqual(MODULE['union'](spans), [[1, 5], [8, 12]])
        self.assertEqual(spans, old)

    def test_preview_is_explicitly_truncated_and_status_root_counts_preserved(self):
        payload = packet()
        MODULE['project'](payload)
        needs = payload['m6']['survey_browser']['needs']
        row = needs['items']['need']
        self.assertEqual(row['status'], 'approved')
        self.assertEqual(row['preview'], 'A' * 96)
        self.assertTrue(row['preview_truncated'])
        self.assertEqual(row['member_count'], 2)
        self.assertEqual(needs['selected_group_root']['member_count'], 3)
        self.assertEqual(needs['selected_group_root']['source_need_ref'], 'root')

    def test_projection_is_idempotent_and_keeps_repair_context_blocker(self):
        payload = packet()
        MODULE['project'](payload)
        first = deepcopy(payload)
        MODULE['project'](payload)
        self.assertEqual(first, payload)
        self.assertEqual(payload['last_action_feedback']['tool_repair']['fallback'], 'single_assessment')
        self.assertEqual(payload['last_action_feedback']['blocker'], 'missing speaker')
        request = payload['m6']['source_context_request']
        self.assertEqual(request['target_span'], [100, 120])
        self.assertEqual(request['reason'], 'speaker unclear')
        self.assertNotIn('evidence_binding', request)

    def test_budget_fragment_is_not_treated_as_a_complete_short_remainder(self):
        raw = b'The court examined the legal issue and decided it.'
        self.assertEqual(MODULE['prefix_ends'](raw, 0, 1, logical_scope=[0, len(raw)]), [])
        raw = b'Yes.'
        self.assertEqual(MODULE['prefix_ends'](raw, 0, len(raw), logical_scope=[0, len(raw)]), [4])

    def test_case_name_and_court_abbreviations_do_not_create_false_sentence_boundaries(self):
        for value, abbreviation in [
            ('The court follows Smith v. Jones. This rule governs the dispute.', ' v.'),
            ('The court cited 2001 F.C. 42. This rule governs the dispute.', ' F.C.'),
            ('The court cited Smith Inc. for this rule. A second issue follows.', ' Inc.')]:
            raw = value.encode()
            ends = MODULE['prefix_ends'](raw, 0, len(raw), logical_scope=[0, len(raw)])
            false_end = len(value[:value.index(abbreviation)+len(abbreviation)].encode())
            self.assertNotIn(false_end, ends)
            self.assertIn(len(raw), ends)

    def test_unicode_boundaries_and_complete_short_unicode_source(self):
        value = 'Tòa án đã xét đủ chứng cứ. Quyết định có hiệu lực.'
        raw = value.encode('utf-8')
        ends = MODULE['prefix_ends'](raw, 0, len(raw), logical_scope=[0, len(raw)])
        self.assertEqual(ends, sorted(set(ends), reverse=True))
        self.assertIn(len('Tòa án đã xét đủ chứng cứ.'.encode('utf-8')), ends)
        for end in ends:
            raw[:end].decode('utf-8')
        tiny = 'Ừ.'.encode('utf-8')
        self.assertEqual(MODULE['prefix_ends'](tiny, 0, len(tiny), logical_scope=[0, len(tiny)]), [len(tiny)])


if __name__ == '__main__':
    unittest.main()
