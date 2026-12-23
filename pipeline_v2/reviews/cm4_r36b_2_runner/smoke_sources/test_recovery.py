import copy,unittest
from pipeline_v2.agent_harness.contracts import fingerprint
from .recovery import verify_recovered_receipt
class RecoveryTests(unittest.TestCase):
 def fixture(self):
  api={'model':'fixture'};original=dict(status='received',error_code=None,retry_index=0,transport_fingerprint=fingerprint(api),output_token_cap=1024,request_id='native',input_tokens=3,output_tokens=2)
  recovered={k:v for k,v in original.items() if k not in ('status','error_code','retry_index','transport_fingerprint','output_token_cap')};recovered['recovered_without_post']=True
  return [dict(native_receipt=recovered,raw_model_reply='action',input_tokens=3,output_tokens=2),dict(metadata=original,action='action',input_tokens=3,output_tokens=2),dict(output_token_cap=1024),dict(body=dict(max_tokens=1024),transport_fingerprint=fingerprint(api)),api,1024]
 def reject(self,change):
  values=self.fixture();change(values)
  with self.assertRaises(ValueError):verify_recovered_receipt(*values)
 def test_valid_immutable(self):
  values=self.fixture();before=copy.deepcopy(values);self.assertTrue(verify_recovered_receipt(*values));self.assertEqual(values,before)
 def test_unrecognized_missing_key(self):self.reject(lambda v:v[0]['native_receipt'].pop('request_id'))
 def test_unrecognized_extra_key(self):self.reject(lambda v:v[0]['native_receipt'].update(extra='forged'))
 def test_wrong_cap(self):self.reject(lambda v:v[2].update(output_token_cap=512))
 def test_wrong_attempt_cap(self):self.reject(lambda v:v[3]['body'].update(max_tokens=512))
 def test_wrong_fingerprint(self):self.reject(lambda v:v[3].update(transport_fingerprint='wrong'))
 def test_retry(self):self.reject(lambda v:v[1]['metadata'].update(retry_index=1))
 def test_status(self):self.reject(lambda v:v[1]['metadata'].update(status='unknown'))
 def test_error(self):self.reject(lambda v:v[1]['metadata'].update(error_code='error'))
 def test_common_telemetry(self):self.reject(lambda v:v[0]['native_receipt'].update(input_tokens=4))
 def test_raw_reply(self):self.reject(lambda v:v[0].update(raw_model_reply='forged'))
 def test_marker(self):self.reject(lambda v:v[0]['native_receipt'].update(recovered_without_post=False))
if __name__=='__main__':unittest.main()
