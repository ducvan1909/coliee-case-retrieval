"""Regression tests for the E1-Compact source-bound survey contract."""
import json
from hashlib import sha256
import unittest

from pipeline_v2.experiments.context_manager_v2.compact_survey.arch_e import validate_e_batch_response
from pipeline_v2.experiments.context_manager_v2.compact_survey.planner import PlannerConfig, plan_batches
from pipeline_v2.experiments.context_manager_v2.compact_survey.schemas import build_schema_e
from pipeline_v2.experiments.context_manager_v2.compact_survey.source_repr import prepare_source, validate_round_trip
from pipeline_v2.experiments.context_manager_v2.compact_survey.tokenizer_runtime import RuntimeTokenizer


def _prepared():
    # Keep the fixture synthetic and byte-addressed. No query-case text is stored.
    raw = ('The court applied Smith and later followed Brown. Another citation sentence.\n'
           'The court referred to Baker and applied it.\n').encode('utf-8')
    p1_end = len('The court applied Smith and later followed Brown. Another citation sentence.'.encode('utf-8'))
    p2_start = len('The court applied Smith and later followed Brown. Another citation sentence.\n'.encode('utf-8'))
    p2_end = len(raw)
    nav = {'paragraphs': [
        {'paragraph_handle': 'fixture-p1', 'span_bytes': [0, p1_end]},
        {'paragraph_handle': 'fixture-p2', 'span_bytes': [p2_start, p2_end]},
    ]}
    return prepare_source(raw, nav, 'synthetic-anchor-fixture.txt')


class CompactSurveyValidationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prepared = _prepared()
        cls.tokenizer = RuntimeTokenizer(lambda data: max(1, (len(data) + 3) // 4))
        planned = plan_batches(cls.prepared, cls.tokenizer, PlannerConfig())
        if planned.status != 'PLANNED':
            raise AssertionError(planned.blocked_reason)
        cls.batch = planned.batches[0]
        cls.asserted_ids = cls.batch.primary_unit_ids

    @staticmethod
    def _need(refs, anc, rq):
        return {'refs': refs, 'anc': anc, 'attr': 'court', 'rc': 'authority_reference', 'ok': True, 'rq': rq}

    def _reply(self, needs, ns=None, *, extra=None):
        value = {'st': 'complete', 'needs': needs, 'ns': list(ns or []), 'mc': [], 'cont': None}
        if extra:
            value.update(extra)
        return json.dumps(value, ensure_ascii=False)

    def _validate(self, needs, ns=None, *, raw_bytes=None, finish_reason='stop'):
        raw = self.prepared.raw_bytes if raw_bytes is None else raw_bytes
        return validate_e_batch_response(
            self.batch, self._reply(needs, ns), raw, self.tokenizer, finish_reason=finish_reason
        )

    def test_schema_is_exact_e1_compact_and_rejects_extra_wire_keys(self):
        schema = build_schema_e(self.asserted_ids)
        valid = {'st': 'complete', 'needs': [self._need(['S001'], None, 'Smith authority rule')],
                 'ns': self.asserted_ids[1:], 'mc': [], 'cont': None}
        self.assertEqual(schema['required'], ['st', 'needs', 'ns', 'mc', 'cont'])
        self.assertFalse(schema['additionalProperties'])
        self.assertTrue(validate_e_batch_response(self.batch, json.dumps(valid), self.prepared.raw_bytes,
                                                  self.tokenizer).valid)
        valid['legacy_status'] = 'complete'
        rejected = validate_e_batch_response(self.batch, json.dumps(valid), self.prepared.raw_bytes,
                                             self.tokenizer)
        self.assertFalse(rejected.valid)
        self.assertEqual(rejected.failure_kind, 'schema_invalid')

    def test_three_preintegration_anchor_regressions_are_rejected(self):
        # Shared-unit null regressions and partial-coverage multi-ref anchors
        # must still be rejected regardless of response order.
        cases = [
            ('multi-ref null plus shared single-ref null', [
                self._need(['S001', 'S002'], None, 'Smith legal authority'),
                self._need(['S001'], None, 'Brown legal authority'),
            ], ['S003']),
            ('overlapping multi-ref null', [
                self._need(['S001', 'S002'], None, 'Smith legal authority'),
                self._need(['S002', 'S003'], None, 'Baker legal authority'),
            ], []),
            ('explicit multi-ref then shared null', [
                self._need(['S001', 'S002'], 'The court applied Smith', 'Smith and Brown authority'),
                self._need(['S001'], None, 'Smith separate authority'),
            ], ['S003']),
            ('shared null then explicit multi-ref', [
                self._need(['S001'], None, 'Smith separate authority'),
                self._need(['S001', 'S002'], 'The court applied Smith', 'Smith and Brown authority'),
            ], ['S003']),
        ]
        for label, needs, ns in cases:
            with self.subTest(label=label):
                result = self._validate(needs, ns)
                self.assertFalse(result.valid, result.errors)
                self.assertIn(result.failure_kind, ('ambiguous_anchor', 'anchor_coverage_mismatch'))
                self.assertEqual(result.resolved_needs, [])

    def test_exclusive_multi_unit_null_anchor_is_valid_and_subset_anchor_is_repairable(self):
        valid_multi = self._validate(
            [self._need(['S001', 'S002'], None, 'Smith and Brown legal authority')],
            ['S003'],
        )
        self.assertTrue(valid_multi.valid, valid_multi.errors)
        resolved = valid_multi.resolved_needs[0]
        self.assertEqual(resolved['anchor_resolution_mode'], 'full_unit_ref')
        self.assertEqual([a['source_unit_id'] for a in resolved['resolved_anchors']], ['S001', 'S002'])

        subset = self._validate(
            [self._need(['S001', 'S002'], 'The court applied Smith', 'Smith and Brown legal authority')],
            ['S003'],
        )
        self.assertFalse(subset.valid)
        self.assertEqual(subset.failure_kind, 'anchor_coverage_mismatch')
        self.assertEqual(subset.resolved_needs, [])

        typo = self._validate(
            [self._need(['S001'], "The court applied 'Smith'", 'Smith legal authority')],
            ['S002', 'S003'],
        )
        self.assertFalse(typo.valid)
        self.assertEqual(typo.failure_kind, 'anchor_not_found')
        self.assertEqual(typo.resolved_needs, [])

    def test_one_whole_sentence_null_and_two_explicit_needs_are_valid(self):
        valid_null = self._validate([self._need(['S001'], None, 'Smith authority rule')], ['S002', 'S003'])
        self.assertTrue(valid_null.valid, valid_null.errors)
        self.assertEqual(valid_null.resolved_needs[0]['anchor_resolution_mode'], 'full_unit_ref')

        valid_explicit = self._validate([
            self._need(['S001'], 'The court applied Smith', 'Smith authority rule'),
            self._need(['S001'], 'later followed Brown', 'Brown authority rule'),
        ], ['S002', 'S003'])
        self.assertTrue(valid_explicit.valid, valid_explicit.errors)
        self.assertEqual(len(valid_explicit.resolved_needs), 2)

    def test_utf8_source_round_trip_offsets_and_tampered_hash_fail_closed(self):
        text = 'La cour a appliqué la règle de Smith. Le tribunal a suivi Brown.'
        raw = (text + '\n').encode('utf-8')
        prepared = prepare_source(raw, {'paragraphs': [{'paragraph_handle': 'utf8-p', 'span_bytes': [0, len(text.encode('utf-8'))]}]},
                                  'synthetic-utf8.txt')
        self.assertTrue(validate_round_trip(prepared)['valid'])
        self.assertTrue(any(unit.byte_end - unit.byte_start != len(unit.text) for unit in prepared.units))
        tampered = raw.replace('appliqué'.encode(), 'appliqux'.encode())
        batch = plan_batches(prepared, self.tokenizer, PlannerConfig()).batches[0]
        reply = self._reply([self._need(['S001'], None, 'Smith authority rule')], ['S002'])
        result = validate_e_batch_response(batch, reply, tampered, self.tokenizer)
        self.assertFalse(result.valid)
        self.assertEqual(result.failure_kind, 'evidence_mismatch')

    def test_partial_anchor_is_not_silently_expanded_to_full_sentence(self):
        outcome = self._validate([self._need(['S001'], 'The court applied Smith', 'Smith authority rule')], ['S002', 'S003'])
        self.assertTrue(outcome.valid, outcome.errors)
        self.assertEqual(outcome.coverage_summary['partial_unit_anchor_units'], ['S001'])
        self.assertEqual(outcome.coverage_summary['explicit_negative_subspans'], [])

    def test_truncated_reply_is_rejected_without_accepting_a_need(self):
        outcome = validate_e_batch_response(
            self.batch,
            self._reply([self._need(['S001'], None, 'Smith authority rule')], ['S002', 'S003']),
            self.prepared.raw_bytes, self.tokenizer, finish_reason='length',
        )
        self.assertFalse(outcome.valid)
        self.assertEqual(outcome.failure_kind, 'truncated_length')
        self.assertEqual(outcome.resolved_needs, [])


if __name__ == '__main__':
    unittest.main()
