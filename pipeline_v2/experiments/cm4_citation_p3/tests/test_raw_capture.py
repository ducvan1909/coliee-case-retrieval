"""Actual transport with synthetic RPC only; no model or provider execution."""
from hashlib import sha256
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import TransportError
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_citation_p3 import raw_capture

ROOT=Path(__file__).resolve().parents[4]


class RawCaptureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture=ROOT/'pipeline_v2/reviews/cm4_citation_p3_actual_20261128/failed_request.json'
        cls.failed=json.loads(fixture.read_bytes())
        old=ROOT/'cache/p3c3/jobs/39d494f4c9ec2b298667b66c05d0cd7e741df3223561440fcb8889c7c512ca88/spec.json'
        cls.tokenizer=ROOT/json.loads(old.read_bytes())['settings']['tokenizer_dir']

    def setUp(self):
        temp=TemporaryDirectory(prefix='rawt-',dir=ROOT/'cache');self.addCleanup(temp.cleanup)
        self.directory=Path(temp.name);self.calls=[];self.gets=[]
        for name in ('connect','connect_ex'):
            p=patch.object(socket.socket,name,side_effect=AssertionError('Network forbidden'))
            p.start();self.addCleanup(p.stop)

    def result(self,finish='length',text='{"action":'):
        meta=self.failed['receipt']['transport_metadata']
        return {**{k:meta[k] for k in ('model','revision','vllm_version','gpu')},
                'input_tokens':6717,'output_tokens':1024 if finish=='length' else 40,
                'latency_seconds':0.125,'finish_reason':finish,'text':text}

    def transport(self,result,*,call_id='fc-synthetic-capture',call_error=None,expected_policy=None):
        def spawn(*args):
            self.calls.append(args)
            def get(timeout):
                self.gets.append(timeout)
                folder=self.directory/'raw_requests'/self.failed['admission']['request_id']
                submission=json.loads((folder/'submission.json').read_bytes())
                self.assertEqual(submission['call_id'],call_id)
                self.assertTrue((folder/'submission.json.sha256.json').is_file())
                if call_error: raise call_error
                return result
            return SimpleNamespace(object_id=call_id,get=get)
        remote=SimpleNamespace(generate=SimpleNamespace(spawn=spawn))
        Capture=raw_capture.wrap_transport(ModalQwenTransport,self.directory,expected_policy=expected_policy)
        return Capture(self.tokenizer,remote_factory=lambda:remote,wait_seconds=None)

    def send(self,transport,request_id=None):
        a=self.failed['admission']
        return transport.send_frozen(a['payload'].encode('utf-8'),request_id or a['request_id'],
                                     self.failed['manifest']['schema'],a['cm_prompt_spec'])

    def folder(self): return self.directory/'raw_requests'/self.failed['admission']['request_id']

    def test_length_keeps_actual_text_and_hashes_before_base_rejects(self):
        result=self.result();t=self.transport(result)
        with self.assertRaises(TransportError) as exc:self.send(t)
        self.assertEqual(str(exc.exception),'modal_incomplete_generation')
        self.assertFalse(exc.exception.unknown)
        self.assertEqual((exc.exception.input_tokens,exc.exception.output_tokens),(6717,1024))
        self.assertEqual((self.folder()/'text.txt').read_text(encoding='utf-8'),result['text'])
        capture=json.loads((self.folder()/'capture.json').read_bytes())
        self.assertEqual(capture['text_sha256'],sha256(result['text'].encode()).hexdigest())
        self.assertEqual(len(self.calls),1);self.assertEqual(len(self.gets),1)
        self.assertIn('capture_sha256',t.receipts[-1]['raw_capture'])

    def test_complete_result_returns_original_text(self):
        result=self.result('stop','{"action":"return_to_candidates","args":{"reason":"Synthetic control only"}}')
        reply=self.send(self.transport(result));self.assertEqual(reply.action,result['text'])
        self.assertTrue((self.folder()/'capture.json.sha256.json').is_file())

    def test_repeated_request_across_transport_instances_never_resubmits(self):
        t=self.transport(self.result())
        with self.assertRaises(TransportError):self.send(t)
        again=self.transport(self.result())
        with self.assertRaisesRegex(TransportError,'existing_attempt'):self.send(again)
        self.assertEqual(len(self.calls),1)

    def test_capture_io_failure_preserves_usage_in_typed_exception(self):
        t=self.transport(self.result());original=raw_capture._sealed
        def broken(path,value):
            if path.name=='provider_result.json':raise OSError('Synthetic disk failure')
            return original(path,value)
        with patch.object(raw_capture,'_sealed',side_effect=broken):
            with self.assertRaisesRegex(TransportError,'result_write_failed') as exc:self.send(t)
        self.assertTrue(exc.exception.unknown)
        self.assertEqual((exc.exception.input_tokens,exc.exception.output_tokens,exc.exception.latency_ms),(6717,1024,125.0))
        with self.assertRaisesRegex(TransportError,'existing_attempt'):self.send(self.transport(self.result()))
        self.assertEqual(len(self.calls),1)

    def test_wrong_runtime_still_captured_and_rejected_by_base(self):
        result=self.result();result['gpu']='NVIDIA L4'
        with self.assertRaisesRegex(TransportError,'runtime_mismatch'):self.send(self.transport(result))
        self.assertTrue((self.folder()/'text.txt').is_file())

    def test_missing_call_id_is_durable_unknown_without_polling(self):
        t=self.transport(self.result(),call_id=None)
        with self.assertRaisesRegex(TransportError,'missing_call_id') as exc:self.send(t)
        self.assertTrue(exc.exception.unknown);self.assertEqual(len(self.calls),1);self.assertFalse(self.gets)
        self.assertTrue((self.folder()/'submission.json').is_file())

    def test_invalid_request_path_never_submits(self):
        with self.assertRaisesRegex(TransportError,'invalid_request_id'):self.send(self.transport(self.result()),'../escape')
        self.assertFalse(self.calls);self.assertFalse((self.directory/'raw_requests').exists())

    def test_fixed_wait_cannot_bypass_durable_poll_hook(self):
        Capture=raw_capture.wrap_transport(ModalQwenTransport,self.directory)
        with self.assertRaisesRegex(TransportError,'requires_same_call_polling'):
            Capture(self.tokenizer,remote_factory=lambda:None,wait_seconds=30)

    def test_expected_policy_accepts_only_matching_actual_policy(self):
        policy={'config':{'backend':'xgrammar','disable_any_whitespace':True},
                'xgrammar_version':'0.1.33','deployment_source_sha256':'f'*64}
        result=self.result('stop','{"fixture":"not dispatched"}');result['structured_outputs_policy']=policy
        transport=self.transport(result,expected_policy=policy)
        self.assertEqual(self.send(transport).action,result['text'])
        self.assertTrue(transport.receipts[-1]['compact_json_policy_verified'])

    def test_policy_mismatch_keeps_raw_and_usage_before_rejecting(self):
        policy={'config':{'backend':'xgrammar','disable_any_whitespace':True},
                'xgrammar_version':'0.1.33','deployment_source_sha256':'f'*64}
        result=self.result('stop','{"fixture":"wrong deployment"}')
        transport=self.transport(result,expected_policy=policy)
        with self.assertRaisesRegex(TransportError,'policy_mismatch') as exc:self.send(transport)
        self.assertFalse(exc.exception.unknown)
        self.assertEqual((exc.exception.input_tokens,exc.exception.output_tokens,exc.exception.latency_ms),(6717,40,125.))
        self.assertFalse(transport.receipts[-1]['compact_json_policy_verified'])
        self.assertEqual((self.folder()/'text.txt').read_text(),result['text'])

    def test_policy_match_does_not_accept_length_output(self):
        policy={'config':{'backend':'xgrammar','disable_any_whitespace':True},
                'xgrammar_version':'0.1.33','deployment_source_sha256':'f'*64}
        result=self.result();result['structured_outputs_policy']=policy
        transport=self.transport(result,expected_policy=policy)
        with self.assertRaisesRegex(TransportError,'modal_incomplete_generation'):self.send(transport)
        self.assertTrue(transport.receipts[-1]['compact_json_policy_verified'])


if __name__=='__main__':unittest.main()
