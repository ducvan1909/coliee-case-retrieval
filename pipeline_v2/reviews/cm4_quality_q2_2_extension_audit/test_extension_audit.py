"""Independent behavioral checks for the Q2.2 source-region audit."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
AUDIT = Path(__file__).with_name('audit_regions.py')
FIXTURE = Path(__file__).parent / 'fixtures' / 'fixtures.json'
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('q22_extension_audit_regions', AUDIT)
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index
from pipeline_v2.experiments.context_manager_v2 import case_identity_profile as identity

FIXTURE_SHA256 = '22898e41927bbd857918993dbc73d4957ed9bd7a689f3f123f267e6641a96860'
RECOGNIZED_REGIONS_SHA256 = '0bde20806fbcb2b570225fcf94d38982dcc852d7f2027bd8a5ea3bb6bbdaefac'
Q22_EXTRACTOR_SHA256 = '67716af5260140ab17b4782c000fe115b902e0fb60c1a7159fa1797540da4b24'


def fixtures():
    return json.loads(FIXTURE.read_text(encoding='utf-8'))


def make_index(case):
    raw = case['raw_text'].encode('utf-8')
    return build_index(case['case_id'], case['source_version'], hashlib.sha256(raw).hexdigest(), raw)


class ExtensionAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = fixtures()
        cls.cases = {row['id']: row for row in cls.manifest['cases']}

    def test_locked_fixture_digest_and_exact_utf8_byte_expectations(self):
        self.assertEqual(hashlib.sha256(FIXTURE.read_bytes()).hexdigest(), FIXTURE_SHA256)
        all_subjects = set()
        for case in self.manifest['cases']:
            raw = case['raw_text'].encode('utf-8')
            self.assertIn(case['source_role'], ('query case', 'candidate case'))
            for expected in case['expected']:
                start, end = expected['span_bytes']
                self.assertLess(start, end, expected['id'])
                self.assertEqual(raw[start:end].decode('utf-8'), expected['source_text'], expected['id'])
                all_subjects.add(expected['subject'])
        self.assertTrue({'own_current', 'reviewed_or_lower_court', 'administrative',
                         'cited_third_case', 'party_statement', 'ambiguous'} <= all_subjects)

    def test_frozen_production_extractor_digest_and_audit_uses_same_values(self):
        self.assertEqual(audit.extractor_digest(), Q22_EXTRACTOR_SHA256)
        case = self.cases['en_mixed_001']
        raw = case['raw_text'].encode('utf-8')
        expected_hash = hashlib.sha256(raw).hexdigest()
        profile = identity.build_profile(case['case_id'], case['source_role'],
            case['source_version'], expected_hash, raw)
        audited = audit.audit_source(case['case_id'], case['source_role'],
            case['source_version'], expected_hash, raw)
        self.assertEqual(audited['baseline_fields'], profile.to_dict()['fields'])
        self.assertEqual(audited['extractor_sha256'], Q22_EXTRACTOR_SHA256)
        self.assertEqual(audited['interpretation'], 'access_only_not_new_extracted_values')

    def test_selection_is_annotation_blind_and_tested_after_selection(self):
        case = self.cases['en_mixed_001']
        index = make_index(case)
        baseline = audit.select_regions(index)
        # Expected annotations are deliberately never passed into the selector API.
        signature = __import__('inspect').signature(audit.select_policy)
        self.assertEqual(tuple(signature.parameters), ('index', 'name'))
        annotations = case['expected']
        changed = [dict(item, subject='ambiguous', span_bytes=[0, 1]) for item in annotations]
        self.assertNotEqual(annotations, changed)
        self.assertEqual(audit.select_regions(index), baseline)
        result = audit.audit_source(case['case_id'], 'query case', case['source_version'],
            hashlib.sha256(case['raw_text'].encode('utf-8')).hexdigest(), case['raw_text'].encode('utf-8'))
        rows = audit.score_expectations(result, annotations)
        self.assertEqual(len(rows), len(annotations) * len(audit.POLICIES))
        self.assertEqual(len(audit.score_expectations(result, changed)), len(rows))

    def test_span_union_has_no_double_count_and_all_boundaries_are_utf8(self):
        for case in self.manifest['cases']:
            index = make_index(case)
            for selection in audit.select_regions(index).values():
                spans = selection['spans']
                self.assertEqual(spans, audit.union_spans(spans))
                self.assertEqual(selection['unique_bytes'], sum(end-start for start, end in spans))
                self.assertLessEqual(selection['unique_bytes'], len(case['raw_text'].encode('utf-8')))
                for start, end in spans:
                    self.assertEqual(index.slice(start, end).decode('utf-8').encode('utf-8'),
                                     index.slice(start, end))
            for expected in case['expected']:
                start, end = expected['span_bytes']
                self.assertEqual(index.slice(start, end).decode('utf-8'), expected['source_text'])

    def test_overlap_and_mid_codepoint_invalid_spans_are_not_silently_accepted(self):
        case = self.cases['fr_suppressed_002']
        index = make_index(case)
        # The French accented bytes make a codepoint-interior offset test meaningful.
        encoded = case['raw_text'].encode('utf-8')
        pos = encoded.index('É'.encode('utf-8'))
        with self.assertRaises((ValueError, UnicodeDecodeError)):
            index.slice(pos + 1, pos + 2).decode('utf-8')
        merged = audit.union_spans([[0, 8], [5, 13], [13, 16], [30, 31]])
        self.assertEqual(merged, [[0, 16], [30, 31]])
        self.assertEqual(sum(b-a for a, b in merged), 17)

    def test_missing_paragraph_marker_fallback_is_explicit_and_no_cues_are_reported(self):
        raw = b'No structural marker here.'
        digest = hashlib.sha256(raw).hexdigest()
        index = build_index('990007.txt', 'fixture-negative-v1', digest, raw)
        selected = audit.select_policy(index, 'header_first')
        self.assertEqual(selected['first_paragraph_fallback'],
                         'first_nonwhitespace_partition_not_semantic_paragraph')
        self.assertTrue(selected['missing_paragraph_marker'])
        self.assertTrue(selected['missing_ending_cue'])
        self.assertTrue(selected['missing_footnote_cue'])

    def test_candidate_party_pairs_are_fixed_scenarios_not_identity_verdicts(self):
        pairs = {row['id']: row for row in self.manifest['party_comparisons']}
        self.assertEqual(pairs['same_p0_incremental_party_fact']['left'], 'party_pair_base')
        left = self.cases['party_pair_base']
        right = self.cases['party_pair_variant']
        self.assertEqual(left['raw_text'].replace('Cedar Logistics Inc.', 'Cobalt Freight Inc.'),
                         right['raw_text'])
        self.assertIn('partial_suppression_abstain', pairs)
        self.assertIn('shared_common_party_unsafe', pairs)
        self.assertFalse({'gold', 'prediction', 'verdict'} &
                         {str(key).lower() for key in self.manifest})

    def test_cohort_b_marked_regions_and_party_context_are_frozen(self):
        path = FIXTURE.parent / 'recognized_regions.json'
        content = path.read_bytes()
        self.assertEqual(hashlib.sha256(content).hexdigest(), RECOGNIZED_REGIONS_SHA256)
        cohort = json.loads(content.decode('utf-8'))
        self.assertEqual(cohort['cohort'],
            'B; synthetic coverage supplement added after primary coverage inspection; not held-out precision evidence')
        cases = {row['id']: row for row in cohort['cases']}
        self.assertEqual(set(cases), {'en_marked_regions', 'fr_marked_regions',
                                      'party_context_left', 'party_context_right'})
        for case in cases.values():
            self.assertRegex(case['case_id'], r'^\d{6}\.txt$')
            self.assertIn(case['source_role'], ('query case', 'candidate case'))
            raw = case['raw_text'].encode('utf-8')
            for expected in case['expected']:
                start, end = expected['span_bytes']
                self.assertEqual(raw[start:end].decode('utf-8'), expected['source_text'])
            index = make_index(case)
            for selection in audit.select_regions(index).values():
                spans = selection['spans']
                self.assertEqual(spans, audit.union_spans(spans))
                self.assertEqual(selection['unique_bytes'], sum(b-a for a, b in spans))
                self.assertLessEqual(selection['unique_bytes'], len(raw))
        for ident in ('en_marked_regions', 'fr_marked_regions'):
            case = cases[ident]
            self.assertIn('[1]', case['raw_text'])
            self.assertIn('[2]', case['raw_text'])
            covered = {(e['region'], e['subject']) for e in case['expected']}
            for required in (('header', 'own_current'), ('first_paragraph', 'own_current'),
                             ('body', 'own_current'), ('body', 'quoted_other_judge'),
                             ('judgment', 'own_current'), ('signature', 'own_current'),
                             ('footer', 'administrative'), ('footnote', 'own_current'),
                             ('footnote', 'cited_third_case'), ('body', 'reviewed_or_lower_court')):
                self.assertIn(required, covered, (ident, required))
        pair = cohort['party_comparisons'][0]
        self.assertTrue(pair['context_required'])
        self.assertEqual(pair['common_party_string'], 'Orion Services Ltd.')
        self.assertNotEqual(cases[pair['left']]['party_facts'][0]['role'],
                            cases[pair['right']]['party_facts'][0]['role'])


if __name__ == '__main__':
    unittest.main()
