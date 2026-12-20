"""Local fences independent of provider and campaign data."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from pipeline_v2.experiments.cm4_r32_multiworker.controller import verify

class Fences(unittest.TestCase):
    def test_controller_does_not_import_native(self):
        result=subprocess.run([sys.executable,'-B','-c',"import sys; import pipeline_v2.experiments.cm4_r32_multiworker.controller; assert 'pipeline_v2.experiments.context_manager_v2.engine' not in sys.modules; assert 'pipeline_v2.agent_harness.ledger' not in sys.modules"],check=False,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_pin_drift_and_escape(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);path=root/'runtime.py';path.write_bytes(b'original')
            pins={'runtime.py':hashlib.sha256(b'original').hexdigest()}
            verify(root,pins)
            path.write_bytes(b'drift')
            with self.assertRaises(ValueError):verify(root,pins)
            with self.assertRaises(ValueError):verify(root,{})

    def test_missing_registry_is_not_recreated(self):
        from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot.core import registry
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            with self.assertRaisesRegex(ValueError,'Missing durable'):
                with registry(root):pass
            self.assertFalse((root/'registry.sqlite3').exists())

if __name__=='__main__':unittest.main()
