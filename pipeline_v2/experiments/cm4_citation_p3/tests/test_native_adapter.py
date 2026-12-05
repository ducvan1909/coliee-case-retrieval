"""Windows locale output must not hide the strict machine receipt or its costs."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from pipeline_v2.experiments.cm4_citation_p3 import native_adapter


class NativeAdapterEncodingTests(unittest.TestCase):
    def test_cp1252_human_trace_does_not_hide_ascii_json_receipt(self):
        value={'status':'unknown','error':'étranger','components':{'controller':{'reported_input_tokens':71825}}}
        raw='Trace: étranger à la présente loi\n'.encode('cp1252')
        raw+=b'P3_WORKER_RESULT='+json.dumps(value,ensure_ascii=True).encode('ascii')+b'\r\n'
        self.assertEqual(native_adapter.parse_worker_result(raw),value)

    def test_missing_duplicate_nonascii_and_truncated_machine_receipts_are_rejected(self):
        for raw in (b'just log\n',b'P3_WORKER_RESULT={}\nP3_WORKER_RESULT={}\n',
                    b'P3_WORKER_RESULT={"error":"\xe9"}\n',b'P3_WORKER_RESULT={"status":'):
            with self.subTest(raw=raw):
                with self.assertRaises((RuntimeError,UnicodeDecodeError,json.JSONDecodeError)):
                    native_adapter.parse_worker_result(raw)

    def test_launch_forces_utf8_and_preserves_raw_logs_before_parsing(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);spec=root/'spec.json';spec.write_text(json.dumps({'job_dir':str(root/'native')}))
            def local(command,**kwargs):
                self.assertIn('-I',command);self.assertIn('-B',command)
                self.assertEqual(command[command.index('-X')+1],'utf8')
                self.assertIn('b',kwargs['stdout'].mode)
                kwargs['stdout'].write('Trace: café\n'.encode('cp1252'))
                kwargs['stdout'].write(b'P3_WORKER_RESULT={"status":"partial","cost":{"input_tokens":71825}}\n')
                kwargs['stdout'].flush()
                return SimpleNamespace(returncode=0)
            with patch.object(native_adapter.subprocess,'run',side_effect=local):
                result=native_adapter.execute_spec(spec,'run')
            self.assertEqual(result['cost']['input_tokens'],71825)
            self.assertIn(b'caf\xe9',Path(result['worker_logs']['stdout']).read_bytes())


if __name__=='__main__':unittest.main()
