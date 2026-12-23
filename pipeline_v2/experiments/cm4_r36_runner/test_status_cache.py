"""Synthetic ledger-snapshot proofs and stale cache rejection, without Engine."""
import hashlib,json,os,sqlite3,unittest
from unittest.mock import patch
from . import lifecycle as life,status_cache as sc,test_lifecycle as fixtures
from .core import approved_sessions,session_key
class FastSnapshotTests(unittest.TestCase):
 def setUp(self):
  self.fixture=fixtures.LifecycleTests();self.fixture.setUp();self.fixture.sealed();self.root=self.fixture.root;self.reg=self.fixture.reg;db=sqlite3.connect(self.root/'worker_operation.sqlite3');db.close();self.desc=approved_sessions()[0];self.sid=session_key(self.desc);self.reg.bind_initial_head(self.sid,'synthetic-native-head');self.database=self.root/'sessions'/self.sid/'native/events.sqlite3';self.manifest=life.read(self.root/'FIXTURE_MANIFEST.json');self.value=dict(status='PASS',session_id=self.sid,scope=self.desc['scope'],variant=self.desc['variant'],final_head='synthetic-native-head',native_db_sha256=sc.database_digest(self.database),native_event_count=2,candidate_rows=[],executed_worker_sha256=self.manifest['code']['native_worker.py'],native_pending=False)
 def tearDown(self):self.fixture.tearDown()
 def publish(self,value=None):
  with life.lease(self.root),sc.quiescent(self.root):return sc.publish(self.root,self.desc,value or self.value,self.manifest,self.reg)
 def read(self):return sc.read_status(self.root,self.sid)
 def test_verified_read_only_status_and_explicit_scope(self):
  self.assertTrue(self.publish());before={p:sc.file_sha(p) for p in (self.database,self.reg.path)}
  with patch.object(life,'worker',side_effect=AssertionError('Engine path forbidden')):v=self.read()
  self.assertEqual(v['status'],'FAST_STATUS');self.assertEqual(v['freshness_scope'],'LEDGER_SNAPSHOT');self.assertEqual(v['source_integrity_current'],'NOT_CHECKED');self.assertFalse(v['execute_allowed']);self.assertEqual(before,{p:sc.file_sha(p) for p in before})
 def test_missing_proof_stale(self):self.assertEqual(self.read()['status'],'STALE')
 def test_snapshot_body_modified_stale(self):
  self.publish();p,_=sc.paths(self.root,self.sid);v=life.read(p);v['snapshot']['candidate_rows']=[{'forged':True}];life.write(p,v);self.assertEqual(self.read()['status'],'STALE')
 def test_same_metadata_database_mutation_stale(self):
  self.publish();s=self.database.stat();raw=self.database.read_bytes();self.database.write_bytes(raw[:-1]+bytes([raw[-1]^1]));os.utime(self.database,ns=(s.st_atime_ns,s.st_mtime_ns));self.assertEqual(self.database.stat().st_mtime_ns,s.st_mtime_ns);self.assertEqual(self.read()['status'],'STALE')
 def test_new_reservation_not_hidden_by_same_head(self):
  self.publish();self.reg.reserve(self.sid,'new-synthetic-native-id','payload',search_query_id=self.desc['scope']['search_query_id'],prior_head='synthetic-native-head',input_tokens=10,output_tokens=1);v=self.read();self.assertEqual(v['status'],'STALE');self.assertEqual(v['registry']['attempts'][0]['state'],'INTENT')
 def test_torn_packet_stale(self):
  self.publish();sc.paths(self.root,self.sid)[0].write_text('{');self.assertEqual(self.read()['status'],'STALE')
 def test_wal_not_accepted(self):
  self.publish();p=self.database.with_name(self.database.name+'-wal');p.write_bytes(b'active');self.assertEqual(self.read()['status'],'STALE')
 def test_no_synthesized_database_witness(self):
  value=dict(self.value,native_db_sha256='0'*64)
  with self.assertRaises(ValueError):self.publish(value)
  self.assertIsNone(self.reg.snapshot_proof(self.sid));self.assertFalse(self.publish({k:v for k,v in self.value.items() if k!='native_db_sha256'}))
 def test_publish_crash_between_packet_and_registry_is_stale(self):
  self.publish()
  with patch.object(self.reg,'record_snapshot_proof',side_effect=RuntimeError('synthetic crash')):
   with self.assertRaises(RuntimeError):self.publish()
  self.assertEqual(self.read()['status'],'STALE')
 def test_snapshot_does_not_authorize_changed_source_inputs(self):
  self.publish();self.fixture.input.write_text('changed');v=self.read();self.assertEqual(v['status'],'FAST_STATUS');self.assertFalse(v['execute_allowed']);self.assertEqual(v['source_integrity_current'],'NOT_CHECKED')
  with self.assertRaises(ValueError):life.execute(self.root,self.sid)
 def test_busy_operation_is_not_read_as_fresh(self):
  self.publish()
  with sc.quiescent(self.root):
   with self.assertRaises(sqlite3.OperationalError):self.read()
if __name__=='__main__':unittest.main()
