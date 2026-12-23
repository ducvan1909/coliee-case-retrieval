"""Public CLI precondition errors must be structured and never dispatch."""
import contextlib,io,json,subprocess,sys,unittest
from pathlib import Path
from . import test_lifecycle as lifecycle_tests
from .core import session_key,approved_sessions
from .cli_errors import CLIUsageError,CLI_USAGE_MESSAGE,FixtureArgumentParser,failure,emit
class StructuredErrors(unittest.TestCase):
 def call(self,*args):
  p=subprocess.run([sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',*map(str,args)],capture_output=True,text=True,encoding='utf8');self.assertNotEqual(p.returncode,0);v=json.loads(p.stdout);self.assertEqual(v['status'],'ERROR');self.assertFalse(v['operational_ready']);self.assertTrue(v['no_automatic_retry']);self.assertNotIn('Traceback',p.stdout+p.stderr);self.last_cli_output=p.stdout+p.stderr;return v
 def test_operational_root(self):self.assertEqual(self.call('verify','--root','E:/r3b/p')['error_code'],'PRECONDITION_FAILED')
 def test_invalid_command(self):self.assertEqual(self.call('invalid-fixture-command')['error_code'],'CLI_USAGE')
 def test_missing_root_argument(self):self.assertEqual(self.call('verify')['error_code'],'CLI_USAGE')
 def test_argv_sentinels_never_echo(self):
  sentinel='SYNTHETIC_ARGV_PRIVATE_72190'
  probes=(('invalid-command',sentinel),('unknown-option','verify','--root','unused-fixture-root','--'+sentinel),('invalid-choice','execute','--root','unused-fixture-root','--session','unused-session','--worker',sentinel))
  for name,*arguments in probes:
   with self.subTest(probe=name):
    value=self.call(*arguments);self.assertEqual(value['error_code'],'CLI_USAGE');self.assertEqual(value['message'],CLI_USAGE_MESSAGE);self.assertNotIn(sentinel,self.last_cli_output)
 def test_missing_argument_has_fixed_message(self):
  value=self.call('execute','--root');self.assertEqual(value['error_code'],'CLI_USAGE');self.assertEqual(value['message'],CLI_USAGE_MESSAGE);self.assertNotIn('expected one argument',self.last_cli_output)
 def test_parser_drops_argparse_message(self):
  sentinel='SYNTHETIC_ARGV_PRIVATE_56481';parser=FixtureArgumentParser()
  with self.assertRaises(CLIUsageError) as raised:parser.error('unrecognized arguments: '+sentinel)
  self.assertEqual(raised.exception.args,(CLI_USAGE_MESSAGE,));self.assertNotIn(sentinel,str(raised.exception))
 def test_direct_usage_exception_is_sanitized_without_stringification(self):
  sentinel='SYNTHETIC_ARGV_PRIVATE_95317';error=CLIUsageError(sentinel)
  self.assertEqual(failure(error)['message'],CLI_USAGE_MESSAGE)
  stream=io.StringIO()
  with contextlib.redirect_stdout(stream):emit(error)
  self.assertNotIn(sentinel,stream.getvalue());self.assertEqual(json.loads(stream.getvalue())['error_code'],'CLI_USAGE')
  class UnprintableUsage(CLIUsageError):
   def __str__(self):raise AssertionError('Usage exception must not be stringified')
  self.assertEqual(failure(UnprintableUsage(sentinel))['message'],CLI_USAGE_MESSAGE)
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
