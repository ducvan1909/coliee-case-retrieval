"""Focused recovery proof negatives; no Engine/model execution."""
import copy,tempfile,unittest
from pathlib import Path
from pipeline_v2.experiments.cm4_r36_replay.recover_isolation import validate_recovered_state
from pipeline_v2.experiments.cm4_r36_replay.isolation_probe import file_hashes

def fixture():
 reference=dict(scope={'query_case_id':'query','need_id':'need','search_query_id':'search','run_id':'run'},variant='BASELINE',source_prefix_sha256='prefix',initial_state_sha256='state',initial_context_sha256='context',after_context_sha256='after',candidate_ids=['candidate'],native_prepared_request_id='request')
 request=dict(scope=copy.deepcopy(reference['scope']),variant='BASELINE',prefix_sha256='prefix')
 native=copy.deepcopy(reference);native.update(db_unchanged=True,suffix_kinds=['action_started','action_result','request_admitted'])
 return request,reference,native
class Tests(unittest.TestCase):
 def test_complete_recovered_state(self):self.assertTrue(validate_recovered_state(*fixture()))
 def test_wrong_scope(self):
  a=list(fixture());a[0]['scope']['need_id']='wrong';self.assertRaises(ValueError,validate_recovered_state,*a)
 def test_wrong_variant(self):
  a=list(fixture());a[0]['variant']='CONTEXT';self.assertRaises(ValueError,validate_recovered_state,*a)
 def test_wrong_prefix(self):
  a=list(fixture());a[0]['prefix_sha256']='wrong';self.assertRaises(ValueError,validate_recovered_state,*a)
 def test_missing_suffix(self):
  a=list(fixture());a[2]['suffix_kinds'].pop();self.assertRaises(ValueError,validate_recovered_state,*a)
 def test_tampered_db(self):
  a=list(fixture());a[2]['db_unchanged']=False;self.assertRaises(ValueError,validate_recovered_state,*a)
 def test_tampered_context(self):
  a=list(fixture());a[2]['after_context_sha256']='wrong';self.assertRaises(ValueError,validate_recovered_state,*a)
 def test_missing_state_hash(self):
  a=list(fixture());del a[2]['initial_state_sha256'];self.assertRaises(ValueError,validate_recovered_state,*a)
 def test_incomplete_roots(self):
  with tempfile.TemporaryDirectory(prefix='r36negative-') as temporary:self.assertRaises(ValueError,file_hashes,[Path(temporary)])
if __name__=='__main__':unittest.main(verbosity=2)
