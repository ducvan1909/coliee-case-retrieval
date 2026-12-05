"""Model-controlled closure changes prompt policy, not the legacy baseline."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import encode, HarnessError
from pipeline_v2.experiments.context_manager_v2.live import SURVEY_FIRST_INSTRUCTIONS
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import (
    InputPolicy, phase_for, registry, survey_instructions,
)
from pipeline_v2.tests import test_m4_modal_qwen as transport_fixtures


def packet(phase='survey', tools=('complete_source_survey',)):
    return {'max_output_tokens': 1024, 'available_tools': [{'name': name} for name in tools],
            'm6': {'source_survey': {'policy': 'model_controlled_v1', 'phase': phase},
                   'cm_context': {'mode': 'query_leaf'}}, 'excerpts': []}


class ModelSurveyPromptTests(unittest.TestCase):
    def test_explicit_phase_wins_over_complete_only_and_early_group_tools(self):
        for names in [('complete_source_survey',), ('reopen_source_region',),
                      ('group_source_needs',), ('assess_source_need', 'group_source_needs')]:
            self.assertEqual(phase_for(packet(tools=names)), 'source_survey')
        self.assertEqual(phase_for(packet('retrieval', ('resume_source_survey',))), 'permit_selection')
        with self.assertRaises(HarnessError):
            phase_for(packet('invalid'))

    def test_full_and_phase_guidance_allow_survey_closure_without_claiming_full_case(self):
        self.assertEqual(survey_instructions(SURVEY_FIRST_INSTRUCTIONS), SURVEY_FIRST_INSTRUCTIONS)
        legacy = registry()
        controlled = registry('model_controlled_v1')
        self.assertIn('Survey the entire query case before searching.', legacy['templates']['source_survey'])
        for text in [survey_instructions(SURVEY_FIRST_INSTRUCTIONS, 'model_controlled_v1'),
                     controlled['templates']['source_survey']]:
            self.assertNotIn('Survey the entire query case before searching.', text)
            self.assertIn('SURVEY PHASE', text)
            self.assertIn('complete_source_survey', text)
            self.assertIn('Unread and unresolved work is preserved', text)
            self.assertIn('new source needs', text)
        self.assertIn('partial', controlled['templates']['source_survey'])
        self.assertNotIn('Do not claim completion while work is unresolved.',
                         controlled['templates']['source_survey'])
        self.assertIn('Do not claim completion while work is unresolved.', legacy['templates']['source_survey'])

    def test_registry_policy_frozen_and_exact_count_uses_the_chosen_phase(self):
        with TemporaryDirectory() as directory:
            transport = transport_fixtures.ModalQwenTransportTests().build_transport(
                Path(directory), lambda: self.fail('Provider execution is forbidden'))
            policy = InputPolicy(transport, instruction_profile='phase_instructions_v1',
                frozen_registry=registry('model_controlled_v1'), survey_completion_policy='model_controlled_v1')
            body, tokens, spec = policy.prepare(packet(), {'type': 'object'}, max_payload_tokens=20000)
            self.assertEqual(spec['profile_id'], 'source_survey')
            self.assertEqual(tokens, transport.verify_frozen_request(encode(body), {'type': 'object'}, spec)[1])
            with self.assertRaises(HarnessError):
                InputPolicy(transport, survey_completion_policy='model_controlled_v1', frozen_registry=registry())
