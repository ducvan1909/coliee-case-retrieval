"""Adversarial contract tests for label-free Q3.1.3 diagnostics."""
from copy import deepcopy
from hashlib import sha256
import unittest

from pipeline_v2.experiments.cm4_q312_review.adapter import VERSION as Q312_VERSION, analyze_export as q312_export
from pipeline_v2.experiments.cm4_q313_review.adapter import analyze_export, digest, evaluate_locked, lock_analysis


def fixture(*, visible=True, grant=True, delivered=False, fully_visible=False):
    raw = b'Title: Candidate\r\n[1] TARGET BODY MUST NOT LEAK.\r\n[2] This judgment cites paragraph 1.'
    target = b'[2] This judgment cites paragraph 1.'
    start = 0 if fully_visible or not visible else raw.index(target)
    excerpt = raw if fully_visible else target if visible else b'Title: Candidate\r\n'
    source_hash, payload = sha256(raw).hexdigest(), 'c' * 64
    episode = {
        'episode_id': 'synthetic-1', 'query_case_id': '000001.txt',
        'candidate_case_id': '000002.txt', 'need_id': 'need-1', 'request_id': 'request-1',
        'cutoff_seq': 10,
        'provenance': {'ledger_sha256': 'a' * 64, 'manifest_sha256': 'b' * 64,
                       'payload_sha256': payload},
        'evidence': [{'ref': 'visible-c', 'role': 'candidate_case', 'case_id': '000002.txt',
                      'source_hash': source_hash, 'span_bytes': [start, start + len(excerpt)],
                      'text': excerpt.decode(), 'visible_at_seq': 9}],
        'grants': [], 'human_signals': [], 'extra_grants': [], 'grant_assessments': [],
        'targets': [{'ref': 'visible-c', 'role': 'candidate_case', 'case_id': '000002.txt',
                     'source_hash': source_hash, 'subject_case_id': '000002.txt',
                     'paragraphs': [1], 'signal': 'pinpoint_outside_excerpt',
                     'origin': 'HUMAN_DECLARED'}],
    }
    if grant:
        episode['extra_grants'] = [{
            'id': 'g1', 'role': 'candidate_case', 'case_id': '000002.txt',
            'source_hash': source_hash, 'actions': ['read_source'], 'span_bytes': [0, len(raw)],
            'episode_id': 'synthetic-1', 'need_id': 'need-1', 'provenance': 'LOG_OBSERVED',
            'valid_from_seq': 5, 'valid_through_seq': 10, 'evidence_ref': 'visible-c',
            'origin_proof': {'kind': 'FROZEN_TOOL_SCHEMA_ENUM',
                             'tool': 'read_passage_attribution', 'target_ref': 'bounded-option',
                             'payload_sha256': payload},
        }]
    export = {'version': Q312_VERSION, 'episodes': [episode]}
    outputs = q312_export(export, {'000002.txt': raw})
    delivery = []
    if grant and delivered:
        delivery = [{'episode_id': 'synthetic-1', 'request_id': 'request-1', 'need_id': 'need-1',
                     'role': 'candidate_case', 'case_id': '000002.txt', 'source_hash': source_hash,
                     'grant_id': 'g1', 'span_bytes': [0, len(raw)], 'cutoff_seq': 10,
                     'proof': {'kind': 'FROZEN_READING_OPTION_FLAGS', 'target_ref': 'bounded-option',
                               'tool': 'read_passage_attribution', 'payload_sha256': payload,
                               'currently_visible': False, 'previously_delivered': True}}]
    bindings = {'input_sha256': digest(export), 'q312_output_sha256': digest(outputs)}
    if delivery:
        bindings['delivery_sha256'] = digest(delivery)
    return export, outputs, bindings, delivery, raw


def analyze(**kwargs):
    export, outputs, bindings, delivery, _ = fixture(**kwargs)
    return analyze_export(export, outputs, bindings,
                          delivery if 'delivery_sha256' in bindings else None)


class Q313ContractTests(unittest.TestCase):
    def test_hash_binding_rejects_changed_input_and_changed_q312_output(self):
        export, outputs, bindings, _, _ = fixture()
        changed = deepcopy(export)
        changed['episodes'][0]['request_id'] = 'other'
        with self.assertRaises(ValueError):
            analyze_export(changed, outputs, bindings)
        changed = deepcopy(outputs)
        changed[0]['advisory']['verdict'] = 'cites_B'
        rebound = {'input_sha256': digest(export), 'q312_output_sha256': digest(changed)}
        with self.assertRaises(ValueError):
            analyze_export(export, changed, rebound)

    def test_gold_future_and_annotation_inputs_are_rejected_even_if_rehashed(self):
        for key in ('gold_label', 'future_verdict', 'verdict', 'annotations'):
            export, outputs, _, _, _ = fixture()
            export['episodes'][0][key] = 'synthetic'
            binding = {'input_sha256': digest(export), 'q312_output_sha256': digest(outputs)}
            with self.subTest(key=key), self.assertRaises(ValueError):
                analyze_export(export, outputs, binding)

    def test_future_fields_nested_in_frozen_output_are_rejected(self):
        for path in ('cue', 'resolution', 'classification', 'advisory'):
            export, outputs, _, _, _ = fixture()
            target = outputs[0]['advisory'] if path == 'advisory' else outputs[0]['stages'][0].get(path)
            if target is None:
                continue
            target['future_verdict'] = 'synthetic'
            binding = {'input_sha256': digest(export), 'q312_output_sha256': digest(outputs)}
            with self.subTest(path=path), self.assertRaises(ValueError):
                analyze_export(export, outputs, binding)

    def test_suggestion_is_bounded_advisory_and_never_returns_ungranted_text(self):
        export, outputs, bindings, _, raw = fixture()
        result = analyze_export(export, outputs, bindings)
        self.assertEqual(result['mode'], 'ADVISORY_ONLY')
        self.assertFalse(result['runtime_authority'])
        self.assertNotIn('TARGET BODY MUST NOT LEAK', repr(result))
        self.assertTrue(all(row['span_bytes'][1] <= len(raw) for row in result['suggestion_rows']))
        self.assertTrue(all(row['purpose'] == 'CONTEXT_ONLY_NOT_PARAGRAPH_AUTHORITY'
                            for row in result['suggestion_rows']))
        self.assertTrue(all(row['usefulness'] == 'UNASSESSED' for row in result['suggestion_rows']))

    def test_missing_grant_never_returns_candidate_bytes(self):
        result = analyze(visible=True, grant=False)
        self.assertEqual(result['suggestion_rows'], [])
        self.assertNotIn('TARGET BODY MUST NOT LEAK', repr(result))

    def test_delivery_proof_creates_already_read_only_when_bound(self):
        result = analyze(visible=False, grant=True, delivered=True)
        self.assertTrue(result['cue_rows'])
        # The source tool was read before, but its context-only grant must not
        # be upgraded into paragraph permission by that delivery receipt.
        self.assertTrue(all(row['first_stop'] == 'NO_PERMISSION_FOR_PINPOINT_TOOL'
                            for row in result['cue_rows'] if row['first_stop'] != 'NO_SIGNAL'))
        self.assertTrue(all(row['prior_delivery'] == 'KNOWN_REVISIT'
                            for row in result['suggestion_rows']))

    def test_delivery_proof_wrong_binding_or_non_boolean_flags_are_rejected(self):
        export, outputs, _, delivery, _ = fixture(visible=False, grant=True, delivered=True)
        mutations = (lambda row: row.update(request_id='future'),
                     lambda row: row['proof'].update(previously_delivered='yes'),
                     lambda row: row['proof'].update(payload_sha256='0' * 64))
        for mutate in mutations:
            altered = deepcopy(delivery)
            mutate(altered[0])
            binding = {'input_sha256': digest(export), 'q312_output_sha256': digest(outputs),
                       'delivery_sha256': digest(altered)}
            with self.assertRaises(ValueError):
                analyze_export(export, outputs, binding, altered)

    def test_context_offer_never_becomes_paragraph_permission(self):
        export, outputs, _, _, _ = fixture(visible=False, grant=True)
        outputs[0]['stages'][0]['resolution'].update(
            status='ACTIVE_CONTEXT_OFFER', reason='offer', content_returned=False)
        binding = {'input_sha256': digest(export), 'q312_output_sha256': digest(outputs)}
        result = analyze_export(export, outputs, binding)
        self.assertTrue(all(row['paragraph_or_focus_permission'] == 'NOT_PROVEN'
                            for row in result['cue_rows']))
        self.assertTrue(all(row['purpose'] == 'CONTEXT_ONLY_NOT_PARAGRAPH_AUTHORITY'
                            for row in result['suggestion_rows']))

    def test_ambiguous_subject_stops_before_permission(self):
        export, outputs, _, _, _ = fixture(visible=False, grant=True)
        outputs[0]['stages'][0]['cue']['subject_case_id'] = 'UNKNOWN'
        binding = {'input_sha256': digest(export), 'q312_output_sha256': digest(outputs)}
        result = analyze_export(export, outputs, binding)
        self.assertEqual(result['cue_rows'][0]['first_stop'], 'AMBIGUOUS_SUBJECT')
        self.assertEqual(result['cue_rows'][0]['paragraph_or_focus_permission'], 'NOT_PROVEN')
        self.assertTrue(all(row['purpose'] == 'CONTEXT_ONLY_NOT_PARAGRAPH_AUTHORITY'
                            for row in result['suggestion_rows']))

    def test_missing_locator_stops_before_permission(self):
        export, outputs, _, _, _ = fixture(visible=False, grant=True)
        stage = outputs[0]['stages'][0]
        stage['resolution'].update(status='UNKNOWN', spans=[], reason='NO_LOCATOR')
        stage['permitted_target_spans'] = []
        binding = {'input_sha256': digest(export), 'q312_output_sha256': digest(outputs)}
        result = analyze_export(export, outputs, binding)
        self.assertEqual(result['cue_rows'][0]['first_stop'], 'UNLOCATED')
        self.assertEqual(result['cue_rows'][0]['paragraph_or_focus_permission'], 'NOT_PROVEN')
        self.assertTrue(all(row['purpose'] == 'CONTEXT_ONLY_NOT_PARAGRAPH_AUTHORITY'
                            for row in result['suggestion_rows']))

    def test_wrong_source_role_or_permission_span_is_rejected(self):
        cases = (
            lambda stage: stage['cue'].update(ref='hidden-other-source'),
            lambda stage: stage['cue'].update(role='query_case'),
            lambda stage: stage.update(permitted_target_spans=[[0, 1]]),
        )
        for mutate in cases:
            export, outputs, _, _, _ = fixture(visible=False, grant=True)
            mutate(outputs[0]['stages'][0])
            binding = {'input_sha256': digest(export), 'q312_output_sha256': digest(outputs)}
            with self.assertRaises(ValueError):
                analyze_export(export, outputs, binding)

    def test_already_visible_target_is_not_reported_as_missing_permission(self):
        result = analyze(visible=True, grant=True, fully_visible=True)
        self.assertTrue(result['cue_rows'])
        self.assertEqual(result['cue_rows'][0]['first_stop'], 'ALREADY_VISIBLE')
        self.assertEqual(result['suggestion_rows'], [])

    def test_annotations_are_separate_bound_to_lock_and_do_not_mutate_analysis(self):
        locked = lock_analysis(analyze(visible=False, grant=True))
        original = deepcopy(locked['analysis'])
        annotations = {'analysis_sha256': locked['analysis_sha256'], 'reviewer': 'fixture',
                       'provenance': 'synthetic-only', 'annotations': [
            {'suggestion_id': row['suggestion_id'], 'label': 'UNKNOWN',
             'evidence_refs': ['visible-c'], 'reason': 'synthetic fixture'}
            for row in original['suggestion_rows']]}
        evaluated = evaluate_locked(locked, annotations)
        self.assertEqual(evaluated['classification'], 'SEPARATE_REVIEWER_EVALUATION')
        self.assertEqual(locked['analysis'], original)
        self.assertEqual(evaluated['analysis_sha256'], locked['analysis_sha256'])

    def test_wrong_lock_duplicate_or_unknown_annotation_and_tamper_fail(self):
        locked = lock_analysis(analyze(visible=False, grant=True))
        annotations = {'analysis_sha256': '0' * 64, 'reviewer': 'fixture',
                       'provenance': 'synthetic', 'annotations': []}
        with self.assertRaises(ValueError):
            evaluate_locked(locked, annotations)
        annotations['analysis_sha256'] = locked['analysis_sha256']
        if locked['analysis']['suggestion_rows']:
            row = locked['analysis']['suggestion_rows'][0]
            suggestion = {'suggestion_id': row['suggestion_id'], 'label': 'USEFUL',
                          'evidence_refs': ['visible-c'], 'reason': 'synthetic'}
            annotations['annotations'] = [suggestion, dict(suggestion, label='EXCESS')]
            with self.assertRaises(ValueError):
                evaluate_locked(locked, annotations)
            annotations['annotations'] = [dict(suggestion, suggestion_id='unknown')]
            with self.assertRaises(ValueError):
                evaluate_locked(locked, annotations)
        corrupted = deepcopy(locked)
        corrupted['analysis']['runtime_authority'] = True
        with self.assertRaises(ValueError):
            evaluate_locked(corrupted, annotations)


if __name__ == '__main__':
    unittest.main()
