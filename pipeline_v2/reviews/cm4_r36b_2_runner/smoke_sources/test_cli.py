"""CLI outcome tests with orchestration mocked; no native rebuild."""
import unittest
from unittest.mock import patch
from . import __main__ as cli
class CliTests(unittest.TestCase):
 def invoke(self,report,*flags):
  with patch.object(cli,'native_fixture',return_value=report),patch('sys.argv',['runner','native-fixture',*flags]):return cli.main()
 def test_unknown_nonzero(self):
  with self.assertRaises(SystemExit) as raised:self.invoke(dict(sessions=[dict(result=dict(status='UNKNOWN'))]),'--smoke-only')
  self.assertEqual(raised.exception.code,1)
 def test_partial_not_complete(self):
  with self.assertRaises(SystemExit):self.invoke(dict(sessions=[dict(result=dict(status='PASS'))]))
 def test_smoke_success_distinct(self):self.assertIsNone(self.invoke(dict(sessions=[dict(result=dict(status='PASS'))]),'--smoke-only'))
 def test_cleanup_failure_nonzero(self):
  with self.assertRaises(SystemExit):self.invoke(dict(sessions=[dict(result=dict(status='PASS'))],cleanup='FAILED_EVIDENCE_RETAINED: lock'),'--smoke-only')
if __name__=='__main__':unittest.main()
