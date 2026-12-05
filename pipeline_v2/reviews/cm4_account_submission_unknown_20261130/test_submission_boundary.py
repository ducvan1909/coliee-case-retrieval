"""Reproduce three distinct failure boundaries with the real proxy/transport.

No tokenizer load, SDK submission or model call is performed.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main

from pipeline_v2.agent_harness.contracts import TransportError
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal,FunctionProxy


class BoundaryTests(TestCase):
    def exercise(self,boundary):
        with TemporaryDirectory()as directory:
            calls=[]
            def checkpoint(reason):
                if (boundary=='before'and reason=='provider_attempt:controller')or (
                        boundary=='after'and reason=='provider_submitted'):
                    raise RuntimeError('fixture checkpoint failure')
            def spawn(*args,**kwargs):
                calls.append(args)
                if boundary=='sdk':raise RuntimeError('fixture SDK uncertain')
                return SimpleNamespace(object_id='fc-fixture')
            proxy=FunctionProxy(SimpleNamespace(spawn=spawn),EffectJournal(directory,checkpoint),'controller')
            transport=ModalQwenTransport.__new__(ModalQwenTransport)
            transport.receipts=[];transport._remote=SimpleNamespace(generate=proxy)
            transport._request=lambda payload:('fixture prompt',1024)
            transport._count_prompt=lambda prompt:2325
            with self.assertRaises(TransportError)as caught:
                transport.send_structured(b'{}','fixture-request',{'type':'object'})
            receipt=transport.receipts[-1]
            self.assertEqual(str(caught.exception),'modal_submission_uncertain')
            self.assertTrue(caught.exception.unknown)
            self.assertEqual(receipt['status'],'unknown')
            self.assertIsNone(receipt['call_id']);self.assertTrue(receipt['submission_attempted'])
            self.assertEqual(receipt['exception_type'],'RuntimeError')
            attempts=list(Path(directory).glob('*/attempt.json'))
            self.assertEqual(len(attempts),1)
            marker=attempts[0].parent/'submission.json'
            return len(calls),json.loads(marker.read_bytes())if marker.exists()else None

    def test_failure_before_sdk_still_records_submission_uncertain(self):
        calls,marker=self.exercise('before');self.assertEqual(calls,0);self.assertIsNone(marker)

    def test_sdk_error_is_unknown_without_marker(self):
        calls,marker=self.exercise('sdk');self.assertEqual(calls,1);self.assertIsNone(marker)

    def test_failure_after_sdk_retains_journal_call_id_but_transport_null(self):
        calls,marker=self.exercise('after');self.assertEqual(calls,1)
        self.assertEqual(marker['call_id'],'fc-fixture')


if __name__=='__main__':main()
