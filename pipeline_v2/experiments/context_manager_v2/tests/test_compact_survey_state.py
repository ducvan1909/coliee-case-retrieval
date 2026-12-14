"""Pure transition tests for E1-Compact cross-response safety."""
import json
import unittest

from pipeline_v2.experiments.context_manager_v2.compact_survey.planner import PlannerConfig, plan_batches
from pipeline_v2.experiments.context_manager_v2.compact_survey.source_repr import prepare_source
from pipeline_v2.experiments.context_manager_v2.compact_survey.state_machine import (
    commit_or_recover,
    initial_state,
    readiness,
    validate_received_response,
)
from pipeline_v2.experiments.context_manager_v2.compact_survey.tokenizer_runtime import RuntimeTokenizer


def _source_and_batch():
    raw = ('The court applied Smith and later followed Brown. Another citation sentence.\n'
           'The court referred to Baker and applied it.\n').encode('utf-8')
    one = 'The court applied Smith and later followed Brown. Another citation sentence.'
    start_two = len((one + '\n').encode('utf-8'))
    prepared = prepare_source(raw, {'paragraphs': [
        {'paragraph_handle': 'p1', 'span_bytes': [0, len(one.encode('utf-8'))]},
        {'paragraph_handle': 'p2', 'span_bytes': [start_two, len(raw)]},
    ]}, 'synthetic-state-fixture.txt')
    tokenizer = RuntimeTokenizer(lambda data: max(1, (len(data) + 3) // 4))
    plan = plan_batches(prepared, tokenizer, PlannerConfig())
    if plan.status != 'PLANNED':
        raise AssertionError(plan.blocked_reason)
    return prepared, tokenizer, plan.batches[0]


def _need(anc, rq):
    return {'refs': ['S001'], 'anc': anc, 'attr': 'court', 'rc': 'authority_reference', 'ok': True, 'rq': rq}


def _reply(needs, ns, cont=None, status='complete'):
    return json.dumps({'st': status, 'needs': needs, 'ns': ns, 'mc': [], 'cont': cont})


class CompactSurveyStateTests(unittest.TestCase):
    def setUp(self):
        self.prepared, self.tokenizer, self.batch = _source_and_batch()
        self.start = initial_state(self.prepared)

    def _receive_and_commit(self, state, payload):
        result = validate_received_response(state, self.batch, payload, self.prepared.raw_bytes, self.tokenizer)
        return result, commit_or_recover(state, self.batch, result, self.prepared.raw_bytes)

    def test_same_unit_continuation_restart_keeps_pending_until_close(self):
        first = _reply([_need('The court applied Smith', 'Smith authority source')], ['S002', 'S003'],
                       {'next_id': 'S001', 'pending_ids': ['S001'], 'same_unit': True}, 'continuation_required')
        result1, state1 = self._receive_and_commit(self.start, first)
        self.assertTrue(result1.valid, result1.errors)
        self.assertEqual(state1['status'], 'survey')
        self.assertFalse(readiness(state1, self.prepared)['ready'])
        self.assertEqual(state1['pending_unit_ids'], ['S001'])

        # Reopening from the persisted logical state has the same next transition.
        resumed = json.loads(json.dumps(state1))
        full_sentence = self.prepared.unit_by_id['S001'].text.rstrip()
        second = _reply([_need(full_sentence, 'Smith and Brown authority sentence')], ['S002', 'S003'])
        resumed_result, resumed_state = self._receive_and_commit(resumed, second)
        direct_result, direct_state = self._receive_and_commit(state1, second)
        self.assertTrue(resumed_result.valid, resumed_result.errors)
        self.assertEqual(resumed_result.valid, direct_result.valid)
        self.assertEqual(resumed_state, direct_state)
        self.assertEqual(len(resumed_state['accepted_needs']), 2)
        self.assertTrue(readiness(resumed_state, self.prepared)['ready'])

    def test_prior_null_whole_unit_blocks_later_distinct_need_on_same_source(self):
        first = _reply([_need(None, 'Smith source authority')], ['S002', 'S003'])
        accepted, state1 = self._receive_and_commit(self.start, first)
        self.assertTrue(accepted.valid, accepted.errors)
        second = _reply([_need('The court applied Smith', 'Smith narrowed rule')], ['S002', 'S003'])
        rejected = validate_received_response(state1, self.batch, second, self.prepared.raw_bytes, self.tokenizer)
        self.assertFalse(rejected.valid)
        self.assertEqual(rejected.failure_kind, 'ambiguous_anchor')
        after = commit_or_recover(state1, self.batch, rejected, self.prepared.raw_bytes)
        self.assertEqual(len(after['accepted_needs']), 1)
        self.assertEqual(after['revision'], state1['revision'])
        self.assertEqual(after['status'], 'blocked')

    def test_prior_negative_settlement_blocks_later_positive_need(self):
        all_negative = _reply([], ['S001', 'S002', 'S003'])
        first, state1 = self._receive_and_commit(self.start, all_negative)
        self.assertTrue(first.valid, first.errors)
        self.assertTrue(readiness(state1, self.prepared)['ready'])

        later_need = _reply([_need('The court applied Smith', 'Smith authority proposition')], ['S002', 'S003'])
        rejected = validate_received_response(state1, self.batch, later_need, self.prepared.raw_bytes, self.tokenizer)
        self.assertFalse(rejected.valid, 'a previously settled negative span must not later become positive')
        self.assertEqual(rejected.failure_kind, 'contradictory_coverage')
        after = commit_or_recover(state1, self.batch, rejected, self.prepared.raw_bytes)
        self.assertEqual(after['negative_spans'], state1['negative_spans'])
        self.assertEqual(after['accepted_needs'], [])
        self.assertEqual(after['revision'], state1['revision'])

    def test_wrong_source_hash_and_duplicate_need_are_not_committed(self):
        payload = _reply([_need(None, 'Smith source authority')], ['S002', 'S003'])
        changed_raw = self.prepared.raw_bytes.replace(b'Smith', b'Smyth')
        wrong_source = validate_received_response(self.start, self.batch, payload, changed_raw, self.tokenizer)
        self.assertFalse(wrong_source.valid)
        self.assertEqual(wrong_source.failure_kind, 'evidence_mismatch')
        self.assertEqual(commit_or_recover(self.start, self.batch, wrong_source, changed_raw)['accepted_needs'], [])

        valid, state1 = self._receive_and_commit(self.start, payload)
        self.assertTrue(valid.valid, valid.errors)
        duplicate = validate_received_response(state1, self.batch, payload, self.prepared.raw_bytes, self.tokenizer)
        self.assertFalse(duplicate.valid)
        self.assertEqual(duplicate.failure_kind, 'duplicate_result')
        self.assertEqual(commit_or_recover(state1, self.batch, duplicate, self.prepared.raw_bytes)['accepted_needs'],
                         state1['accepted_needs'])

    def test_outcome_validated_against_old_revision_cannot_commit_after_state_changes(self):
        payload = _reply([_need(None, 'Smith source authority')], ['S002', 'S003'])
        outcome = validate_received_response(self.start, self.batch, payload, self.prepared.raw_bytes, self.tokenizer)
        self.assertTrue(outcome.valid, outcome.errors)
        changed = dict(self.start, revision=1)
        committed = commit_or_recover(changed, self.batch, outcome, self.prepared.raw_bytes)
        self.assertEqual(committed['accepted_needs'], [])
        self.assertEqual(committed['status'], 'blocked')
        self.assertIn('stale_or_changed_validated_outcome', committed['blocked_reason'])


if __name__ == '__main__':
    unittest.main()
