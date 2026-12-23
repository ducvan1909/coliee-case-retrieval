"""Fast registry protocol tests; no native runtime or inference."""
import json,sqlite3,tempfile,unittest
from pathlib import Path
from .core import Registry,approved_sessions,session_key,accounting

class RegistryTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='r36b-test-');self.registry=Registry.create(Path(self.temp.name)/'registry',approved_sessions());self.desc=approved_sessions()[0];self.sid=session_key(self.desc)
 def tearDown(self):self.temp.cleanup()
 def reserve(self,native='request'):
  return self.registry.reserve(self.sid,native,'payload',search_query_id=self.desc['scope']['search_query_id'],input_tokens=100,output_tokens=10)
 def receipt(self,aid,**changes):
  value=dict(attempt_id=aid,session_id=self.sid,native_request_id='request',payload_binding='payload',input_tokens=7,output_tokens=2,cost_usd=.01,status='success',received_response=True,unknown=False);value.update(changes);return value
 def test_known_receipt_recovery(self):
  aid=self.reserve();self.registry.sending(aid);self.registry.receive(aid,self.receipt(aid));self.registry.recover();self.assertEqual(self.registry.status()['attempts'][0]['state'],'RECEIVED');self.registry.commit(aid,'native-head');self.assertEqual(Registry(self.registry.root).status()['attempts'][0]['state'],'COMMITTED')
 def test_oversized_receipt_atomic_unknown(self):
  aid=self.reserve();self.registry.sending(aid)
  with self.assertRaises(ValueError):self.registry.receive(aid,self.receipt(aid,input_tokens=101))
  self.assertEqual(self.registry.status()['attempts'][0]['state'],'UNKNOWN');self.assertEqual(accounting(self.registry)['new_usage']['input_tokens']['known_subtotal'],0);self.assertEqual(accounting(self.registry)['unattributed_invalid_receipts'][0]['raw_receipt']['input_tokens'],101)
 def test_unknown_preserves_validated_usage(self):
  aid=self.reserve();self.registry.sending(aid);self.registry.receive(aid,self.receipt(aid));self.registry.unknown(aid,'commit uncertain');self.assertEqual(accounting(self.registry)['new_usage']['input_tokens']['known_subtotal'],7);self.assertEqual(accounting(self.registry)['new_usage']['cost_usd']['known_subtotal'],.01)
 def test_unknown_outcome_not_success(self):
  aid=self.reserve();self.registry.sending(aid)
  with self.assertRaises(ValueError):self.registry.receive(aid,self.receipt(aid,status='unknown',input_tokens=0,output_tokens=0))
  with self.assertRaises(ValueError):self.reserve('different')
 def test_crash_blocks_resend(self):
  self.reserve();self.registry.recover()
  with self.assertRaises(ValueError):self.reserve('different')
 def test_stop_blocks_dispatch(self):
  aid=self.reserve();(self.registry.root/'STOP').write_text('stop')
  with self.assertRaises(ValueError):self.registry.sending(aid)
 def test_scope_fence(self):
  with self.assertRaises(ValueError):self.registry.reserve(self.sid,'r','p',search_query_id='next-search',input_tokens=100,output_tokens=10)
 def test_missing_registry_never_recreated(self):
  self.registry.path.unlink()
  with self.assertRaises(ValueError):self.registry.status()
  self.assertFalse(self.registry.path.exists())
 def test_wrong_primary_key_rejected(self):
  db=sqlite3.connect(self.registry.path)
  try:db.execute('UPDATE sessions SET id=? WHERE id=?',('tampered',self.sid));db.commit()
  finally:db.close()
  with self.assertRaises(ValueError):self.registry.status()
 def test_never_run_cannot_finish(self):
  with self.assertRaises(ValueError):self.registry.finish(self.sid,self.desc['scope']['search_query_id'])
 def test_duplicate_native_id_rejected(self):
  aid=self.reserve();self.registry.sending(aid);self.registry.receive(aid,self.receipt(aid));self.registry.commit(aid,'head')
  with self.assertRaises(sqlite3.IntegrityError):self.registry.reserve(self.sid,'request','payload',search_query_id=self.desc['scope']['search_query_id'],prior_head='head',input_tokens=100,output_tokens=10)
 def check_invalid_cost(self,cost):
  aid=self.reserve();self.registry.sending(aid);self.registry.receive(aid,self.receipt(aid,cost_usd=cost));value=accounting(self.registry);self.assertEqual(value['new_usage']['cost_usd']['known_subtotal'],0);self.assertEqual(value['new_usage']['cost_usd']['unknown_receipts'],1);self.assertEqual(len(value['invalid_cost_receipts']),1)
 def test_negative_optional_cost_not_charged(self):self.check_invalid_cost(-1)
 def test_nan_optional_cost_not_charged(self):self.check_invalid_cost(float('nan'))
 def test_boolean_optional_cost_not_charged(self):self.check_invalid_cost(True)
 def test_unknown_retains_unattributed_raw_usage(self):
  aid=self.reserve();self.registry.sending(aid);self.registry.unknown(aid,'guard proof uncertain',dict(input_tokens=7,output_tokens=2))
  value=accounting(self.registry);self.assertEqual(value['new_usage']['input_tokens']['known_subtotal'],0);self.assertEqual(value['unattributed_invalid_receipts'][0]['raw_receipt']['input_tokens'],7)
 def test_marker_identity_rechecked(self):
  self.registry.marker.write_text(json.dumps(dict(identity='other')))
  with self.assertRaises(ValueError):self.registry.status()
 def test_boolean_usage_not_integer(self):
  aid=self.reserve();self.registry.sending(aid)
  with self.assertRaises(ValueError):self.registry.receive(aid,self.receipt(aid,input_tokens=True))
  self.assertEqual(self.registry.status()['attempts'][0]['state'],'UNKNOWN')
 def test_historical_nested_dedup(self):
  self.assertEqual(accounting(self.registry)['inherited_deduplicated'],dict(requests=421,retries=3,charged_input_tokens=1787459,charged_output_tokens=45129))
if __name__=='__main__':unittest.main()
