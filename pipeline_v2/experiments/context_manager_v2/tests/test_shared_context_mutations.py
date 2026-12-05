"""Source-domain batch/group provenance probes; no provider or retrieval calls."""
from copy import deepcopy
from hashlib import sha256
import json
from types import SimpleNamespace
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.agent_harness.evidence import source_record
from pipeline_v2.tests.test_m6_adaptive import source
from pipeline_v2.experiments.context_manager_v2 import shared_query_source_context as shared
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.context_manager_v2 import citation_contract, evidence_packet
from jsonschema import Draft202012Validator
from pipeline_v2.experiments.context_manager_v2.tests import test_retrieval_query_contract as fixtures


class SharedContextMutationTests(unittest.TestCase):
    def test_context_ref_choices_do_not_expand_selected_ref_limit(self):
        refs = ['context-'+str(i) for i in range(20)]
        schema = citation_contract.native_parameters(refs, ['identity'], [],
            max_a_refs=evidence_packet.MAX_ROLE_REFS)
        args = {'citation_relation':'unresolved', 'a_refs':refs[:8],
                'identity_refs':[], 'b_refs':[], 'reason':'Source identity uncertain.'}
        validator = Draft202012Validator(schema)
        self.assertTrue(validator.is_valid(args))
        self.assertFalse(validator.is_valid({**args, 'a_refs':refs[:9]}))
        self.assertEqual(schema['properties']['a_refs']['items']['enum'], refs)

    def setUp(self):
        self.raw, self.context = fixtures.RetrievalQueryContractTests().context()
        self.row = source_record(source('000001.txt', self.raw.decode()))
        identity = SimpleNamespace(query_id='000001.txt', query_source_hash=self.row['source_hash'])
        self.engine = SimpleNamespace(query_source_context_policy=shared.POLICY,
            harness=SimpleNamespace(identity=identity), store=SimpleNamespace(verify=lambda row: None))

    def capture(self, before, request='writer-1', rows=None, visible=None):
        rows = rows or [self.row]
        visible = visible if visible is not None else rows
        wire = [{'ref':'alias'+str(i), 'text':r['text']} for i,r in enumerate(visible)]
        payload = json.dumps({'excerpts':wire})
        manifest = {'wire_aliases':{'alias'+str(i):r['ref'] for i,r in enumerate(visible)},
                    'payload_sha256':sha256(payload.encode()).hexdigest()}
        admission = {'request_id':request, 'payload':payload, 'excerpts':rows}
        shared.capture(self.engine, self.context, before, manifest, admission)

    def query(self, key):
        row = self.context['source_gate'][key]
        return {'source_need':{'query_source_context':row['query_source_context'],
                'retrieval_query':row['retrieval_query'], 'source_gate_ref':key,
                'a_supports':deepcopy(row.get('a_supports', [])),
                'a_anchor':{'span_bytes':row['proposition']['span_bytes']}}}

    def test_batch_binds_each_need_even_with_identical_search_queries(self):
        for row in self.context['source_gate'].values():
            row['retrieval_query'] = 'Identical search query for distinct targets'
        self.capture({'source_gate':{}})
        first = shared.for_query(self.engine, self.query('g1'))
        second = shared.for_query(self.engine, self.query('g2'))
        self.assertEqual(first['rows'], second['rows'])
        self.assertNotEqual(first['context_id'], second['context_id'])
        transplanted = self.query('g2')
        transplanted['source_need']['query_source_context'] = first
        with self.assertRaises(HarnessError):
            shared.for_query(self.engine, transplanted)

    def test_group_gets_new_writer_context_and_ungroup_restores_original(self):
        self.capture({'source_gate':{}})
        original = deepcopy(self.context['source_gate']['g1']['query_source_context'])
        before = deepcopy(self.context)
        fixtures.RetrievalQueryContractTests().group(self.context)
        self.capture(before, request='group-writer')
        grouped = shared.for_query(self.engine, self.query('g1'))
        self.assertNotEqual(grouped['context_id'], original['context_id'])
        self.assertEqual(grouped['writer_request_id'], 'group-writer')
        main = self.context['source_gate']['g1']
        main['a_supports'] = main.pop('ungrouped_a_supports')
        source_gate.restore_ungrouped_query(self.context['source_gate']['g1'])
        restored = shared.for_query(self.engine, self.query('g1'))
        self.assertEqual(restored, original)

    def test_only_actual_wire_rows_are_captured(self):
        hidden = source_record(source('000001.txt', self.raw.decode()).slice(0, 5))
        self.capture({'source_gate':{}}, rows=[self.row,hidden], visible=[self.row])
        self.assertEqual(self.context['source_gate']['g1']['query_source_context']['rows'], [self.row])

    def test_new_accepted_query_replaces_context_and_navigation_does_not(self):
        self.capture({'source_gate':{}})
        before = deepcopy(self.context)
        row = self.context['source_gate']['g1']
        row['retrieval_query'] = 'Revised source decision search'
        row['requested_args']['retrieval_query'] = row['retrieval_query']
        self.capture(before, request='revision-writer')
        value = deepcopy(shared.for_query(self.engine, self.query('g1')))
        self.assertEqual(value['writer_request_id'], 'revision-writer')
        before = deepcopy(self.context)
        row['status'] = 'searched'
        self.capture(before, request='navigation-only')
        self.assertEqual(row['query_source_context'], value)


if __name__ == '__main__':
    unittest.main()
