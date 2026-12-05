"""Decoder schemas own their fields; prompt edits cannot mutate them indirectly."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import socket
from unittest import TestCase, main
from unittest.mock import patch

from jsonschema import Draft202012Validator

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.context_manager_v2 import citation_contract, source_gate
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.tests.test_m6_adaptive import source


ROOT = Path(__file__).resolve().parents[4]


class SharedCatalogAliasingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.transport = ModalQwenTransport(ROOT / 'cache/tokenizers/qwen36_27b_fp8',
            remote_factory=lambda: (_ for _ in ()).throw(AssertionError('No provider')))

    def setUp(self):
        for name in ('connect', 'connect_ex'):
            patcher = patch.object(socket.socket, name, side_effect=AssertionError('No network'))
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_branch_detaches_nested_fields_without_changing_decoder_contract(self):
        properties = {'reason': {'type': 'string', 'minLength': 4, 'maxLength': 240},
                      'source_need_refs': {'type': 'array', 'items': {'type': 'string', 'enum': ['a', 'b']}}}
        original = deepcopy(properties)
        branch = Engine._branch('group_source_needs', properties)
        expected = {'type': 'object', 'additionalProperties': False, 'required': ['action', 'args'],
            'properties': {'action': {'const': 'group_source_needs'}, 'args': {
                'type': 'object', 'additionalProperties': False,
                'properties': original, 'required': list(original)}}}
        self.assertEqual(branch, expected)
        params = branch['properties']['args']
        self.assertIsNot(params['properties'], properties)
        params['properties'].pop('reason')
        params['properties']['source_need_refs']['items']['enum'].append('decoder-only')
        self.assertEqual(properties, original)
        properties['source_need_refs']['items']['enum'].append('prompt-only')
        self.assertNotIn('prompt-only', params['properties']['source_need_refs']['items']['enum'])

    def make_closed_survey(self, directory):
        tools = fixtures.PassageTools()
        tools.a = source('A', 'Prior notice is required. A meaningful opportunity to respond is required.')
        tools.query_paragraphs = ({'handle': 'p000001', 'span_bytes': tools.a.span_bytes},)
        policy = InputPolicy(self.transport, catalog_profile='compact_catalog_v2',
            instruction_profile='phase_instructions_v1', survey_completion_policy='model_controlled_v1',
            decision_contract=citation_contract.VERSION, citation_prompt_version='citation_v2',
            source_query_contract=source_gate.QUERY_CONTRACT)
        def construct(*args, **kwargs):
            return Engine(*args, **kwargs, input_policy=policy, decision_contract=citation_contract.VERSION,
                survey_completion_policy='model_controlled_v1', source_query_contract=source_gate.QUERY_CONTRACT)
        with patch.object(fixtures, 'Engine', side_effect=construct):
            engine, _ = fixtures.PassageReviewTests().make_engine(directory, tools=tools)
        engine.survey_first = True
        engine.identity_check_enabled = True
        prepared = engine.prepare(admit=False)
        items = []
        for ref, row in prepared['payload']['m6']['source_gate_segments'].items():
            if not row.get('proposition_selectable', True) or row.get('negative_only'):
                continue
            items.append({'paragraph_ref': row['paragraph_ref'], 'proposition_ref': ref,
                'decision': 'search_needed', 'attribution': 'court', 'reason_code': 'legal_proposition',
                'context_complete': True, 'retrieval_query': 'Notice and a meaningful opportunity to respond.'})
        self.assertEqual(len(items), 2)
        batch = {'action': 'assess_source_needs', 'args': {'items': items}}
        self.assertTrue(Draft202012Validator(prepared['manifest']['schema']).is_valid(batch))
        engine.step(batch)
        engine.step({'action': 'complete_source_survey', 'args': {'reason': 'Both scripted needs are ready.'}})
        return engine, tools

    def test_first_retrieval_compile_after_two_needs_keeps_schema_and_state_pure(self):
        with TemporaryDirectory(dir=ROOT / 'cache') as directory:
            engine, tools = self.make_closed_survey(directory)
            context, state, events = engine.context(), engine.state().snapshot(), engine.events()
            self.assertEqual(context['survey']['phase'], 'retrieval')
            self.assertEqual(sum(row['status'] == 'approved' for row in context['source_gate'].values()), 2)
            prepared = engine.prepare(admit=False)
            repeated = engine.prepare(admit=False)
            self.assertEqual(prepared, repeated)
            self.assertEqual(engine.context(), context)
            self.assertEqual(engine.state().snapshot(), state)
            self.assertEqual(engine.events(), events)
            self.assertEqual(tools.hybrid.queries, [])
            self.assertEqual(prepared['status'], 'ready')
            self.assertEqual(prepared['manifest']['cm_prompt_spec']['profile_id'], 'permit_selection')
            spec = prepared['manifest']['cm_prompt_spec']
            _, tokens = self.transport.verify_frozen_request(encode(prepared['payload']),
                prepared['manifest']['schema'], spec)
            self.assertEqual(tokens, prepared['input_tokens'])
            self.assertLessEqual(tokens, engine.harness.budget.max_payload_tokens)
            names = {tool['name'] for tool in prepared['payload']['available_tools']}
            self.assertIn('search_cases_by_issue', names)
            self.assertNotIn('group_source_needs', names)
            self.assertNotIn('revise_source_need', names)
            self.assertNotIn('resume_source_survey', names)


if __name__ == '__main__':
    main()
