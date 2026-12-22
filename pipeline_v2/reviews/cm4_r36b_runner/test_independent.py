"""Independent R3.6b coordinator adversarial tests; no provider or source mutation."""
import copy,json,sqlite3,sys,tempfile,unittest
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner.core import Registry,approved_sessions,session_key,validate_sessions

class ScopeTests(unittest.TestCase):
 def test_exact_six_and_candidate_counts(self):
  rows=approved_sessions();self.assertEqual(len(validate_sessions(rows)),6)
  self.assertEqual({v:sum(r['candidate_visits'] for r in rows if r['variant']==v) for v in ('BASELINE','CONTEXT')},{'BASELINE':29,'CONTEXT':29})
 def test_missing_extra_duplicate_rejected(self):
  rows=approved_sessions()
  for changed in (rows[:-1],rows+[rows[0]],rows[:-1]+[rows[0]]):
   with self.assertRaises(ValueError):validate_sessions(changed)
 def test_every_scope_field_bound(self):
  for key in ('run_id','query_case_id','search_query_id','need_id'):
   rows=approved_sessions();rows[0]['scope'][key]='wrong'
   with self.assertRaises(ValueError):validate_sessions(rows)
 def test_variant_runtime_prefix_observation_bound(self):
  for key in ('variant','runtime','prefix_sha256','observation_sha256'):
   rows=approved_sessions();rows[0][key]='wrong'
   with self.assertRaises(ValueError):validate_sessions(rows)
 def test_sq3_sq8_are_separate_and_variants_share_prefix(self):
  rows=approved_sessions();self.assertEqual(len({session_key(s) for s in rows}),6)
  for i in (0,2,4):self.assertEqual(rows[i]['prefix_sha256'],rows[i+1]['prefix_sha256'])
  self.assertNotEqual(rows[2]['prefix_sha256'],rows[4]['prefix_sha256'])

class RegistryTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='r36b-t-');self.root=Path(self.temp.name)/'r';self.rows=approved_sessions();self.registry=Registry.create(self.root,self.rows);self.sid=session_key(self.rows[0]);self.sq=self.rows[0]['scope']['search_query_id']
 def tearDown(self):self.temp.cleanup()
 def reserve(self,**kw):return self.registry.reserve(self.sid,'native-request','wire-proof',search_query_id=self.sq,input_tokens=100,output_tokens=1024,**kw)
 def receipt(self,aid,**changes):
  value=dict(attempt_id=aid,session_id=self.sid,native_request_id='native-request',payload_binding='wire-proof',input_tokens=3,output_tokens=2,status='success',received_response=True,unknown=False);value.update(changes);return value
 def complete(self):
  aid=self.reserve();self.registry.sending(aid);self.registry.receive(aid,self.receipt(aid));self.registry.commit(aid,'native-head');return aid
 def test_missing_registry_never_recreated(self):
  (self.root/'registry.sqlite3').unlink()
  with self.assertRaises(ValueError):Registry(self.root)
  self.assertFalse((self.root/'registry.sqlite3').exists())
 def test_missing_registry_after_open_never_recreated(self):
  (self.root/'registry.sqlite3').unlink()
  with self.assertRaises((ValueError,sqlite3.Error)):self.registry.status()
  self.assertFalse((self.root/'registry.sqlite3').exists())
 def test_no_reset_existing_root(self):
  with self.assertRaises((ValueError,FileExistsError)):Registry.create(self.root,self.rows)
 def test_tampered_session_id_rejected(self):
  db=sqlite3.connect(self.root/'registry.sqlite3')
  try:db.execute('UPDATE sessions SET id=? WHERE id=?',('tampered',self.sid));db.commit()
  finally:db.close()
  with self.assertRaises(ValueError):Registry(self.root)
 def test_stop_before_intent(self):
  (self.root/'STOP').touch()
  with self.assertRaises(ValueError):self.reserve()
  self.assertEqual(self.registry.status()['attempts'],[])
 def test_stop_before_dispatch_retains_intent(self):
  aid=self.reserve();(self.root/'STOP').touch()
  with self.assertRaises(ValueError):self.registry.sending(aid)
  self.assertEqual(len(Registry(self.root).status()['attempts']),1)
 def test_next_search_fence(self):
  with self.assertRaises(ValueError):self.registry.reserve(self.sid,'next','wire',search_query_id='next-search')
 def test_unresolved_blocks_other_variant(self):
  self.reserve();peer=self.rows[1]
  with self.assertRaises(ValueError):self.registry.reserve(session_key(peer),'peer','wire',search_query_id=peer['scope']['search_query_id'],input_tokens=100,output_tokens=1024)
 def test_intent_and_sending_restart_do_not_resend(self):
  aid=self.reserve();self.registry.sending(aid);state=Registry(self.root).recover();self.assertEqual(state['attempts'][0]['state'],'UNKNOWN')
  with self.assertRaises(ValueError):Registry(self.root).sending(aid)
  with self.assertRaises(ValueError):self.reserve()
 def test_intent_only_restart_unknown(self):
  self.reserve();self.assertEqual(Registry(self.root).recover()['attempts'][0]['state'],'UNKNOWN')
 def test_received_restart_requires_commit_without_resend(self):
  aid=self.reserve();self.registry.sending(aid);self.registry.receive(aid,self.receipt(aid));other=Registry(self.root);self.assertEqual(other.recover()['attempts'][0]['state'],'RECEIVED')
  with self.assertRaises(ValueError):other.sending(aid)
 def test_wrong_session_receipt_unknown(self):
  aid=self.reserve();self.registry.sending(aid)
  with self.assertRaises(ValueError):self.registry.receive(aid,self.receipt(aid,session_id=session_key(self.rows[1])))
  self.assertEqual(Registry(self.root).status()['attempts'][0]['state'],'UNKNOWN')
 def test_unknown_response_cannot_commit(self):
  aid=self.reserve();self.registry.sending(aid)
  with self.assertRaises(ValueError):self.registry.receive(aid,self.receipt(aid,status='unknown',received_response=False))
  with self.assertRaises(ValueError):self.registry.commit(aid,'invented-head')
 def test_boolean_usage_rejected(self):
  aid=self.reserve();self.registry.sending(aid)
  with self.assertRaises(ValueError):self.registry.receive(aid,self.receipt(aid,input_tokens=True))
 def test_native_request_id_namespaced_by_session(self):
  self.complete();peer=self.rows[1];aid=self.registry.reserve(session_key(peer),'native-request','wire-proof',search_query_id=peer['scope']['search_query_id'],input_tokens=100,output_tokens=1024);self.assertNotEqual(aid,self.registry.status()['attempts'][0]['id'])
 def test_duplicate_commit_cannot_double_count(self):
  aid=self.complete()
  with self.assertRaises(ValueError):self.registry.commit(aid,'native-head')
  self.assertEqual(len(self.registry.status()['attempts']),1)
 def test_native_head_drift_blocks_next_attempt(self):
  self.complete()
  with self.assertRaises(ValueError):self.registry.reserve(self.sid,'next','wire',search_query_id=self.sq,prior_head='wrong-head')
 def test_concurrent_reservations_only_one_wins(self):
  def call(i):
   try:return self.registry.reserve(self.sid,'req-'+str(i),'wire',search_query_id=self.sq,input_tokens=100,output_tokens=1024)
   except (ValueError,sqlite3.Error):return None
  with ThreadPoolExecutor(max_workers=2) as pool:result=list(pool.map(call,range(2)))
  self.assertEqual(sum(v is not None for v in result),1)
 def test_reservation_and_usage_survive_restart(self):
  from pipeline_v2.experiments.cm4_r36_runner.core import accounting
  aid=self.reserve();self.registry.sending(aid);self.registry.receive(aid,self.receipt(aid,cost_usd=.01));self.registry.unknown(aid,'native commit uncertain')
  reopened=Registry(self.root);row=reopened.status()['attempts'][0]
  self.assertEqual(json.loads(row['reservation'])['input_tokens'],100)
  usage=accounting(reopened);self.assertEqual(usage['new_usage']['input_tokens']['known_subtotal'],3);self.assertEqual(usage['new_usage']['cost_usd']['known_subtotal'],.01)
  with self.assertRaises(ValueError):reopened.sending(aid)
 def test_invalid_receipt_usage_not_attributed_as_valid(self):
  from pipeline_v2.experiments.cm4_r36_runner.core import accounting
  aid=self.reserve();self.registry.sending(aid)
  with self.assertRaises(ValueError):self.registry.receive(aid,self.receipt(aid,session_id=session_key(self.rows[1]),input_tokens=99))
  usage=accounting(Registry(self.root));self.assertEqual(usage['new_usage']['input_tokens']['known_subtotal'],0);self.assertEqual(usage['unattributed_invalid_receipts'][0]['raw_receipt']['input_tokens'],99)
 def test_over_reservation_never_durable_received(self):
  aid=self.reserve();self.registry.sending(aid)
  with self.assertRaises(ValueError):self.registry.receive(aid,self.receipt(aid,input_tokens=101))
  reopened=Registry(self.root);self.assertEqual(reopened.status()['attempts'][0]['state'],'UNKNOWN')
  with self.assertRaises(ValueError):reopened.commit(aid,'invented')
 def test_native_terminal_proof_required(self):
  with self.assertRaises(ValueError):self.registry.finish(self.sid,self.sq)
 def test_negative_and_boolean_reservations_rejected(self):
  for amount in (-1,True,8501,None):
   with self.assertRaises(ValueError):self.registry.reserve(self.sid,'bad','wire',search_query_id=self.sq,input_tokens=amount,output_tokens=1024)
 def test_known_native_rejection_never_erases_committed_receipt(self):
  from pipeline_v2.experiments.cm4_r36_runner.native_worker import verify_native_action,NativeActionRejected
  from pipeline_v2.experiments.cm4_r36_runner.core import accounting
  aid=self.complete()
  with self.assertRaises(NativeActionRejected):verify_native_action(dict(kind='action_result',status='error',reason='Evidence is not ready'))
  self.assertEqual(Registry(self.root).status()['attempts'][0]['state'],'COMMITTED');self.assertEqual(accounting(self.registry)['new_usage']['input_tokens']['known_subtotal'],3)
 def test_native_action_proof_requires_result_and_success(self):
  from pipeline_v2.experiments.cm4_r36_runner.native_worker import verify_native_action
  for outcome in ({},{'kind':'request_result','status':'success'},{'kind':'action_result','status':'error'}):
   with self.assertRaises(ValueError):verify_native_action(outcome)
  verify_native_action(dict(kind='action_result',status='success'))
 def test_all_six_reordered_coordinator_projection_equal(self):
  from pipeline_v2.experiments.cm4_r36_runner.core import accounting
  projections=[]
  for order,rows in enumerate((self.rows,list(reversed(self.rows)))):
   reg=Registry.create(Path(self.temp.name)/('order-'+str(order)),rows)
   for desc in rows:
    sid=session_key(desc);aid=reg.reserve(sid,'shared-native','wire-'+sid,search_query_id=desc['scope']['search_query_id'],input_tokens=100,output_tokens=10)
    reg.sending(aid);reg.receive(aid,dict(attempt_id=aid,session_id=sid,native_request_id='shared-native',payload_binding='wire-'+sid,input_tokens=90,output_tokens=9,status='success',received_response=True,unknown=False,cost_usd=0));reg.commit(aid,'synthetic-head-'+sid)
   state=reg.status();state['attempts'].sort(key=lambda r:r['id']);projections.append((state,accounting(reg)))
  self.assertEqual(projections[0],projections[1])
 def test_cleanup_after_explicit_connection_close(self):
  self.registry.status();self.root.rename(self.root.with_name('renamed'));self.root=self.root.with_name('renamed');self.assertTrue(self.root.exists())

if __name__=='__main__':unittest.main(verbosity=2)
