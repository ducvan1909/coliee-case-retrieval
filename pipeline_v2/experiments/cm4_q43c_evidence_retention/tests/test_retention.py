import copy
from hashlib import sha256
import unittest
from pipeline_v2.experiments.cm4_q43c_evidence_retention.coverage import compare
from pipeline_v2.experiments.cm4_q43c_evidence_retention.retention import verified_rows, reuse_check


class RetentionTests(unittest.TestCase):
    def fixture(self):
        raw = 'École context'.encode('utf-8')
        required = [dict(case_id='001001.txt', source_hash=sha256(raw).hexdigest(), span_bytes=[0, len(raw)], ref='canonical')]
        wire = [dict(case_id='001001.txt', span_bytes=[0, len(raw)], ref='r9', text=raw.decode())]
        return raw, required, wire

    def test_wire_rows_are_bound_to_literal_bytes_and_full_source_hash(self):
        raw, required, wire = self.fixture()
        result = verified_rows(required, wire, lambda case: raw)
        self.assertTrue(compare(required, result)['preserved'])

    def test_same_length_text_mutation_is_rejected(self):
        raw, required, wire = self.fixture()
        wire[0]['text'] = wire[0]['text'].replace('context', 'changed')
        with self.assertRaises(ValueError):
            verified_rows(required, wire, lambda case: raw)

    def test_wrong_source_hash_and_unbound_case_are_rejected(self):
        raw, required, wire = self.fixture()
        wire[0]['source_hash'] = '0' * 64
        with self.assertRaises(ValueError):
            verified_rows(required, wire, lambda case: raw)
        wire[0].pop('source_hash')
        wire[0]['case_id'] = '001002.txt'
        with self.assertRaises(ValueError):
            verified_rows(required, wire, lambda case: raw)

    def test_mid_utf8_cut_and_invalid_span_are_rejected(self):
        raw, required, wire = self.fixture()
        for span in ([1, len(raw)], [0, 1], [True, len(raw)], [0, len(raw)+1]):
            changed = copy.deepcopy(wire)
            changed[0]['span_bytes'] = span
            with self.assertRaises(ValueError):
                verified_rows(required, changed, lambda case: raw)

    def prepared(self, required, role='a_refs'):
        rows = [dict(required[0], ref='canonical')]
        schema = {'anyOf': [{'properties': {'action': {'const': 'conclude_candidate'},
                   'args': {'properties': {role: {'items': {'enum': ['r9']}}}}}}]}
        return dict(manifest=dict(excerpts=rows, wire_aliases=dict(r9='canonical'), schema=schema))

    def test_current_visible_query_reference_can_be_reused_without_gate_claim(self):
        raw, required, wire = self.fixture()
        result = reuse_check(self.prepared(required), required[0], compare)
        self.assertTrue(result['available'])
        self.assertEqual(result['final_gate_readiness'], 'UNKNOWN')

    def test_visible_but_wrong_role_cannot_be_reused(self):
        raw, required, wire = self.fixture()
        result = reuse_check(self.prepared(required, 'b_refs'), required[0], compare)
        self.assertTrue(result['currently_visible'])
        self.assertFalse(result['available'])

    def test_partial_current_coverage_cannot_reuse_full_offer(self):
        raw, required, wire = self.fixture()
        prepared = self.prepared(required)
        prepared['manifest']['excerpts'][0]['span_bytes'] = [0, 5]
        self.assertFalse(reuse_check(prepared, required[0], compare)['available'])

    def test_split_current_query_refs_can_cover_one_target(self):
        raw, required, wire = self.fixture()
        prepared = self.prepared(required)
        prepared['manifest']['excerpts'] = [dict(required[0], ref='first', span_bytes=[0, 5]),
                                            dict(required[0], ref='second', span_bytes=[5, len(raw)])]
        prepared['manifest']['wire_aliases'] = dict(r9='first', r10='second')
        prepared['manifest']['schema']['anyOf'][0]['properties']['args']['properties']['a_refs']['items']['enum'].append('r10')
        self.assertTrue(reuse_check(prepared, required[0], compare)['available'])
