"""Negative checks for clean retained fixture continuation gates."""
import copy,json,tempfile,unittest
from pathlib import Path
from .continue_fixture import validate_attempt_mapping,verify_worker,validate_unrecorded,require
class ContinuationTests(unittest.TestCase):
 def proof(self):
  step=dict(attempt_id='attempt',native_request_id='native',input_tokens=3,output_tokens=2,native_head='head');rows=[dict(session_id='session',result=dict(rows=[step]))];receipt=dict(_registry_validated=True,attempt_id='attempt',session_id='session',native_request_id='native',payload_binding='wire',input_tokens=3,output_tokens=2);state=dict(attempts=[dict(id='attempt',session_id='session',native_id='native',payload_binding='wire',state='COMMITTED',receipt=json.dumps(receipt),reservation=json.dumps(dict(input_tokens=4,output_tokens=4)),native_head='head')]);return rows,state
 def test_valid_completed_mapping(self):self.assertTrue(validate_attempt_mapping(*self.proof()))
 def test_missing_and_extra_attempt(self):
  rows,state=self.proof();state['attempts']=[]
  with self.assertRaises(ValueError):validate_attempt_mapping(rows,state)
  rows,state=self.proof();extra=copy.deepcopy(state['attempts'][0]);extra['id']='foreign';state['attempts'].append(extra)
  with self.assertRaises(ValueError):validate_attempt_mapping(rows,state)
 def test_wrong_native_head(self):
  rows,state=self.proof();state['attempts'][0]['native_head']='wrong'
  with self.assertRaises(ValueError):validate_attempt_mapping(rows,state)
 def test_unknown_attempt(self):
  rows,state=self.proof();state['attempts'][0]['state']='UNKNOWN'
  with self.assertRaises(ValueError):validate_attempt_mapping(rows,state)
 def test_missing_receipt_proof(self):
  rows,state=self.proof();receipt=json.loads(state['attempts'][0]['receipt']);receipt['_registry_validated']=False;state['attempts'][0]['receipt']=json.dumps(receipt)
  with self.assertRaises(ValueError):validate_attempt_mapping(rows,state)
 def test_wrong_worker_sha(self):
  with tempfile.TemporaryDirectory(prefix='r36b-negative-') as temp:
   path=Path(temp)/'worker.py';path.write_text('fixture')
   with self.assertRaises(ValueError):verify_worker(path,'wrong')
 def test_unrecorded_native_state_not_replayed(self):
  with tempfile.TemporaryDirectory(prefix='r36b-negative-') as temp:
   path=Path(temp);validate_unrecorded(path);(path/'native').mkdir()
   with self.assertRaises(ValueError):validate_unrecorded(path)
 def test_require_not_optimization_dependent(self):
  with self.assertRaises(ValueError):require(False,'blocked')
if __name__=='__main__':unittest.main()
