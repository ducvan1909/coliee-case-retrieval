"""Regressions for the recovered action and conclusion contracts."""
import unittest
from types import SimpleNamespace

from jsonschema import Draft202012Validator

from pipeline_v2.experiments.context_manager_v2 import action_contract, grammar_compat, model_view
from pipeline_v2.experiments.context_manager_v2 import generation_recovery
from jsonschema.exceptions import ValidationError


class RecoveredActionContractTests(unittest.TestCase):
    def _review_recovery(self, context_before_success):
        digest = 'c' * 64
        engine = SimpleNamespace(
            generation_recovery_policy=generation_recovery.POLICY,
            harness=SimpleNamespace(identity=SimpleNamespace(query_source_hash=digest)),
        )
        context = {
            'survey': {'phase': 'retrieval'}, 'need_id': 'need-1', 'candidate_id': None,
            'query_conclusions': {}, 'candidate_conclusions': {}, 'source_gate_searches': {},
        }
        work = generation_recovery.review_work(engine, context, [])
        marker = {'version': generation_recovery.REVIEW_VERSION, 'work': work, 'failures': 1}
        events = [
            {'kind': 'request_result', 'cm_generation_recovery': marker},
            {'kind': 'snapshot', 'cm_context': context_before_success},
            {'kind': 'action_result', 'status': 'success'},
        ]
        return generation_recovery.pending(engine, context, events)

    def test_success_for_same_review_work_retires_old_recovery_marker(self):
        context = {
            'survey': {'phase': 'retrieval'}, 'need_id': 'need-1', 'candidate_id': None,
            'query_conclusions': {}, 'candidate_conclusions': {}, 'source_gate_searches': {},
        }
        self.assertIsNone(self._review_recovery(context))

    def test_success_for_different_review_work_does_not_retire_marker(self):
        context = {
            'survey': {'phase': 'retrieval'}, 'need_id': 'need-1', 'candidate_id': None,
            'query_conclusions': {'other': 'concluded'}, 'candidate_conclusions': {},
            'source_gate_searches': {},
        }
        marker = self._review_recovery(context)
        self.assertIsNotNone(marker)
        self.assertEqual(marker['failures'], 1)

    def test_nested_retired_release_field_is_removed_before_host_validation(self):
        nested = {
            'type': 'object',
            'properties': {'focus': {'type': 'string'}, 'ready': {'type': 'boolean'},
                           'release_requests': {'type': 'array'}},
            'required': ['focus', 'release_requests'],
            'additionalProperties': False,
        }
        params = {
            'type': 'object', 'properties': {'focus': {'type': 'string'}, 'ready': {'type': 'boolean'}},
            'required': ['focus'], 'additionalProperties': False,
            'anyOf': [nested],
        }
        action_contract._remove_inline_release(params)
        args = {'focus': 'citation', 'ready': True}
        self.assertTrue(Draft202012Validator(params).is_valid(args))
        self.assertFalse(Draft202012Validator(params).is_valid({**args, 'release_requests': []}))
        self.assertNotIn('release_requests', nested['properties'])

    def test_compact_view_only_mentions_controls_available_on_tools(self):
        payload = {'excerpts': [], 'm6': {}, 'available_tools': [
            {'name': 'read_case_passages', 'parameters': {'properties': {'ready': {'type': 'boolean'}}}}
        ]}
        wire = model_view._compact(payload)
        self.assertIn('ready', wire['m6']['evidence_controls'])
        self.assertNotIn('release_requests', wire['m6']['evidence_controls'])

    def test_unresolved_passage_query_uses_reason_while_legacy_uses_unresolved_reason(self):
        passage = {'action': 'conclude_search_query', 'args': {'reason': 'No supporting passage found.'}}
        grammar_compat.check_reason(passage, unresolved=True, passage_mode=True)
        with self.assertRaises(ValidationError):
            grammar_compat.check_reason({'action': 'conclude_search_query', 'args': {}},
                                        unresolved=True, passage_mode=True)
        legacy = {'action': 'conclude_search_query', 'args': {'unresolved_reason': 'No supporting passage found.'}}
        grammar_compat.check_reason(legacy, unresolved=True)


if __name__ == '__main__':
    unittest.main()
