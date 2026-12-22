"""Strict request preflight negative tests without native imports/network."""
import copy,hashlib,json,unittest
from pipeline_v2.experiments.cm4_r36_replay.preflight import validate_fixture

def fixture():
 scope=dict(query_case_id='query.txt',run_id='run',need_id='need',search_query_id='search')
 event=dict(seq=1,kind='run_created',config={'identity':{'query_id':'query.txt'}});raw=(json.dumps(event)+'\n').encode();plan=dict(query_id='query.txt');obs=dict(query_case='query.txt',m6_source_need={'source_need_id':'need'},cm4_passage_review=True,hits=[])
 action=dict(kind='action_started',action_id='search',request_id='request',action={'action':'search_corpus','args':{'_m6_need':{'source_need_id':'need'}}})
 proof=dict(scope=scope,variant='BASELINE',observation_sha256=hashlib.sha256(json.dumps(obs,sort_keys=True).encode()).hexdigest(),receipt_sha256='receipt',packet_sha256='packet')
 request=dict(scope=scope,variant='BASELINE',fixture=True,prefix_last_seq=1,prefix_sha256=hashlib.sha256(raw).hexdigest(),admission_proof=dict(seq=2,kind='request_admitted',request_id='request'),expected_request_id='request',runtime_commit='a'*40,expected_runtime_commit='a'*40,expected_plan_sha256=hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest(),observation_provenance=proof)
 return request,plan,obs,raw,action,{'executing_pin':True,'asset_pin':True}

class Tests(unittest.TestCase):
 def test_valid_preflight_is_not_native_pass(self):
  result=validate_fixture(*fixture());self.assertEqual(result['status'],'PASS');self.assertFalse(result['native_engine_executed'])
 def test_wrong_plan(self):
  args=list(fixture());args[1]['query_id']='other';self.assertRaises(ValueError,validate_fixture,*args)
 def test_wrong_runtime(self):
  args=list(fixture());args[0]['runtime_commit']='b'*40;self.assertRaises(ValueError,validate_fixture,*args)
 def test_wrong_pin(self):
  args=list(fixture());args[5]['asset_pin']=False;self.assertRaises(ValueError,validate_fixture,*args)
 def test_missing_pin_proof(self):
  args=list(fixture());args[5]={};self.assertRaises(ValueError,validate_fixture,*args)
 def test_wrong_prefix_hash(self):
  args=list(fixture());args[0]['prefix_sha256']='bad';self.assertRaises(ValueError,validate_fixture,*args)
 def test_mixed_observation(self):
  args=list(fixture());args[2]['m6_source_need']['source_need_id']='another';self.assertRaises(ValueError,validate_fixture,*args)
 def test_variant_receipt_mix(self):
  args=list(fixture());args[0]['observation_provenance']['variant']='CONTEXT';self.assertRaises(ValueError,validate_fixture,*args)
 def test_missing_receipt_proof(self):
  args=list(fixture());del args[0]['observation_provenance']['receipt_sha256'];self.assertRaises(ValueError,validate_fixture,*args)
 def test_missing_packet_proof(self):
  args=list(fixture());del args[0]['observation_provenance']['packet_sha256'];self.assertRaises(ValueError,validate_fixture,*args)
 def test_missing_selected_need_proof(self):
  args=list(fixture());del args[4]['action']['args']['_m6_need'];self.assertRaises(ValueError,validate_fixture,*args)
 def test_wrong_selected_search(self):
  args=list(fixture());args[4]['action_id']='other-search';self.assertRaises(ValueError,validate_fixture,*args)
 def test_wrong_admission(self):
  args=list(fixture());args[0]['admission_proof']['seq']=3;self.assertRaises(ValueError,validate_fixture,*args)
 def test_mutated_observation_bytes(self):
  args=list(fixture());args[2]['hits']=[{'case_id':'candidate'}];self.assertRaises(ValueError,validate_fixture,*args)
if __name__=='__main__':unittest.main(verbosity=2)
