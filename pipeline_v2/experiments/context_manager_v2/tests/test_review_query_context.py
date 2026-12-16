"""M2b.2 safety counterexamples: source membership is not dependency closure.

These synthetic fixtures guard conservative retention; they are not historical
replacement fixtures or positive evidence authorizing writer-row exclusion.
"""
from copy import deepcopy
from tempfile import TemporaryDirectory
from unittest import TestCase

from pipeline_v2.experiments.context_manager_v2 import shared_query_source_context as shared
from pipeline_v2.experiments.context_manager_v2 import action_contract, query_review
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet import fixture
from pipeline_v2.experiments.context_manager_v2.tests import test_shared_query_source_context as shared_fixtures
from pipeline_v2.experiments.context_manager_v2.tests import test_retrieval_query_contract as contracts
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures


def counterexample():
    engine, query, raw, record = fixture()
    parts = [b'The following quotation was attributed to the earlier court. ',
             b'That court applied this rule. ',
             b'The same attribution explains a separate authority. ',
             b'A nested quotation supplies the antecedent. ',
             b'The remaining context has no recorded need membership. ']
    raw['A'] = b''.join(parts)
    rows, offset = [], 0
    for index,text in enumerate(parts):
        rows.append(record('A',[offset,offset+len(text)],{
            'source_unit_id':'sentence-'+str(index),
            'source_label':'other need' if index != 1 else 'active need'}))
        offset += len(text)
    engine.harness.identity.query_source_hash = rows[0]['source_hash']
    engine.query_source_context_policy = shared.POLICY
    anchor = {'span_bytes':rows[1]['span_bytes'],'text':rows[1]['text']}
    value = shared.freeze(rows,query_case='A',source_hash=rows[0]['source_hash'],
        request_id='writer-request',payload_sha256='writer-payload',retrieval_query='Find active source',
        origin_need_id='active-need',target_span=anchor['span_bytes'],target_supports=[])
    query['source_need'] = {'query_source_context':value,'retrieval_query':value['retrieval_query'],
        'source_gate_ref':'active-need','a_anchor':anchor,'a_supports':[]}
    return engine,query,rows,value


class QueryContextRetentionTests(TestCase):
    def test_other_need_membership_disjoint_anchors_empty_supports_are_not_exclusion(self):
        engine,query,rows,value = counterexample()
        original = deepcopy(value)
        # The unrelated primary anchor is disjoint, but its introducing row is
        # also an antecedent/attribution source for the active target.
        query['other_need'] = {'a_anchor':deepcopy(rows[0]),'source_refs':['sentence-0']}
        kept = shared.include(engine,query,[rows[1]])
        self.assertEqual({r['ref'] for r in kept},{r['ref'] for r in rows})
        self.assertEqual(value,original)
        self.assertTrue(all(any(r['text']==row['text'] for r in kept) for row in rows))

    def test_row_order_labels_and_source_unit_membership_do_not_select_context(self):
        engine,query,rows,value = counterexample()
        for ordering in (rows,list(reversed(rows)),rows[2:]+rows[:2]):
            value = shared.freeze(ordering,query_case='A',source_hash=rows[0]['source_hash'],
                request_id='writer-request',payload_sha256='writer-payload',retrieval_query='Find active source',
                origin_need_id='active-need',target_span=rows[1]['span_bytes'],target_supports=[])
            query['source_need']['query_source_context'] = value
            self.assertEqual(shared.include(engine,query,[]),ordering)
            payload = {'m6':{}}
            shared.metadata(engine,query,payload)
            self.assertEqual(payload['m6']['query_source_context']['source_refs'],[r['ref'] for r in ordering])

    def test_active_support_shared_pending_unknown_rows_and_snapshot_remain(self):
        engine,query,rows,value = counterexample()
        support = {'role':'attribution','span_bytes':rows[0]['span_bytes'],'text':rows[0]['text']}
        value = shared.freeze(rows,query_case='A',source_hash=rows[0]['source_hash'],
            request_id='writer-request',payload_sha256='writer-payload',retrieval_query='Find active source',
            origin_need_id='active-need',target_span=rows[1]['span_bytes'],target_supports=[support])
        query['source_need'].update(query_source_context=value,a_supports=[support])
        query['pending_context'] = {'requested_span':rows[3]['span_bytes'],'status':'pending'}
        query['shared_source_refs'] = [rows[2]['ref']]
        original = deepcopy(value)
        kept = shared.include(engine,query,[])
        self.assertEqual(kept,rows)
        kept[0]['text'] = 'Local caller mutation'
        self.assertEqual(value,original)
        shared.validate(value)

    def test_actual_writer_normal_frozen_final_wire_receipt_commit_reopen(self):
        helper = shared_fixtures.SharedContextTests()
        actions = contracts.RetrievalQueryContractTests()
        with TemporaryDirectory() as directory:
            engine,tools = helper.make(directory)
            engine.action_contract_enabled = True
            engine.step(actions.action(engine.prepare(admit=False),'assess_source_need',
                decision='search_needed',retrieval_query='Notice fairness source decision'))
            value = deepcopy(next(iter(engine.context()['source_gate'].values()))['query_source_context'])
            engine.step(actions.action(engine.prepare(admit=False),'complete_source_survey',reason='All source screened.'))
            engine.step(actions.action(engine.prepare(admit=False),'search_cases_by_issue'))
            engine.step(lambda p:choose(p,'open_candidate_passages'))
            normal = engine.prepare(admit=False)
            self.assertTrue(set(r['ref'] for r in value['rows']).issubset(
                action_contract.visible_refs(normal['payload'],normal['manifest']['excerpts'],normal['manifest']['wire_aliases'])))
            fields = fixtures.PassageReviewTests().identity_check_fields(normal)
            roles = {key:field['items'].get('enum',[])[:1] for key,field in fields.items()}
            engine.step({'action':'request_identity_check','args':{**roles,'target_status':'bound'}})
            frozen = engine.prepare(admit=False)
            self.assertEqual(shared.for_query(engine,query_review.active(engine._events(),engine.context())),value)
            visible = action_contract.visible_refs(frozen['payload'],frozen['manifest']['excerpts'],frozen['manifest']['wire_aliases'])
            self.assertTrue(set(r['ref'] for r in value['rows']).issubset(visible))
            self.assertEqual(frozen['payload']['m6']['query_source_context']['source_refs'],
                [next((alias for alias,ref in frozen['manifest']['wire_aliases'].items() if ref==row['ref']),row['ref']) for row in value['rows']])
            engine.step({'action':'conclude_candidate','args':{'citation_relation':'unresolved',
                'reason':'The source identity remains unverified.','a_refs':frozen['payload']['m6']['query_source_context']['source_refs'][:1],
                'identity_refs':[],'b_refs':[]}})
            restored,_ = helper.make(directory)
            self.assertEqual(restored.context(),engine.context())
            self.assertEqual(restored.state().usage(),engine.state().usage())
            self.assertEqual(next(iter(restored.context()['source_gate'].values()))['query_source_context'],value)
