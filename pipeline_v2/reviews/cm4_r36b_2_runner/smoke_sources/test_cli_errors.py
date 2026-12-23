"""Public CLI precondition errors must be structured and never dispatch."""
import json,subprocess,sys,unittest
from pathlib import Path
from . import test_lifecycle as lifecycle_tests
from .core import session_key,approved_sessions
class StructuredErrors(unittest.TestCase):
 def call(self,*args):
  p=subprocess.run([sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',*map(str,args)],capture_output=True,text=True,encoding='utf8');self.assertNotEqual(p.returncode,0);v=json.loads(p.stdout);self.assertEqual(v['status'],'ERROR');self.assertFalse(v['operational_ready']);self.assertTrue(v['no_automatic_retry']);self.assertNotIn('Traceback',p.stdout+p.stderr);return v
 def test_operational_root(self):self.assertEqual(self.call('verify','--root','E:/r3b/p')['error_code'],'PRECONDITION_FAILED')
 def test_invalid_command(self):self.assertEqual(self.call('invalid-fixture-command')['error_code'],'CLI_USAGE')
 def test_missing_root_argument(self):self.assertEqual(self.call('verify')['error_code'],'CLI_USAGE')
 def test_unknown_binding_and_stop(self):
  t=lifecycle_tests.LifecycleTests();t.setUp()
  try:
   t.sealed();self.assertEqual(self.call('execute','--root',t.root,'--session','wrong')['error_code'],'PRECONDITION_FAILED')
   (t.reg.root/'STOP').write_text('{}');self.assertEqual(self.call('execute','--root',t.root,'--session',session_key(approved_sessions()[0]))['error_code'],'PRECONDITION_FAILED');self.assertFalse(list(t.root.rglob('HTTP_MOCK.jsonl')))
  finally:t.tearDown()
 def test_missing_registry_not_recreated(self):
  t=lifecycle_tests.LifecycleTests();t.setUp()
  try:
   t.reg.path.unlink();self.call('verify','--root',t.root);self.assertFalse(t.reg.path.exists());self.assertFalse(list(t.root.rglob('HTTP_MOCK.jsonl')))
  finally:t.tearDown()
if __name__=='__main__':unittest.main()
