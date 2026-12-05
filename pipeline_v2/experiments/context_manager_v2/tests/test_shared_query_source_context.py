"""Offline writer-context provenance and review parity regressions."""
from copy import deepcopy
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import shared_query_source_context as shared
from pipeline_v2.experiments.context_manager_v2 import source_gate, query_review, citation_contract
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.experiments.context_manager_v2.tests import test_retrieval_query_contract as contracts
from pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet import fixture
from pipeline_v2.experiments.context_manager_v2.tests import test_evidence_packet as packets


class SharedContextTests(TestCase):
    def test_literal_binding_foreign_query_and_tampering(self):
        engine, query, raw, record = fixture()
        engine.query_source_context_policy = shared.POLICY
        row = record('A', [0, len(raw['A'])])
        value = shared.freeze([row], query_case='A', source_hash=row['source_hash'],
                              request_id='request-1', payload_sha256='payload', retrieval_query='Find source')
        query['source_need'] = {'query_source_context': value, 'retrieval_query': 'Find source'}
        self.assertEqual(shared.include(engine, query, [row]), [row])
        broken = deepcopy(value); broken['rows'][0]['text'] = 'other'
        with self.assertRaises(HarnessError): shared.validate(broken)
        query['source_need']['retrieval_query'] = 'other search'
        with self.assertRaises(HarnessError): shared.for_query(engine, query)
        query['source_need'] = {}
        with self.assertRaises(HarnessError): shared.for_query(engine, query)

    def make(self, directory):
        def construct(*args, **kwargs):
            return Engine(*args, **kwargs, survey_completion_policy='model_controlled_v1',
                          source_query_contract=source_gate.QUERY_CONTRACT,
                          decision_contract=citation_contract.VERSION,
                          query_source_context_policy=shared.POLICY)
        with patch.object(fixtures, 'Engine', side_effect=construct):
            engine, tools = fixtures.PassageReviewTests().make_engine(directory)
        engine.survey_first = True
        engine.identity_check_enabled = True
        return engine, tools

    def test_actual_writer_receipt_and_both_review_phases(self):
        actions = contracts.RetrievalQueryContractTests()
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory)
            engine.step(actions.action(engine.prepare(admit=False), 'assess_source_need',
                        decision='search_needed', retrieval_query='Notice fairness source decision'))
            decision = next(iter(engine.context()['source_gate'].values()))
            value = decision['query_source_context']
            self.assertEqual(value['rows'][0]['text'], tools.a.text)
            self.assertIn(value['writer_request_id'], engine.state().requests)
            engine.step(actions.action(engine.prepare(admit=False), 'complete_source_survey', reason='All source screened.'))
            engine.step(actions.action(engine.prepare(admit=False), 'search_cases_by_issue'))
            engine.step(lambda p: choose(p, 'open_candidate_passages'))
            prepared = engine.prepare(admit=False)
            self.assertEqual(prepared['manifest']['wire_aliases'].get(prepared['payload']['m6']['query_source_context']['context_id'], prepared['payload']['m6']['query_source_context']['context_id']), value['context_id'])
            fields = fixtures.PassageReviewTests().identity_check_fields(prepared)
            roles = {key: field['items'].get('enum', [])[:1] for key, field in fields.items()}
            engine.step({'action':'request_identity_check', 'args':{**roles, 'target_status':'bound'}})
            self.assertIn('identity_packet', engine.context()['passage_session'], str(engine.context()['passage_session']))
            final = engine.prepare(admit=False)
            self.assertEqual(final['manifest']['wire_aliases'].get(final['payload']['m6']['query_source_context']['context_id'], final['payload']['m6']['query_source_context']['context_id']), value['context_id'])
            self.assertEqual(final['payload']['m6']['query_source_context']['retrieval_query'], value['retrieval_query'])
            self.assertTrue(all(any(r['text'] == source['text'] for r in final['payload']['excerpts']) for source in value['rows']))
            restored, _ = self.make(directory)
            self.assertEqual(restored.context(), engine.context())
            again = restored.prepare(admit=False)
            self.assertEqual(final['payload'], again['payload'])
            context_ref = value['rows'][0]['ref']
            packet = engine.context()['passage_session']['identity_packet']
            self.assertIn(context_ref, packet['query_context_refs'])
            engine.step({'action':'conclude_candidate', 'args':{
                'citation_relation':'unresolved', 'reason':'The source identity remains unverified.',
                'a_refs':[next((k for k,v in final['manifest']['wire_aliases'].items() if v == context_ref), context_ref)], 'identity_refs':[], 'b_refs':[]}})
            self.assertIn('citation_edges', engine.context(), engine.context()['passage_session'].get('last_read_feedback'))
            conclusion = next(iter(engine.context()['citation_edges'].values()))
            self.assertEqual(conclusion['a_refs'], [context_ref])


    def test_unfit_identity_keeps_shared_context_and_draft(self):
        actions = contracts.RetrievalQueryContractTests()
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            engine.step(actions.action(engine.prepare(admit=False), 'assess_source_need',
                        decision='search_needed', retrieval_query='Notice fairness source decision'))
            original = next(iter(engine.context()['source_gate'].values()))['query_source_context']
            engine.step(actions.action(engine.prepare(admit=False), 'complete_source_survey', reason='All source screened.'))
            engine.step(actions.action(engine.prepare(admit=False), 'search_cases_by_issue'))
            engine.step(lambda p: choose(p, 'open_candidate_passages'))
            prepared = engine.prepare(admit=False)
            fields = fixtures.PassageReviewTests().identity_check_fields(prepared)
            roles = {key: field['items'].get('enum', [])[:1] for key, field in fields.items()}
            engine.input_policy = packets.PacketEngineTests().phase_policy()
            engine.step({'action':'request_identity_check', 'args':{**roles, 'target_status':'bound'}})
            local = engine.context()['passage_session']
            self.assertNotIn('identity_packet', local)
            self.assertTrue(local['review_evidence']['roles']['a_refs'])
            self.assertIn('packet_unfit', local['last_read_feedback'])
            self.assertEqual(next(iter(engine.context()['source_gate'].values()))['query_source_context'], original)

    def test_cross_need_and_source_choice_transplant_rejected(self):
        engine, query, raw, record = fixture()
        engine.query_source_context_policy = shared.POLICY
        row = record('A', [0, len(raw['A'])])
        value = shared.freeze([row], query_case='A', source_hash=row['source_hash'],
            request_id='request', payload_sha256='payload', retrieval_query='Find source',
            origin_need_id='gate-1', target_span=[0, 10])
        query['source_need'] = {'query_source_context':value, 'retrieval_query':'Find source',
            'source_gate_ref':'gate-2', 'a_anchor':{'span_bytes':[0,10]}}
        with self.assertRaises(HarnessError): shared.for_query(engine, query)
        query['source_need']['source_gate_ref'] = 'gate-1'
        query['source_need']['a_anchor']['span_bytes'] = [10,20]
        with self.assertRaises(HarnessError): shared.for_query(engine, query)
        query['source_need']['a_anchor']['span_bytes'] = [0,10]
        query['source_need']['a_supports'] = [{'role':'attribution', 'span_bytes':[20,30], 'text':'different'}]
        with self.assertRaises(HarnessError): shared.for_query(engine, query)

    def test_opt_in_replay_receipt_context_and_legacy_default(self):
        from pathlib import Path
        from pipeline_v2.experiments.cm4_modal_runtime.tests import test_query_replay_generation as replay
        if not (replay.SOURCE/'restored/work/native/session/events.sqlite3').is_file():
            self.skipTest('Exact historical export unavailable')
        with TemporaryDirectory(dir=replay.ROOT/'cache') as directory:
            legacy = replay.core.prepare(replay.ROOT, {'code':{'fixture':'0'*64}}, Path(directory)/'legacy', replay.part())
            self.assertNotIn('query_source_context_policy', legacy)
            plan = replay.core.prepare(replay.ROOT, {'code':{'fixture':'0'*64}}, Path(directory)/'new',
                                      replay.part(), query_source_context_policy=shared.POLICY)
            provider = replay.FakeProvider(plan)
            result = replay.generation.run(replay.ROOT, Path(directory)/'new', plan, lambda _:None,
                method=provider, resolve=provider.resolve, wait=provider.wait)
            replay.generation.validate_complete(plan, result['generations'])
            for item in plan['items']:
                value = result['generations'][item['id']]['query_source_context']
                self.assertEqual(value['origin_need_id'], item['id'])
                self.assertEqual(value['rows'][0]['text'], item['raw_context']['text'])
                self.assertEqual(value['writer_request_id'], result['generations'][item['id']]['request_id'])
