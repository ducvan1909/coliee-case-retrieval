"""Independent evidence structure and authenticity faults, mock keys only."""
import base64,copy,hmac,json,tempfile,unittest
from hashlib import sha256
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank.reconciliation_proof import decision,request_id,BlockedProof
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read

ROOT=Path(__file__).resolve().parents[4]
class ProofTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);root=Path(self.temp.name)
        snapshot=root/'snapshot';snapshot.mkdir();self.key=root/'mock.key';self.key.write_bytes(b'MOCK_ONLY_NOT_A_REAL_ISSUER')
        self.arm=read(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/fixtures/bundle.json')['arms'][0]
        bundle=read(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/fixtures/bundle.json')
        row={'id':'1'*32,'logical':'2'*64};self.row=row
        (snapshot/'measurement'/'attempts'/row['id']).mkdir(parents=True)
        self.state=dict(policy_sha256='6'*64,snapshot=str(snapshot),parent_digest='3'*64,parent_key='4'*64,
            arms={row['logical']:self.arm},bundle=bundle,unresolved=[row],success={},
            manifest={'measurement':'measurement','files':{}},
            policy={'mode':'mock','backend':{'workspace':'MOCK','function':'MOCK'},
                'dispatch_audit_sha256':'5'*64,'dispatch_window':{'start_utc':'2026-01-01T10:00:00+00:00','end_utc':'2026-01-01T10:01:00+00:00','max_clock_skew_seconds':1},
                'issuers':{'fixture':{'mode':'mock','algorithm':'HMAC-SHA256','key_path':str(self.key),'key_sha256':sha256(self.key.read_bytes()).hexdigest(),'kinds':['CAPTURE_INTEGRITY','BEFORE_SPAWN','BACKEND_NEGATIVE','COLLECT_CALL']}}})
    def envelope(self,kind,records):
        payload=dict(policy_sha256=self.state['policy_sha256'],kind=kind,parent_digest=self.state['parent_digest'],parent_key=self.state['parent_key'],
            attempt_id=self.row['id'],logical_id=self.row['logical'],request_id=request_id(self.arm,self.state['bundle']['scorer']),
            backend=self.state['policy']['backend'],mode='mock',records=records)
        data=json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
        return dict(issuer='fixture',payload=payload,signature=base64.b64encode(hmac.new(self.key.read_bytes(),data,sha256).digest()).decode())
    def capture(self):
        return self.envelope('CAPTURE_INTEGRITY',dict(writer_stop_id='event1',storage_epoch='epoch1',rollback_source='independent-monitor',rollback_start_event='e0',rollback_end_event='e1',rollback_result='NO_ROLLBACK',files_digest=fingerprint({}),wal_inventory={}))
    def presend(self):
        return dict(capture=self.capture(),resolution=self.envelope('BEFORE_SPAWN',dict(monitor_source='independent',stop_event_id='stop1',process_identity='MOCK_PROCESS',dispatch_audit_sha256='5'*64,stop_timestamp_utc='2026-01-01T10:00:00+00:00',phase='BEFORE_ADMISSION')))
    def test_no_proof_blocked(self):
        self.assertEqual(decision(self.state,None)['status'],'BLOCKED_UNKNOWN')
    def test_signed_before_spawn(self):
        self.assertEqual(decision(self.state,self.presend())['status'],'PRE_SEND_PROVEN')
    def test_tampered_attestation_rejected(self):
        proof=self.presend();proof['resolution']['payload']['parent_digest']='bad'
        with self.assertRaises(BlockedProof):decision(self.state,proof)
    def test_absence_does_not_override_submission(self):
        directory=Path(self.state['snapshot'])/'measurement/attempts'/self.row['id'];(directory/'submission.json').write_text('{}')
        with self.assertRaises(BlockedProof):decision(self.state,self.presend())
    def test_unknown_issuer_and_mock_downgrade_rejected(self):
        proof=self.presend();proof['resolution']['issuer']='unknown'
        with self.assertRaises(BlockedProof):decision(self.state,proof)
        proof=self.presend();self.state['policy']['mode']='real'
        with self.assertRaises(BlockedProof):decision(self.state,proof)
    def test_dispatch_audit_digest_pinned(self):
        proof=self.presend();proof['resolution']=self.envelope('BEFORE_SPAWN',{**proof['resolution']['payload']['records'],'dispatch_audit_sha256':'wrong'})
        with self.assertRaises(BlockedProof):decision(self.state,proof)
    def test_malformed_backend_window_rejected(self):
        records=dict(export_source='backend',start_utc='not-a-date',end_utc='earlier',retention_start_utc='invalid',clock_skew_bound='infinite',clock_skew_seconds=999,auth_scope='MOCK',pagination_root='root',pages=[dict(cursor=None,next_cursor=None,calls=[])],window_relation='COVERS_DISPATCH_TO_CONFIRMED_STOP_WITH_SKEW')
        proof=dict(capture=self.capture(),resolution=self.envelope('BACKEND_NEGATIVE',records))
        with self.assertRaises(BlockedProof):decision(self.state,proof)

    def test_signed_proof_cannot_move_to_another_policy_registry(self):
        proof=self.presend();self.state['policy_sha256']='7'*64
        with self.assertRaises(BlockedProof):decision(self.state,proof)
    def test_complete_backend_negative_and_wrong_scope_or_request(self):
        self.state['policy']['backend_auth_scope']='MOCK_FULL_FUNCTION_HISTORY'
        self.state['success']={self.row['logical']:{'receipt':{'call_id':'known','request_id':'known-request'}}}
        records=dict(export_source='signed-backend-export',start_utc='2026-01-01T09:59:00Z',
            end_utc='2026-01-01T10:02:00Z',retention_start_utc='2025-01-01T00:00:00Z',
            clock_skew_bound='independent-clock-audit',clock_skew_seconds=1,
            auth_scope='MOCK_FULL_FUNCTION_HISTORY',pagination_root='complete-export',
            pages=[dict(cursor=None,next_cursor=None,calls=[dict(call_id='known',request_id='known-request')])],
            window_relation='COVERS_DISPATCH_TO_CONFIRMED_STOP_WITH_SKEW')
        def proof(r):return dict(capture=self.capture(),resolution=self.envelope('BACKEND_NEGATIVE',r))
        self.assertEqual(decision(self.state,proof(records))['status'],'PRE_SEND_PROVEN')
        bad=copy.deepcopy(records);bad['auth_scope']='WRONG'
        with self.assertRaises(BlockedProof):decision(self.state,proof(bad))
        bad=copy.deepcopy(records);bad['pages'][0]['calls'][0]['request_id']='WRONG'
        with self.assertRaises(BlockedProof):decision(self.state,proof(bad))


    def test_phase_and_admission_must_agree(self):
        directory=Path(self.state['snapshot'])/'measurement/attempts'/self.row['id']
        scorer=self.state['bundle']['scorer']
        admission=dict(request_id=request_id(self.arm,scorer),function_id=scorer['function_id'],model=scorer['model'],revision=scorer['revision'],pair_count=len(self.arm['documents']))
        (directory/'admission.json').write_text(json.dumps(admission))
        with self.assertRaises(BlockedProof):decision(self.state,self.presend())
        proof=self.presend();records=proof['resolution']['payload']['records']
        records['phase']='AFTER_ADMISSION_BEFORE_SPAWN'
        proof['resolution']=self.envelope('BEFORE_SPAWN',records)
        self.assertEqual(decision(self.state,proof)['status'],'PRE_SEND_PROVEN')
    def test_recovered_mock_request_identity_is_checked(self):
        from pipeline_v2.experiments.cm4_controlled_rerank.continuation import validate_recovered
        scorer=self.state['bundle']['scorer'];tokens=self.arm['pair_tokens']
        raw=dict(logical_id=self.row['logical'],attempt_id=self.row['id'],mode='mock',call_id='target',
            model=scorer['model'],revision=scorer['revision'],scores=[.5]*len(tokens),
            pair_tokens=tokens,input_tokens=sum(tokens),output_tokens=0,request_id='wrong')
        resolution=dict(status='COLLECT_ONLY',call_id='target')
        with self.assertRaises(ValueError):validate_recovered(self.state,resolution,raw)
        raw['request_id']=request_id(self.arm,scorer)
        validate_recovered(self.state,resolution,raw)

if __name__=='__main__':unittest.main()

