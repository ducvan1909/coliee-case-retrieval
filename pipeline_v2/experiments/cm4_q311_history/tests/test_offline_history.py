"""Independent adversarial tests for the Q3.1.1 offline history adapter."""
import copy
import contextlib
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from pipeline_v2.experiments.cm4_q311_history.adapter import VERSION, adapt_episode, adapt_export
from pipeline_v2.experiments.cm4_q311_history.replay import replay_operations
from pipeline_v2.experiments.cm4_q311_history.__main__ import main
from pipeline_v2.experiments.cm4_q31_review.contracts import canonical_json, TRACE_FIELDS

HEX = 'a' * 64
# Canonical selection from the approved 72-turn reconciliation inventory.
CANONICAL = (
    ('2c6d9275c98afcdbbbc7d601ecee7dc6d0bbcbfb8b107151f2cf2483ff7168f3', 'read_query_citation_context'),
    ('382166cc93186768d2ae8e8af0595d16dd0758663b859088e88aec84bee37f98', 'read_case_passages'),
    ('506303913c4004e693c159096bbe449b9f0eab7a46c511a03d124137af011288', 'read_case_passages'),
    ('67a1f429f3bb8a1189b4c7603d8d6b08e680dc48019d2a93ead062af6d5d7b2c', 'read_query_citation_context'),
    ('711fa213217fcec3e632862b67a9cdbc599bde51f3134b4d54b21ac6f596d21e', 'read_case_passages'),
    ('863059491401398a4ba442f6241594eb4da43d88a44b26ee8708bb44ca9fc1ee', 'read_query_citation_context'),
    ('bf30a1eeaa19d62828bd3fd58ecd8e2d65282be6d35c3b522895be007f8621a9', 'read_query_citation_context'),
    ('cc378049a6b6b2eaa379e4aafee8f260a61d98df602e80554227b6effd4b4f7b', 'read_query_citation_context'),
    ('d537729550634f343aeec6b9df4bf20ad224b3f57ec3da07cec7ac046b8fc443', 'read_query_citation_context'),
    ('f1b4e91b11839899289c6bc027ed4811938d2efa0a55d163e2b072f23b0372b7', 'read_query_citation_context'),
    ('f32d7316760ea9470910afcb6be5319b00c847c118c2e3d688065e9fcbe9a108', 'read_query_citation_context'),
    ('f785bc33eb6a5369b03671223058d82c20c2e1b703dda1957191ac05e04444dd', 'read_query_citation_context'),
)
SOURCE_INVENTORY_SHA256 = '54c891b5954341b35b82f173e83251e067e97665f54f035413ba86cb72ce1120'
SELECTION_SHA256 = '0cfe376755a12f051acaa0ff8389f41c4d8177817c244880f2874ff5acc8237d'


def history_episode(text='The judgment cites [2012] FC 34 at para 8.', *, human=(), grants=()):
    encoded = text.encode('utf-8')
    return {
        'episode_id': 'ep-1', 'query_case_id': 'Q-1', 'candidate_case_id': 'C-1',
        'need_id': 'need-1', 'request_id': 'request-1', 'cutoff_seq': 10,
        'provenance': {'ledger_sha256': HEX, 'manifest_sha256': 'b' * 64,
                       'payload_sha256': 'c' * 64},
        'evidence': [{'ref': 'shown-1', 'role': 'candidate_case', 'case_id': 'C-1',
                      'source_hash': 'd' * 64, 'span_bytes': [100, 100 + len(encoded)],
                      'text': text, 'visible_at_seq': 9}],
        'grants': list(grants), 'human_signals': list(human),
    }


def grant(**changes):
    row = {'id': 'grant-1', 'role': 'candidate_case', 'case_id': 'C-1',
           'source_hash': 'd' * 64, 'actions': ['read_source'], 'span_bytes': [100, 300],
           'episode_id': 'ep-1', 'need_id': 'need-1', 'provenance': 'SIMULATED',
           'valid_from_seq': 1, 'valid_through_seq': 10, 'evidence_ref': 'shown-1'}
    row.update(changes)
    return row


class EvidenceCutoffTests(unittest.TestCase):
    def test_evidence_visible_at_cutoff_is_accepted_but_future_evidence_rejected(self):
        ep = history_episode()
        adapt_episode(ep)
        ep['evidence'][0]['visible_at_seq'] = 11
        with self.assertRaises(ValueError):
            adapt_episode(ep)

    def test_case_role_hash_and_utf8_byte_width_are_bound(self):
        mutations = (
            lambda e: e['evidence'][0].update(case_id='other'),
            lambda e: e['evidence'][0].update(role='query_case'),
            lambda e: e['evidence'][0].update(source_hash='D' * 64),
            lambda e: e['evidence'][0].update(span_bytes=[100, 101]),
        )
        for mutate in mutations:
            ep = history_episode('é')
            mutate(ep)
            with self.subTest(row=ep['evidence'][0]), self.assertRaises(ValueError):
                adapt_episode(ep)

    def test_duplicate_episode_and_non_advisory_export_are_rejected(self):
        ep = history_episode()
        with self.assertRaises(ValueError):
            adapt_export({'version': VERSION, 'episodes': [ep, copy.deepcopy(ep)]})
        with self.assertRaises(ValueError):
            adapt_export({'version': VERSION, 'mode': 'ENFORCING', 'episodes': [ep]})

    def test_gold_verdict_and_historical_outcome_fields_are_not_decision_inputs(self):
        for key in ('gold', 'verdict', 'historical_outcome', 'future_trace'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                adapt_episode(dict(history_episode(), **{key: True}))

    def test_grant_is_bound_to_visible_ref_episode_need_source_and_active_cutoff(self):
        invalid = (
            {'episode_id': 'other-episode'}, {'need_id': 'other-need'},
            {'role': 'query_case', 'case_id': 'Q-1'}, {'source_hash': 'e' * 64},
            {'actions': ['conclude_candidate']}, {'valid_from_seq': 11},
            {'valid_through_seq': 9}, {'evidence_ref': 'hit-ref-is-not-proof'},
        )
        for change in invalid:
            with self.subTest(change=change), self.assertRaises(ValueError):
                adapt_episode(history_episode(grants=[grant(**change)]))

    def test_observed_grant_requires_frozen_tool_schema_proof(self):
        with self.assertRaises(ValueError):
            adapt_episode(history_episode(grants=[grant(provenance='LOG_OBSERVED')]))

    def test_lexical_cues_are_not_semantic_identity_or_attribution_detection(self):
        text = 'Justice A quoted a nested rule, then the court adopted it; judgment [2012] FC 34.'
        human = [{'ref': 'shown-1', 'signal': 'adopted_quote', 'status': 'verified',
                  'subject': 'court', 'target_span': [100, 110]}]
        out = adapt_episode(history_episode(text, human=human))
        self.assertEqual(out['mode'], 'ADVISORY_ONLY')
        self.assertEqual(out['semantic_detection'], 'UNKNOWN')
        self.assertEqual(out['historical_tp_effect'], 'UNKNOWN')
        self.assertFalse(out['runtime_authority'])
        self.assertEqual(out['advisory']['verdict'], 'NOT_PRODUCED')
        self.assertEqual({s['origin'] for s in out['signal_detection']}, {'AUTO_LEXICAL', 'HUMAN_DECLARED'})
        auto = [s for s in out['signal_detection'] if s['origin'] == 'AUTO_LEXICAL']
        self.assertTrue(auto)
        self.assertTrue(all(s['status'] != 'verified' for s in auto))
        declared = [s for s in out['signal_detection'] if s['origin'] == 'HUMAN_DECLARED']
        self.assertEqual(len(declared), 1)
        self.assertEqual(declared[0]['meaning'], 'NOT_AUTOMATICALLY_DETECTED')

    def test_name_suppression_is_not_inferred_from_date_suppression_marker(self):
        name = adapt_episode(history_episode('The judge was [NAME_SUPPRESSED].'))
        date = adapt_episode(history_episode('Decision date: [DATE_SUPPRESSED].'))
        generic = adapt_episode(history_episode('The text contains [SUPPRESSED].'))
        self.assertIn(('suppressed_name', 'suppressed'),
                      {(s['signal'], s['status']) for s in name['signal_detection']})
        self.assertNotIn('suppressed_name', {s['signal'] for s in date['signal_detection']})
        self.assertNotIn('suppressed_name', {s['signal'] for s in generic['signal_detection']})

    def test_unresolved_target_does_not_claim_permission_coverage_is_complete(self):
        out = adapt_episode(history_episode('The citation concerns para 8.'))
        unresolved = [warning for warning in out['advisory']['warnings']
                      if warning['action'] == 'UNRESOLVED_TARGET']
        self.assertTrue(unresolved)
        self.assertEqual(out['advisory']['suggested_reads'], [])
        # A missing target prevents a complete permission assessment.
        self.assertEqual(out['coverage']['permission_assessment'], 'UNKNOWN')
        self.assertEqual(out['semantic_detection'], 'UNKNOWN')

    def test_missing_target_stays_unresolved_without_permission_or_conclusion(self):
        out = adapt_episode(history_episode('The citation concerns para 8.'))
        self.assertGreaterEqual(out['coverage']['missing_targets'], 1)
        self.assertEqual(out['advisory']['suggested_reads'], [])
        self.assertEqual(out['advisory']['verdict'], 'NOT_PRODUCED')

    def test_bounded_positive_control_only_suggests_granted_read(self):
        human = [{'ref': 'shown-1', 'signal': 'pinpoint_outside_excerpt', 'status': 'missing',
                  'subject': 'candidate citation', 'target_span': [150, 160]}]
        out = adapt_episode(history_episode('The cited passage is unobserved.', human=human,
                                            grants=[grant(span_bytes=[100, 200])]))
        self.assertEqual(out['advisory']['verdict'], 'NOT_PRODUCED')
        self.assertFalse(out['runtime_authority'])
        self.assertEqual(len(out['advisory']['suggested_reads']), 1)
        self.assertEqual(out['advisory']['suggested_reads'][0]['expected_new_span'], [150, 160])

    def test_target_without_matching_grant_stays_missing_permission(self):
        human = [{'ref': 'shown-1', 'signal': 'pinpoint_outside_excerpt', 'status': 'missing',
                  'subject': 'candidate citation', 'target_span': [150, 160]}]
        out = adapt_episode(history_episode('The cited passage is unobserved.', human=human))
        self.assertIn('MISSING_PERMISSION', {row['action'] for row in out['advisory']['warnings']})
        self.assertEqual(out['advisory']['suggested_reads'], [])

    def test_query_context_offer_can_bound_cue_but_candidate_quote_cannot_inherit_it(self):
        text = 'The query case adopted the quoted reasoning at paragraph 14.'
        proof = {'kind': 'FROZEN_TOOL_SCHEMA_ENUM', 'tool': 'read_query_citation_context',
                 'target_ref': 'offered-context', 'payload_sha256': 'c' * 64}
        context_grant = grant(role='query_case', case_id='Q-1', span_bytes=[100, 300],
                              origin_proof=proof)
        ep = history_episode(text, grants=[context_grant])
        ep['evidence'][0].update(role='query_case', case_id='Q-1')
        out = adapt_episode(ep)
        cues = [s for s in out['signal_detection'] if s['signal'] in ('nested_quote', 'adopted_quote')]
        self.assertTrue(cues)
        self.assertTrue(all(s['target_origin'] == 'TARGET_FROM_ACTIVE_CONTEXT_OFFER' for s in cues))
        self.assertTrue(all(s['target_span'] == [100, 300] for s in cues))
        self.assertEqual(out['advisory']['verdict'], 'NOT_PRODUCED')

        candidate_grant = grant(span_bytes=[100, 300], origin_proof=proof)
        candidate = history_episode(text, grants=[candidate_grant])
        candidate_out = adapt_episode(candidate)
        candidate_cues = [s for s in candidate_out['signal_detection'] if s['signal'] in ('nested_quote', 'adopted_quote')]
        self.assertTrue(candidate_cues)
        self.assertTrue(all(s['target_origin'] == 'UNRESOLVED' and s['target_span'] is None
                            for s in candidate_cues))

    def test_duplicate_candidate_identity_in_distinct_episodes_is_not_merged(self):
        first = history_episode('No clue in excerpt.')
        second = copy.deepcopy(first)
        second.update(episode_id='ep-2', request_id='request-2', need_id='need-2')
        output = adapt_export({'version': VERSION, 'episodes': [first, second]})
        self.assertEqual(len(output), 2)
        self.assertEqual([row['episode_id'] for row in output], ['ep-1', 'ep-2'])
        self.assertEqual({row['candidate_case_id'] for row in output}, {'C-1'})


def replay_fixture(selection=CANONICAL):
    empty = {name: {'observed': True, 'value': [] if name in ('read_permissions', 'next_action') else {}}
             for name in TRACE_FIELDS}
    empty['state'] = {'observed': True, 'value': {'feedback': [], 'request_order': []}}
    selection_rows = [{'request_id': rid, 'action_name': action} for rid, action in selection]
    operations = []
    for i, (request_id, action_name) in enumerate(selection):
        operations.append({'episode_id': f'ep-{i}', 'query_case_id': 'Q-1', 'candidate_case_id': 'C-1',
                           'need_id': f'need-{i}', 'request_id': request_id, 'action_name': action_name,
                           'classification': 'SIMULATED', 'kept_trace': [copy.deepcopy(empty)],
                           'omitted_trace': [copy.deepcopy(empty)]})
    return {'version': VERSION, 'selection': selection_rows, 'selection_sha256': SELECTION_SHA256,
            'source_inventory_sha256': SOURCE_INVENTORY_SHA256, 'operations': operations}


class LockedReplayTests(unittest.TestCase):
    def test_exact_approved_cohort_and_action_counts_are_bound(self):
        result = replay_operations(replay_fixture())
        self.assertEqual(len(result), 12)
        self.assertEqual({row['operation_request_id'] for row in result}, {rid for rid, _ in CANONICAL})
        self.assertTrue(all(row['mode'] == 'ADVISORY_ONLY' and row['savings_usd'] is None for row in result))
        self.assertTrue(all(row['runtime_removal_authorized'] is False for row in result))

    def test_arbitrary_self_hashed_3_plus_9_selection_is_rejected(self):
        arbitrary = tuple((f'not-approved-{i}', action) for i, (_, action) in enumerate(CANONICAL))
        packet = replay_fixture(arbitrary)
        rows = [{'request_id': rid, 'action_name': action} for rid, action in arbitrary]
        packet['selection_sha256'] = hashlib.sha256(canonical_json(rows).encode()).hexdigest()
        with self.assertRaises(ValueError):
            replay_operations(packet)

    def test_tampered_selection_or_inventory_hash_is_rejected(self):
        for field, value in (('selection_sha256', '0' * 64), ('source_inventory_sha256', 'not-a-hash')):
            packet = replay_fixture()
            packet[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                replay_operations(packet)

    def test_missing_trace_field_stays_unknown_without_forward_replay_claim(self):
        packet = replay_fixture()
        packet['operations'][0]['omitted_trace'][0]['model_input'] = {'observed': False}
        result = replay_operations(packet)[0]
        self.assertEqual(result['outcome'], 'UNKNOWN')
        self.assertIsNone(result['savings_usd'])
        self.assertEqual(result['model_forward_equivalence'], 'UNKNOWN')
        self.assertEqual(result['downstream_after_divergence'], 'NOT_REPLAYED')

    def test_missing_feedback_or_request_order_stays_unknown(self):
        for omitted_key in ('feedback', 'request_order'):
            packet = replay_fixture()
            packet['operations'][0]['kept_trace'][0]['state']['value'].pop(omitted_key)
            with self.subTest(key=omitted_key):
                result = replay_operations(packet)[0]
                self.assertEqual(result['outcome'], 'UNKNOWN')
                self.assertEqual(result['downstream_after_divergence'], 'NOT_REPLAYED')

    def test_complete_noop_is_only_simulated_equivalence(self):
        result = replay_operations(replay_fixture())[0]
        self.assertEqual(result['outcome'], 'SIMULATED_TRACE_EQUIVALENT')
        self.assertFalse(result['runtime_removal_authorized'])
        self.assertIsNone(result['savings_usd'])
        self.assertEqual(result['model_forward_equivalence'], 'UNKNOWN')

    def test_replay_cli_reads_and_writes_separate_artifacts(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'approved-fixture.json'
            output = Path(directory) / 'replay.json'
            source.write_text(json.dumps(replay_fixture()), encoding='utf-8')
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(['replay', '--input', str(source), '--output', str(output)]), 0)
            result = json.loads(output.read_text(encoding='utf-8'))
            self.assertEqual(len(result), 12)
            self.assertTrue(all(row['mode'] == 'ADVISORY_ONLY' for row in result))

    def test_replay_stops_at_first_observed_divergence(self):
        packet = replay_fixture()
        packet['operations'][0]['omitted_trace'][0]['state']['value']['changed'] = True
        result = replay_operations(packet)[0]
        self.assertEqual(result['outcome'], 'DIFFERENT')
        self.assertEqual(result['first_difference']['field'], 'state')
        self.assertEqual(result['first_difference_scope'], 'FIRST_OBSERVED_DIFFERENCE')
        self.assertEqual(result['downstream_after_divergence'], 'NOT_REPLAYED')


if __name__ == '__main__':
    unittest.main()
