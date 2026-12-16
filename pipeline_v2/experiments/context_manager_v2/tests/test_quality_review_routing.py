"""Q1 regression: exact Review rendering, with no provider calls."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import encode, HarnessError
from pipeline_v2.experiments.context_manager_v2 import prompt_profiles as profiles, passage_review
from .test_review_evidence_lifecycle import opened_pending, complete_compiler
from .test_prompt_profiles import transport_fixtures
from .test_review_evidence_lifecycle import review_fixtures
from pipeline_v2.experiments.context_manager_v2.cli import choose


class QualityReviewRoutingTests(TestCase):
    def policy(self, directory, profile='phase_instructions_v1'):
        transport = transport_fixtures.ModalQwenTransportTests().build_transport(
            Path(directory), lambda: self.fail('No remote calls'))
        return profiles.InputPolicy(transport, instruction_profile=profile,
            decision_contract='citation_v1', citation_prompt_version='citation_v2')

    def test_actual_pending_prepare_routes_to_evidence_and_preserves_gate(self):
        with TemporaryDirectory() as directory:
            _, engine, _ = opened_pending(directory)
            engine.input_policy = self.policy(directory)
            before, seq, usage = deepcopy(engine.context()), engine._runtime.last_seq, deepcopy(engine.state().usage())
            first = engine.prepare(admit=False)
            second = engine.prepare(admit=False)
            spec = first['manifest']['cm_prompt_spec']
            self.assertEqual(spec['profile_id'], 'candidate_evidence')
            self.assertEqual(first['payload'], second['payload'])
            names = {t['name'] for t in first['payload']['available_tools']}
            self.assertIn('release_requested_evidence', names)
            self.assertFalse(names & {'conclude_candidate', 'request_identity_check'})
            self.assertTrue(first['payload']['m6']['requested_evidence'])
            self.assertNotIn('Return the offered conclude_candidate schema', spec['instructions'])
            self.assertNotIn(profiles.RETRIEVAL_QUERY_GUIDANCE, spec['instructions'])
            self.assertEqual(engine.context(), before)
            self.assertEqual(engine._runtime.last_seq, seq)
            self.assertEqual(engine.state().usage(), usage)
            engine.input_policy.transport.verify_frozen_request(encode(first['payload']), first['manifest']['schema'], spec)

    def test_explicit_full_preserved_with_pending(self):
        with TemporaryDirectory() as directory:
            _, engine, _ = opened_pending(directory)
            engine.input_policy = self.policy(directory, 'full')
            prepared = engine.prepare(admit=False)
            spec = prepared['manifest']['cm_prompt_spec']
            self.assertEqual(spec['profile_id'], 'full')
            self.assertEqual(spec['instructions'], engine.input_policy.transport._instructions)

    def test_final_wire_covered_scope_uses_normal_review(self):
        with TemporaryDirectory() as directory:
            _, engine, _ = opened_pending(directory)
            engine.input_policy = self.policy(directory)
            before = deepcopy(engine.context())
            engine.harness.budget = replace(engine.harness.budget, max_payload_tokens=100000)
            # This transport's synthetic counter counts characters; isolate
            # routing from its module-level production context-token limit.
            engine.input_policy.transport.max_context_tokens = 200000
            with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
                prepared = engine.prepare(admit=False)
            self.assertEqual(prepared['manifest']['cm_prompt_spec']['profile_id'], 'candidate_review')
            names = {t['name'] for t in prepared['payload']['available_tools']}
            self.assertIn('conclude_candidate', names)
            self.assertNotIn('release_requested_evidence', names)
            self.assertEqual(engine.context(), before)

    def test_unknown_mode_and_unknown_tools_remain_full(self):
        for mode in ('assessment', 'unknown'):
            self.assertEqual(profiles.phase_for({'m6': {'cm_context': {'mode': mode}},
                'available_tools': [{'name': 'unknown_action'}]}), 'full')

    def test_context_cap_keeps_conservative_pending_menu(self):
        with TemporaryDirectory() as directory:
            _, engine, _ = opened_pending(directory)
            engine.input_policy = self.policy(directory)
            engine.harness.budget = replace(engine.harness.budget, max_payload_tokens=100000)
            with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
                prepared = engine.prepare(admit=False)
            self.assertEqual(prepared['manifest']['cm_prompt_spec']['profile_id'], 'candidate_evidence')
            names = {t['name'] for t in prepared['payload']['available_tools']}
            self.assertNotIn('conclude_candidate', names)
            self.assertIn('release_requested_evidence', names)

    def test_real_policy_receipt_reopen_and_single_commit(self):
        with TemporaryDirectory() as directory:
            _, engine, tools = opened_pending(directory)
            engine.input_policy = self.policy(directory)
            prepared = engine.prepare()
            self.assertEqual(prepared['manifest']['cm_prompt_spec']['profile_id'], 'candidate_evidence')
            engine.reply(prepared['request_id'], choose(prepared, 'return_to_candidates',
                reason='Preserve pending evidence for this candidate case.'))
            reopened, _ = review_fixtures.PassageReviewTests().make_engine(directory, tools=tools)
            reopened.action_contract_enabled = reopened.identity_check_enabled = True
            self.assertEqual(reopened.state().pending_action['request_id'], prepared['request_id'])
            reopened.execute_pending()
            seq, usage = reopened._runtime.last_seq, deepcopy(reopened.state().usage())
            with self.assertRaises(HarnessError):
                reopened.execute_pending()
            self.assertEqual(reopened._runtime.last_seq, seq)
            self.assertEqual(reopened.state().usage(), usage)

    def test_registry_fingerprint_and_frozen_template_guard(self):
        with TemporaryDirectory() as directory:
            policy = self.policy(directory)
            old = deepcopy(policy.registry)
            old['templates'].pop('candidate_evidence')
            old['version'] = old['version'].replace('-pending-review-routing-v1', '')
            with self.assertRaises(HarnessError):
                profiles.InputPolicy(policy.transport, decision_contract='citation_v1',
                    citation_prompt_version='citation_v2', frozen_registry=old)
            self.assertIn('pending-review-routing-v1', policy.registry['version'])
            payload = {'max_output_tokens': 64, 'm6': {'cm_context': {'mode': 'assessment'},
                       'requested_evidence': [{'request_key': 'pending'}]},
                       'available_tools': [{'name': 'release_requested_evidence',
                                            'parameters': {'type': 'object', 'properties': {}}}],
                       'last_action_feedback': {}, 'excerpts': []}
            legacy = profiles.InputPolicy(policy.transport, instruction_profile='phase_instructions_v1')
            _, _, spec = legacy.prepare(payload, {'type': 'object'}, max_payload_tokens=100000)
            self.assertEqual(spec['profile_id'], 'full')
            self.assertNotEqual(legacy.fingerprint, policy.fingerprint)

    def test_pending_recovery_uses_existing_supplement(self):
        with TemporaryDirectory() as directory:
            _, engine, _ = opened_pending(directory)
            engine.input_policy = self.policy(directory)
            prepared = engine.prepare(admit=False)
            wire = deepcopy(prepared['payload'])
            wire['last_action_feedback']['tool_repair'] = 'Rejected action fields'
            _, _, spec = engine.input_policy.prepare(wire, prepared['manifest']['schema'], max_payload_tokens=100000)
            self.assertIn(profiles.RECOVERY, spec['instructions'])

    def test_identity_navigation_survey_unchanged(self):
        for mode, tool, expected in [('identity_check', 'conclude_candidate', 'identity_only'),
                ('results', 'show_context_page', 'candidate_list'), ('query', 'assess_source_need', 'source_survey')]:
            self.assertEqual(profiles.phase_for({'m6': {'cm_context': {'mode': mode}},
                'available_tools': [{'name': tool}]}), expected)
