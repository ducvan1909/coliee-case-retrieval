"""Small synthetic protocol tests; no semantic labels or pilot reads."""
import unittest
from pathlib import Path
from pipeline_v2.reviews.cm4_q41_citation_audit.audit import pair_inventory,audit,EXPECTED,scoped

class AuditTests(unittest.TestCase):
    def fixture(self):
        scope=dict(query_case_id='000001.txt',need_id='n',search_query_id='s')
        c=dict(candidate_id='000002.txt',need_id='n',query_id='s',decision='not_select',request_id='r',action_id='a',source_binding=dict(query_case_id='000001.txt',need_id='n',query_id='s',candidate_id='000002.txt'))
        return dict(sessions=[dict(session_id='one',variant='BASELINE',scope=scope,shortlist=['000002.txt','000003.txt'],conclusions={'000002.txt':c})])
    def test_pending_is_separate(self):
        rows=pair_inventory(self.fixture());self.assertEqual([r['decision'] for r in rows],['not_select','PENDING'])
    def test_full_tuple_retains_variants(self):
        value=self.fixture();other=dict(value['sessions'][0],session_id='two',variant='CONTEXT');value['sessions'].append(other)
        rows=pair_inventory(value);self.assertEqual(len(rows),4);self.assertEqual(len({r['pair_id'] for r in rows}),4)
    def test_cross_need_conclusion_rejected(self):
        value=self.fixture();value['sessions'][0]['conclusions']['000002.txt']['source_binding']['need_id']='other'
        with self.assertRaises(ValueError):pair_inventory(value)
    def test_forged_digest_cannot_attest_mutated_object(self):
        with self.assertRaises(ValueError):audit(Path('.'),self.fixture(),EXPECTED,b'{}')
    def test_path_escape_and_forbidden_alias_rejected(self):
        for path in ('../outside','EVALUATION.json','p4_locked_final.json'):
            with self.assertRaises(ValueError):scoped(Path('.').resolve(),path)



class HostProofTests(unittest.TestCase):
    def fixture(self):
        from pipeline_v2.reviews.cm4_q41_citation_audit.audit import digest,encode
        payload=dict(excerpts=[],available_tools=[dict(name='conclude_candidate',parameters=dict(type='object',properties=dict(refs=dict(spec_ref='s1')),required=['refs'],additionalProperties=False))],m6=dict(tool_field_specs=dict(s1=dict(type='array',items=dict(type='string',enum=['r1'])))))
        manifest=dict(request_id='r',excerpts=[],schema={'type':'object'},payload_sha256=digest(encode(payload)),excerpts_sha256=digest(encode([])),schema_sha256=digest(encode({'type':'object'})))
        prepared=dict(payload=payload,manifest=manifest)
        admission=dict(request_id='r',payload=encode(payload).decode(),cm_manifest_sha256=digest(encode(manifest)))
        provider=dict(request_id='r',binding='bound',action='{"action":"conclude_candidate","args":{"refs":["r1"]}}')
        return prepared,admission,provider
    def test_valid_host_and_schema_are_bounded_proofs(self):
        from pipeline_v2.reviews.cm4_q41_citation_audit.audit import host_proof,cite_schema_proof
        p,a,r=self.fixture();self.assertTrue(host_proof(p,a,r,'bound','r')['host_payload_proof'].startswith('HOST_'))
        self.assertEqual(cite_schema_proof(p,r),'CITE_SCHEMA_BRANCH_VALIDATED_NOT_SEMANTICS')
    def test_payload_mutation_cannot_claim_host_proof(self):
        from pipeline_v2.reviews.cm4_q41_citation_audit.audit import host_proof
        p,a,r=self.fixture();p['payload']['extra']='changed'
        self.assertTrue(host_proof(p,a,r,'bound','r')['host_payload_proof'].startswith('UNKNOWN'))
    def test_manifest_schema_excerpts_hash_mutations_are_unknown(self):
        from pipeline_v2.reviews.cm4_q41_citation_audit.audit import host_proof
        for key in ('payload_sha256','schema_sha256','excerpts_sha256'):
            p,a,r=self.fixture();p['manifest'][key]='0'*64
            self.assertTrue(host_proof(p,a,r,'bound','r')['host_payload_proof'].startswith('UNKNOWN'))
        p,a,r=self.fixture();a['cm_manifest_sha256']='0'*64
        self.assertTrue(host_proof(p,a,r,'bound','r')['host_payload_proof'].startswith('UNKNOWN'))
    def test_wrong_receipt_binding_or_rid_cannot_claim_host_proof(self):
        from pipeline_v2.reviews.cm4_q41_citation_audit.audit import host_proof
        p,a,r=self.fixture();r['binding']='wrong'
        self.assertTrue(host_proof(p,a,r,'bound','r')['host_payload_proof'].startswith('UNKNOWN'))
        r['request_id']='other'
        with self.assertRaises(ValueError):host_proof(p,a,r,'bound','r')
    def test_schema_wrong_alias_or_unresolved_spec_never_validated(self):
        from pipeline_v2.reviews.cm4_q41_citation_audit.audit import cite_schema_proof
        p,a,r=self.fixture();r['action']='{"action":"conclude_candidate","args":{"refs":["wrong"]}}'
        self.assertEqual(cite_schema_proof(p,r),'UNKNOWN_SCHEMA_MISMATCH')
        p['payload']['m6']['tool_field_specs']={}
        self.assertEqual(cite_schema_proof(p,r),'UNKNOWN_SCHEMA_OR_SPEC_PROOF')
        p,a,r=self.fixture();p['payload']['available_tools'][0]['parameters']={'type':42}
        self.assertEqual(cite_schema_proof(p,r),'UNKNOWN_SCHEMA_OR_SPEC_PROOF')
    def test_same_text_wrong_case_span_or_source_cannot_map_wire_alias(self):
        from pipeline_v2.reviews.cm4_q41_citation_audit.audit import wire_aliases
        item=dict(ref='canonical',case_id='000001.txt',span_bytes=[0,3],text='abc',source_hash='a'*64)
        wire=dict(item,ref='r1');self.assertEqual(wire_aliases(item,[wire]),['r1'])
        for key,value in [('case_id','000002.txt'),('source_hash','b'*64),('span_bytes',[1,4])]:
            self.assertEqual(wire_aliases(item,[dict(wire,**{key:value})]),[])

class PacketProofTests(unittest.TestCase):
    def test_packet_role_subset_never_claims_gate_authority(self):
        from pipeline_v2.reviews.cm4_q41_citation_audit.audit import packet_role_proof
        c=dict(source_binding={'need_id':'n'},a_refs=['q'],identity_refs=['i'],b_refs=['b'])
        packet=dict(binding={'need_id':'n'},roles=dict(a_refs=['q'],b_identity_refs=['i'],b_rule_refs=['b']))
        admission=dict(cm_context=dict(passage_session=dict(review_evidence=packet)))
        self.assertEqual(packet_role_proof(c,admission),'PACKET_SOURCE_AND_ROLE_SUBSETS_MATCH_NOT_GATE_AUTHORITY')
        packet['binding']={'need_id':'other'}
        self.assertEqual(packet_role_proof(c,admission),'UNKNOWN_PACKET_SOURCE_BINDING')
        packet['binding']={'need_id':'n'};packet['roles']['b_rule_refs']=[]
        self.assertEqual(packet_role_proof(c,admission),'UNKNOWN_PACKET_SELECTED_ROLE_REFS')

if __name__=='__main__':unittest.main()
