"""Real pinned-tokenizer final wire fit, with provider access forbidden."""
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
from pipeline_v2.experiments.context_manager_v2 import citation_contract, source_gate, passage_review, query_review
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy, PromptBudgetExceeded
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import test_shared_query_source_context as shared_tests
from pipeline_v2.experiments.context_manager_v2.tests import test_retrieval_query_contract as contracts
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures

ROOT = Path(__file__).resolve().parents[4]


class SharedContextTokenFitTests(unittest.TestCase):
    def test_final_wire_exact_fit_and_one_token_overflow_keep_source(self):
        model = json.loads((ROOT/'pipeline_v2/configs/models/controller-qwen38.json').read_text())
        transport = ProfiledQwenTransport(ROOT/model['tokenizer_dir'], model_profile=model,
            remote_factory=lambda: (_ for _ in ()).throw(AssertionError('No provider')))
        actions = contracts.RetrievalQueryContractTests()
        with TemporaryDirectory() as directory:
            engine, _ = shared_tests.SharedContextTests().make(directory)
            engine.step(actions.action(engine.prepare(admit=False), 'assess_source_need',
                        decision='search_needed', retrieval_query='Notice fairness source decision'))
            engine.step(actions.action(engine.prepare(admit=False), 'complete_source_survey', reason='All source screened.'))
            engine.step(actions.action(engine.prepare(admit=False), 'search_cases_by_issue'))
            engine.step(lambda p: choose(p, 'open_candidate_passages'))
            opened = engine.prepare(admit=False)
            fields = fixtures.PassageReviewTests().identity_check_fields(opened)
            roles = {key: field['items'].get('enum', [])[:1] for key, field in fields.items()}
            engine.step({'action':'request_identity_check', 'args':{**roles, 'target_status':'bound'}})
            engine.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v2',
                instruction_profile='phase_instructions_v1', survey_completion_policy='model_controlled_v1',
                decision_contract=citation_contract.VERSION, citation_prompt_version='citation_v2',
                source_query_contract=source_gate.QUERY_CONTRACT)
            context = engine.context()
            query = query_review.active(engine._events(), context)
            packet = context['passage_session']['identity_packet']
            payload, schema, _, _ = passage_review._identity_view(engine, engine.state(), context, query, packet)
            wire, wire_schema, _, tokens, spec = engine._fit_review_payload(payload, schema)
            self.assertEqual(transport.verify_frozen_request(encode(wire), wire_schema, spec)[1], tokens)
            sources = query['source_need']['query_source_context']['rows']
            for row in sources:
                self.assertTrue(any(r['text'] == row['text'] for r in wire['excerpts']))
            budget = engine.harness.budget
            engine.harness.budget = replace(budget, max_payload_tokens=tokens)
            self.assertEqual(engine._fit_review_payload(payload, schema)[3], tokens)
            engine.harness.budget = replace(budget, max_payload_tokens=tokens-1)
            with self.assertRaises(PromptBudgetExceeded):
                engine._fit_review_payload(payload, schema)
            self.assertEqual(engine.context(), context)
            self.assertEqual(payload['m6']['query_source_context']['retrieval_query'],
                             query['source_need']['retrieval_query'])


if __name__ == '__main__':
    unittest.main()
