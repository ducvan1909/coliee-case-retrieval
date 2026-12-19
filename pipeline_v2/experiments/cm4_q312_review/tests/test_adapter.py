"""Adversarial staged-analysis tests; fixtures contain no AG or gold labels."""
from copy import deepcopy
from hashlib import sha256
import unittest

from pipeline_v2.experiments.cm4_q312_review.adapter import VERSION, analyze_episode, analyze_export


def episode(raw, *, text=None, span_bytes=None, role='candidate_case', cue_subject=None,
            grant_span=None, grant_tool='read_passage_attribution', assessment=None):
    text = text.decode('utf-8') if isinstance(text, bytes) else text if text is not None else raw.decode('utf-8')
    if span_bytes is None:
        span_bytes = [0, len(raw)]
    case_id = '000001.txt' if role == 'query_case' else '000002.txt'
    other_id = '000002.txt' if role == 'query_case' else '000001.txt'
    digest = sha256(raw).hexdigest()
    row = {
        'episode_id': 'ep-1', 'query_case_id': '000001.txt', 'candidate_case_id': '000002.txt',
        'need_id': 'need-1', 'request_id': 'req-1', 'cutoff_seq': 10,
        'provenance': {'ledger_sha256': 'a' * 64, 'manifest_sha256': 'b' * 64,
                       'payload_sha256': 'c' * 64},
        'evidence': [{'ref': 'visible-1', 'role': role, 'case_id': case_id,
                      'source_hash': digest, 'span_bytes': span_bytes, 'text': text,
                      'visible_at_seq': 9}],
        'grants': [], 'human_signals': [], 'extra_grants': [], 'grant_assessments': [], 'targets': [],
    }
    if grant_span is not None:
        row['extra_grants'] = [{
            'id': 'grant-1', 'role': role, 'case_id': case_id, 'source_hash': digest,
            'actions': ['read_source'], 'span_bytes': grant_span, 'episode_id': 'ep-1',
            'need_id': 'need-1', 'provenance': 'LOG_OBSERVED', 'valid_from_seq': 5,
            'valid_through_seq': 10, 'evidence_ref': 'visible-1',
            'origin_proof': {'kind': 'FROZEN_TOOL_SCHEMA_ENUM', 'tool': grant_tool,
                             'target_ref': 'bounded-option', 'payload_sha256': 'c' * 64},
        }]
    if assessment:
        row['grant_assessments'] = [assessment]
    if cue_subject is not None:
        row['targets'] = [{'ref': 'visible-1', 'role': role, 'case_id': case_id,
                           'source_hash': digest, 'subject_case_id': cue_subject,
                           'paragraphs': [1], 'signal': 'pinpoint_outside_excerpt',
                           'origin': 'HUMAN_DECLARED'}]
    return row, case_id, digest


def target_source():
    raw = b'[1] TARGET BODY MUST NOT LEAK.\r\n[2] This judgment cites paragraph 1.'
    start = raw.index(b'[2]')
    text = raw[start:]
    return raw, text, [start, len(raw)]


class StagedGrantTests(unittest.TestCase):
    def test_only_matching_current_source_grant_produces_bounded_read_intent(self):
        raw, text, visible_span = target_source()
        no_grant, case_id, _ = episode(raw, text=text, span_bytes=visible_span)
        no_auth = analyze_episode(no_grant, {case_id: raw})
        self.assertEqual(no_auth['stages'][0]['resolution']['status'], 'LOCATED_METADATA_ONLY')
        self.assertEqual(no_auth['stages'][0]['grant'], 'UNKNOWN_NO_COVERING_GRANT')
        self.assertEqual(no_auth['advisory']['suggested_reads'], [])
        self.assertFalse(no_auth['stages'][0]['unpermitted_content_returned'])
        self.assertNotIn('TARGET BODY MUST NOT LEAK', repr(no_auth))

        authorized, case_id, _ = episode(raw, text=text, span_bytes=visible_span,
                                         grant_span=[0, len(raw)])
        result = analyze_episode(authorized, {case_id: raw})
        target = [0, raw.index(b'\r\n')]
        self.assertEqual(result['stages'][0]['grant'], 'VERIFIED')
        self.assertEqual(result['stages'][0]['permitted_target_spans'], [target])
        self.assertEqual(result['advisory']['verdict'], 'NOT_PRODUCED')
        self.assertFalse(result['runtime_authority'])
        self.assertNotIn('TARGET BODY MUST NOT LEAK', repr(result))

    def test_unexported_source_and_unbounded_or_out_of_scope_grant_never_read(self):
        raw, text, visible_span = target_source()
        row, case_id, _ = episode(raw, text=text, span_bytes=visible_span, grant_span=[1, 5])
        unexported = analyze_episode(row, {})
        self.assertEqual(unexported['stages'][0]['resolution']['reason'], 'SOURCE_UNEXPORTED')
        self.assertEqual(unexported['advisory']['suggested_reads'], [])

        out_of_scope = analyze_episode(row, {case_id: raw})
        self.assertEqual(out_of_scope['stages'][0]['grant'], 'UNKNOWN_NO_COVERING_GRANT')
        self.assertEqual(out_of_scope['stages'][0]['permitted_target_spans'], [])
        self.assertEqual(out_of_scope['advisory']['suggested_reads'], [])
        self.assertNotIn('TARGET BODY MUST NOT LEAK', repr(out_of_scope))

    def test_wrong_source_binding_fails_closed_and_does_not_cross_candidate_ids(self):
        raw, text, visible_span = target_source()
        row, case_id, _ = episode(raw, text=text, span_bytes=visible_span)
        wrong_source = b'[1] DIFFERENT SOURCE.'
        with self.assertRaises(ValueError):
            analyze_episode(row, {case_id: wrong_source})

        other, other_case, _ = episode(raw, text=text, span_bytes=visible_span)
        other['candidate_case_id'] = '000003.txt'
        # Same source bytes keyed under another candidate ID cannot satisfy a target bound to 000002.txt.
        with self.assertRaises(ValueError):
            analyze_episode(other, {'000003.txt': raw})

    def test_taxonomy_status_alone_never_creates_a_grant(self):
        raw, text, visible_span = target_source()
        assessment = {'role': 'candidate_case', 'case_id': '000002.txt', 'source_hash': sha256(raw).hexdigest(),
                      'status': 'VERIFIED', 'grant_ids': ['invented-grant']}
        row, case_id, _ = episode(raw, text=text, span_bytes=visible_span, assessment=assessment)
        with self.assertRaises(ValueError):
            analyze_episode(row, {case_id: raw})

        assessment.update(status='OTHER_TYPE', grant_ids=[])
        row, case_id, _ = episode(raw, text=text, span_bytes=visible_span, assessment=assessment)
        result = analyze_episode(row, {case_id: raw})
        self.assertEqual(result['stages'][0]['grant'], 'UNKNOWN_NO_COVERING_GRANT')
        self.assertEqual(result['advisory']['suggested_reads'], [])

    def test_taxonomy_proof_cannot_smuggle_future_verdict_fields(self):
        raw, text, visible_span = target_source()
        assessment = {'role': 'candidate_case', 'case_id': '000002.txt',
                      'source_hash': sha256(raw).hexdigest(), 'status': 'OTHER_TYPE',
                      'proof': {'future_verdict': 'cites_B'}}
        row, case_id, _ = episode(raw, text=text, span_bytes=visible_span, assessment=assessment)
        with self.assertRaises(ValueError):
            analyze_episode(row, {case_id: raw})

    def test_grant_wrong_tool_role_hash_or_cutoff_is_rejected(self):
        raw, text, visible_span = target_source()
        invalid = (
            {'grant_tool': 'read_query_citation_context'},
            {'cutoff': 11}, {'provenance_hash': 'wrong'},
        )
        for mutation in invalid:
            row, case_id, digest = episode(raw, text=text, span_bytes=visible_span,
                                           grant_span=[0, len(raw)])
            if mutation.get('grant_tool'):
                row['extra_grants'][0]['origin_proof']['tool'] = mutation['grant_tool']
            elif mutation.get('cutoff'):
                row['extra_grants'][0]['valid_through_seq'] = 5
                row['cutoff_seq'] = mutation['cutoff']
            else:
                row['extra_grants'][0]['source_hash'] = '0' * 64
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                analyze_episode(row, {case_id: raw})


class SubjectAndSignalTests(unittest.TestCase):
    def test_cue_in_candidate_case_cannot_resolve_query_case_or_third_case_subject(self):
        raw, text, visible_span = target_source()
        for subject in ('000001.txt', 'third-case.txt'):
            row, case_id, _ = episode(raw, text=text, span_bytes=visible_span, cue_subject=subject)
            result = analyze_episode(row, {case_id: raw})
            self.assertEqual(result['stages'][0]['resolution']['status'], 'UNKNOWN')
            self.assertEqual(result['stages'][0]['resolution']['reason'], 'SUBJECT_UNKNOWN_OR_OTHER_CASE')
            self.assertEqual(result['advisory']['suggested_reads'], [])

    def test_candidate_target_cue_explicitly_about_third_case_stays_unknown(self):
        raw = b'[1] In Other v Case, this judgment cites paragraph 1.'
        row, case_id, _ = episode(raw)
        result = analyze_episode(row, {case_id: raw})
        target = next(stage for stage in result['stages']
                      if stage['cue'].get('origin') == 'AUTO_VISIBLE_PINPOINT_CUE')
        self.assertEqual(target['cue']['subject_case_id'], 'UNKNOWN')
        self.assertEqual(target['resolution']['status'], 'UNKNOWN')
        self.assertEqual(result['advisory']['suggested_reads'], [])

    def test_duplicate_target_is_not_multiplied_into_duplicate_read_intents(self):
        raw, text, visible_span = target_source()
        row, case_id, digest = episode(raw, text=text, span_bytes=visible_span, grant_span=[0, len(raw)])
        row['targets'] = [
            {'ref': 'visible-1', 'role': 'candidate_case', 'case_id': '000002.txt', 'source_hash': digest,
             'subject_case_id': '000002.txt', 'paragraphs': [1], 'signal': 'pinpoint_outside_excerpt',
             'origin': 'HUMAN_DECLARED'},
            {'ref': 'visible-1', 'role': 'candidate_case', 'case_id': '000002.txt', 'source_hash': digest,
             'subject_case_id': '000002.txt', 'paragraphs': [1], 'signal': 'pinpoint_outside_excerpt',
             'origin': 'HUMAN_DECLARED'},
        ]
        result = analyze_episode(row, {case_id: raw})
        self.assertLessEqual(len(result['advisory']['suggested_reads']), 1)
        explicit_stages = [stage for stage in result['stages']
                           if stage['cue'].get('origin') == 'HUMAN_DECLARED']
        self.assertEqual(len(explicit_stages), 2)
        self.assertTrue(all(stage['permitted_target_spans'] == [[0, raw.index(b'\r\n')]]
                            for stage in explicit_stages))
        self.assertEqual(result['advisory']['verdict'], 'NOT_PRODUCED')

    def test_target_refs_must_bind_visible_evidence_and_cannot_name_hidden_future_rows(self):
        raw, text, visible_span = target_source()
        row, case_id, digest = episode(raw, text=text, span_bytes=visible_span)
        row['targets'] = [{'ref': 'visible-1', 'role': 'candidate_case', 'case_id': case_id,
                           'source_hash': digest, 'subject_case_id': case_id, 'paragraphs': [1],
                           'signal': 'pinpoint_outside_excerpt', 'origin': 'HUMAN_DECLARED',
                           'cue_ref': 'future-hidden-ref',
                           'bridge_refs': ['visible-1', 'future-hidden-ref']}]
        with self.assertRaises(ValueError):
            analyze_episode(row, {case_id: raw})

    def test_caller_cannot_label_target_as_automatic_or_gold_derived(self):
        raw, text, visible_span = target_source()
        row, case_id, digest = episode(raw, text=text, span_bytes=visible_span)
        row['targets'] = [{'ref': 'visible-1', 'role': 'candidate_case', 'case_id': case_id,
                           'source_hash': digest, 'subject_case_id': case_id, 'paragraphs': [1],
                           'signal': 'pinpoint_outside_excerpt', 'origin': 'AUTO_LITERAL_NEUTRAL_BRIDGE'}]
        with self.assertRaises(ValueError):
            analyze_episode(row, {case_id: raw})

    def test_duplicate_source_target_warnings_keep_all_reasons_in_one_advisory(self):
        raw = b'[1] The judgment [2012] FC 50 quoted Justice Smith.'
        row, case_id, _ = episode(raw, grant_span=[0, len(raw)])
        result = analyze_episode(row, {case_id: raw})
        self.assertGreaterEqual(result['advisory']['raw_warning_count'], 2)
        self.assertLess(len(result['advisory']['warnings']), result['advisory']['raw_warning_count'])
        self.assertTrue(any(len(item['reason_refs']) >= 2 for item in result['advisory']['warnings']))
        self.assertEqual(result['advisory']['verdict'], 'NOT_PRODUCED')

    def test_reporter_year_and_judge_cues_remain_advisory_and_tp_safe(self):
        raw = b'[1] The judgment [2012] FC 50 quotes Justice Doe.'
        row, case_id, _ = episode(raw)
        result = analyze_episode(row, {case_id: raw})
        self.assertEqual(result['mode'], 'ADVISORY_ONLY')
        self.assertEqual(result['semantic_identity'], 'UNKNOWN')
        self.assertFalse(result['runtime_authority'])
        self.assertEqual(result['advisory']['verdict'], 'NOT_PRODUCED')
        self.assertTrue(all(read['action'] == 'read_source' for read in result['advisory']['suggested_reads']))

    def test_labelled_neutral_citation_bridges_to_candidate_header_but_quoted_other_does_not(self):
        query_raw = b'[1] Other v. Case, 2010 FC 20, paragraph 4 applies.'
        header = b'Title: Other v. Case\r\nNeutral citation: 2010 FC 20\r\n'
        candidate_raw = header + b'[4] Candidate reasons.'
        digest_q, digest_c = sha256(query_raw).hexdigest(), sha256(candidate_raw).hexdigest()
        row, _, _ = episode(query_raw, role='query_case')
        row['evidence'].append({'ref': 'candidate-header', 'role': 'candidate_case',
                                'case_id': '000002.txt', 'source_hash': digest_c,
                                'span_bytes': [0, len(header)], 'text': header.decode(),
                                'visible_at_seq': 9})
        self.assertEqual(row['evidence'][0]['source_hash'], digest_q)
        result = analyze_episode(row, {'000001.txt': query_raw, '000002.txt': candidate_raw})
        bridges = [stage for stage in result['stages']
                   if stage['cue'].get('origin') == 'AUTO_LITERAL_NEUTRAL_BRIDGE']
        self.assertEqual(len(bridges), 1)
        self.assertEqual(bridges[0]['cue']['case_id'], '000002.txt')
        self.assertEqual(bridges[0]['cue']['bridge_refs'], ['visible-1', 'candidate-header'])
        self.assertEqual(bridges[0]['resolution']['status'], 'LOCATED_METADATA_ONLY')
        self.assertEqual(bridges[0]['grant'], 'UNKNOWN_NO_COVERING_GRANT')
        self.assertFalse(bridges[0]['unpermitted_content_returned'])
        self.assertNotIn('Candidate reasons', repr(result))

        quoted_raw = b'"Other v. Case, 2010 FC 20"\r\n[4] Candidate reasons.'
        quoted_header = quoted_raw[:quoted_raw.index(b'[4]')]
        negative, _, _ = episode(query_raw, role='query_case')
        negative['evidence'].append({'ref': 'candidate-header', 'role': 'candidate_case',
                                     'case_id': '000002.txt', 'source_hash': sha256(quoted_raw).hexdigest(),
                                     'span_bytes': [0, len(quoted_header)], 'text': quoted_header.decode(),
                                     'visible_at_seq': 9})
        no_bridge = analyze_episode(negative, {'000001.txt': query_raw, '000002.txt': quoted_raw})
        self.assertFalse(any(stage['cue'].get('origin') == 'AUTO_LITERAL_NEUTRAL_BRIDGE'
                             for stage in no_bridge['stages']))
        self.assertEqual(no_bridge['advisory']['suggested_reads'], [])

    def test_french_present_judgment_and_en_dash_range_resolve_both_marked_paragraphs(self):
        raw = ('[4] Premier paragraphe.\r\n[5] Deuxième paragraphe.\r\n'
               '[9] Le présent jugement cite les paragraphes 4–5.').encode('utf-8')
        visible = raw[raw.index(b'[9]'):]
        row, case_id, _ = episode(raw, text=visible, span_bytes=[raw.index(b'[9]'), len(raw)])
        result = analyze_episode(row, {case_id: raw})
        target_stages = [stage for stage in result['stages']
                         if stage['cue'].get('origin') == 'AUTO_VISIBLE_PINPOINT_CUE']
        self.assertEqual(len(target_stages), 1)
        self.assertEqual(target_stages[0]['cue']['subject_case_id'], '000002.txt')
        self.assertEqual(target_stages[0]['cue']['paragraphs'], [4, 5])
        self.assertEqual(target_stages[0]['resolution']['status'], 'LOCATED_METADATA_ONLY')
        self.assertEqual(target_stages[0]['resolution']['spans'], [
            [raw.index(b'[4]'), raw.index(b'\r\n')],
            [raw.index(b'[5]'), raw.index(b'\r\n', raw.index(b'[5]'))],
        ])
        self.assertFalse(target_stages[0]['resolution']['content_returned'])

    def test_year_reporter_signer_quoted_judge_and_adoption_are_distinct_nonblocking_cues(self):
        raw = ('[1] Decision date: 2011. The judgment [2012] FC 50 is cited.\r\n'
               'Signed: Justice Doe. This Court expressly adopts the quoted reasoning; Justice Smith is quoted.').encode()
        row, case_id, _ = episode(raw)
        result = analyze_episode(row, {case_id: raw})
        reasons = [stage['classification']['reason'] for stage in result['stages']
                   if 'classification' in stage]
        self.assertIn('LABELLED_DECISION_AND_REPORTER_DISTINCT_ROLES', reasons)
        self.assertIn('SIGNATURE_AND_QUOTATION_CUES_NOT_IDENTITY_CONFLICT', reasons)
        self.assertIn('PRESENT_COURT_ADOPTION_CUE_REQUIRES_CONTEXT', reasons)
        self.assertTrue(all(stage['classification']['reject_citation'] is False for stage in result['stages']
                            if 'classification' in stage))
        self.assertEqual(result['semantic_identity'], 'UNKNOWN')
        self.assertEqual(result['advisory']['verdict'], 'NOT_PRODUCED')

        other = b'[1] The trial court adopted the quoted reasoning.'
        row, case_id, _ = episode(other)
        result = analyze_episode(row, {case_id: other})
        other_reasons = [stage['classification']['reason'] for stage in result['stages']
                         if 'classification' in stage]
        self.assertIn('UNKNOWN_ADOPTING_SUBJECT', other_reasons)


if __name__ == '__main__':
    unittest.main()
