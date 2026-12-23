"""Synthetic package lifecycle negatives; native proof is separate."""
import tempfile,unittest,json,sqlite3
from pathlib import Path
from unittest.mock import patch
from . import lifecycle as l
from .core import Registry,approved_sessions,session_key
class LifecycleTests(unittest.TestCase):
 def setUp(self):
  self.root=Path(tempfile.mkdtemp(prefix='r36b1-'));self.reg=Registry.create(self.root/'registry',approved_sessions());l.write(self.root/'FIXTURE.json',dict(profile=l.PROFILE,root=str(self.root),owner=l.owner(),operational_ready=False));self.input=self.root/'immutable.json';self.input.write_text('{}',encoding='utf8');l.write(self.root/'FIXTURE_MANIFEST.json',dict(profile=l.PROFILE,root=str(self.root),owner=l.owner(),operational_ready=False,sessions=approved_sessions(),registry_identity=self.reg.identity,inputs={'immutable.json':l.sha(self.input)},code=l.code_pins()));db=sqlite3.connect(self.root/'coordinator.sqlite3');db.close()
 def tearDown(self):
  import shutil;shutil.rmtree(self.root)
 def test_package_verified(self):self.assertEqual(l.verify(self.root)['status'],'VERIFIED_FIXTURE')
 def test_wrong_owner(self):
  p=self.root/'FIXTURE.json';m=l.read(p);m['owner']='wrong';l.write(p,m)
  with self.assertRaises(ValueError):l.package(self.root)
 def test_input_tamper(self):
  self.input.write_text('changed',encoding='utf8')
  with self.assertRaises(ValueError):l.package(self.root)
 def test_code_tamper(self):
  p=self.root/'FIXTURE_MANIFEST.json';m=l.read(p);m['code']['native_worker.py']='wrong';l.write(p,m)
  with self.assertRaises(ValueError):l.package(self.root)
 def test_missing_registry(self):
  self.reg.path.unlink()
  with self.assertRaises(ValueError):l.package(self.root)
  self.assertFalse(self.reg.path.exists())
 def test_no_seal_execute(self):
  with self.assertRaises(ValueError):l.execute(self.root,session_key(approved_sessions()[0]))
 def test_cli_stop_blocks_registry_and_execute(self):
  import contextlib,io
  self.sealed()
  with contextlib.redirect_stdout(io.StringIO()):value=l.cli(['stop','--root',str(self.root)])
  self.assertEqual(value['status'],'STOP_REQUESTED');self.assertTrue(self.reg.stopped())
  with patch.object(l,'worker') as child:
   with self.assertRaisesRegex(ValueError,'STOP'):l.execute(self.root,session_key(approved_sessions()[0]))
  child.assert_not_called()
 def test_hard_exit_without_result_is_unknown_not_revision_error(self):
  import subprocess
  with patch.object(l.subprocess,'run',return_value=subprocess.CompletedProcess([],86,'','intentional fault')):
   value=l._cold_worker(self.root,approved_sessions()[0],'status')
  self.assertEqual(value['status'],'UNKNOWN');self.assertEqual(value['child_exit_code'],86);self.assertIsNone(value['executed_worker_sha256']);self.assertEqual(value['expected_worker_sha256'],l.sha(Path(l.__file__).with_name('native_worker.py')))
 def test_execute_blocked_prints_json_then_exit_two(self):
  import io,contextlib
  stream=io.StringIO()
  with patch.object(l,'execute',return_value=dict(status='BLOCKED')),contextlib.redirect_stdout(stream):
   with self.assertRaises(SystemExit) as raised:l.cli(['execute','--root',str(self.root),'--session','test'])
  self.assertEqual(raised.exception.code,2);self.assertEqual(json.loads(stream.getvalue())['status'],'BLOCKED')
 def test_status_preserves_only_bound_policy_blocker(self):
  import copy
  code={'native_worker.py':'worker','action_policy.py':'policy'};previous=dict(status='BLOCKED',final_head='head',executed_worker_sha256='worker',executed_policy_sha256='policy',policy_blocker=dict(candidate_case_id='one',reason='No offered evidence'))
  current=dict(status='PASS',final_head='head',executed_worker_sha256='worker',candidate_rows=[dict(candidate_case_id='one',status='PENDING',proof={}),dict(candidate_case_id='two',status='PENDING',proof={})])
  result=l.preserve_policy_blocker(previous,copy.deepcopy(current),code);self.assertEqual(result['status'],'BLOCKED');self.assertEqual([r['status'] for r in result['candidate_rows']],['BLOCKED','PENDING'])
  uncertain=copy.deepcopy(current);uncertain['status']='UNKNOWN';self.assertEqual(l.preserve_policy_blocker(previous,copy.deepcopy(uncertain),code),uncertain)
  for key,value in [('final_head','other'),('executed_worker_sha256','old'),('executed_policy_sha256','old'),('status','PASS')]:
   altered=dict(previous);altered[key]=value;self.assertEqual(l.preserve_policy_blocker(altered,copy.deepcopy(current),code),current)
 def test_adapter_pins_are_read_only_and_detect_changed_bytes(self):
  original=l.sha;target=l.BASE_ADAPTER_PATHS[0];before=l.code_pins()
  def altered(path):return 'modified-copy-digest' if path.as_posix().endswith(target) else original(path)
  with patch.object(l,'sha',side_effect=altered):after=l.code_pins()
  self.assertNotEqual(before['base_adapter/'+target],after['base_adapter/'+target]);self.assertEqual(before['native_worker.py'],after['native_worker.py'])
  with patch.object(l,'sha',side_effect=altered):
   with self.assertRaisesRegex(ValueError,'Runner changed'):l.package(self.root)
 def test_initial_head_no_reset(self):
  sid=session_key(approved_sessions()[0]);self.reg.bind_initial_head(sid,'head');self.reg.bind_initial_head(sid,'head')
  with self.assertRaises(ValueError):self.reg.bind_initial_head(sid,'other')
 def test_initial_head_after_attempt_rejected(self):
  d=approved_sessions()[0];sid=session_key(d);self.reg.reserve(sid,'req','payload',search_query_id=d['scope']['search_query_id'],input_tokens=1,output_tokens=1)
  with self.assertRaises(ValueError):self.reg.bind_initial_head(sid,'head')
 def test_two_connections_exclusive(self):
  with l.lease(self.root):
   with self.assertRaises(sqlite3.OperationalError):
    with l.lease(self.root):pass
 def test_operational_root_rejected(self):
  with self.assertRaises(ValueError):l.safe_root(Path('E:/r3b/p'))
 def test_preflight_seal_tamper(self):
  native_hashes={}
  for desc in approved_sessions():
   sid=session_key(desc);directory=self.root/'sessions'/sid/'native';directory.mkdir(parents=True);(directory/'events.sqlite3').write_bytes(b'synthetic');native_hashes[sid]=l.sha(directory/'events.sqlite3')
  proof=dict(native_hashes=native_hashes,status='PREFLIGHT_PASS',manifest_sha256=l.sha(self.root/'FIXTURE_MANIFEST.json'),sessions=[session_key(d) for d in approved_sessions()]);l.write(self.root/'FIXTURE_PREFLIGHT.json',proof);l.seal(self.root);self.assertEqual(l.verify(self.root)['status'],'VERIFIED_FIXTURE');proof['extra']='changed';l.write(self.root/'FIXTURE_PREFLIGHT.json',proof)
  with self.assertRaises(ValueError):l.verify(self.root)
 def test_locked_old_output_forbidden(self):
  from .core import report_path
  repo=Path(__file__).resolve().parents[3]
  with self.assertRaises(ValueError):report_path(repo/'pipeline_v2/reviews/cm4_r36b_runner/new.json')
  with self.assertRaises(ValueError):report_path(repo/'pipeline_v2/reviews/cm4_r36b_1_runner/new.json')
  self.assertTrue(report_path(repo/'pipeline_v2/reviews/cm4_r36b_2_runner/new.json').name=='new.json')
 def sealed(self):
  native_hashes={}
  for desc in approved_sessions():
   sid=session_key(desc);directory=self.root/'sessions'/sid/'native';directory.mkdir(parents=True);(directory/'events.sqlite3').write_bytes(b'synthetic');native_hashes[sid]=l.sha(directory/'events.sqlite3')
  l.write(self.root/'FIXTURE_PREFLIGHT.json',dict(native_hashes=native_hashes,status='PREFLIGHT_PASS',manifest_sha256=l.sha(self.root/'FIXTURE_MANIFEST.json'),sessions=[session_key(d) for d in approved_sessions()]));l.seal(self.root)
 def sending(self):
  desc=approved_sessions()[0];sid=session_key(desc);aid=self.reg.reserve(sid,'native','payload',search_query_id=desc['scope']['search_query_id'],input_tokens=3,output_tokens=2);self.reg.sending(aid);return sid,aid
 def test_resume_sending_missing_response_unknown_no_send(self):
  self.sealed();sid,aid=self.sending();calls=[]
  def fake(root,desc,mode,fault=None):calls.append(mode);return dict(status='UNKNOWN')
  with patch.object(l,'worker',side_effect=fake):value=l.resume(self.root)
  self.assertEqual(value['status'],'BLOCKED_UNKNOWN');self.assertEqual(value['registry']['attempts'][0]['state'],'UNKNOWN');self.assertEqual(calls,['reconcile'])
 def test_resume_sending_known_response_handoff_never_execute(self):
  self.sealed();sid,aid=self.sending();calls=[]
  def fake(root,desc,mode,fault=None):
   calls.append(mode)
   if mode=='reconcile':
    self.reg.receive(aid,dict(attempt_id=aid,session_id=sid,native_request_id='native',payload_binding='payload',input_tokens=3,output_tokens=2,status='success',received_response=True,unknown=False));self.reg.commit(aid,'known-native-head')
   return dict(status='PASS')
  with patch.object(l,'worker',side_effect=fake):value=l.resume(self.root)
  self.assertEqual(value['status'],'RECONCILED');self.assertNotIn('execute',calls);self.assertEqual(calls[0],'reconcile');self.assertTrue(all(a['state']=='COMMITTED' for a in value['registry']['attempts']))
if __name__=='__main__':unittest.main()
