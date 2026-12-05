"""Offline fake-provider checks; never submit a model request."""
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

PATH=Path(__file__).with_name('probe.py')
module=importlib.util.spec_from_file_location('turn68_probe',PATH)
probe=importlib.util.module_from_spec(module);module.loader.exec_module(probe)


class ProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        socket.socket.connect=lambda *a,**k: (_ for _ in ()).throw(AssertionError('Network forbidden'))
        socket.create_connection=socket.socket.connect
        cls.spec,*_=probe.bootstrap()
        cls.meta=probe.read(probe.FAILED)['receipt']['transport_metadata']

    def setup(self):
        temp=TemporaryDirectory(dir=probe.ROOT/'cache',prefix='t68test-');self.addCleanup(temp.cleanup)
        directory=Path(temp.name)/'probe';probe.prepare(directory);return directory

    def remote(self,finish='stop',unknown=False):
        calls=[];meta=self.meta
        def spawn(prompt,schema,cap):
            calls.append((prompt,schema,cap))
            def get(timeout):
                if unknown: raise RuntimeError('Synthetic result uncertainty')
                return {**{k:meta[k] for k in ('model','revision','vllm_version','gpu')},
                    'input_tokens':6717,'output_tokens':1024 if finish=='length' else 40,
                    'latency_seconds':0.123,'finish_reason':finish,
                    'text':'{"action":' if finish=='length' else json.dumps({'action':'return_to_candidates','args':{'reason':'Offline synthetic control.'}})}
            return SimpleNamespace(object_id='fc-local-fixture',get=get)
        return SimpleNamespace(generate=SimpleNamespace(spawn=spawn)),calls

    def test_length_raw_capture_before_rejection_no_parse_or_resend(self):
        directory=self.setup();remote,calls=self.remote('length')
        result=probe.run(directory,remote_factory=lambda:remote)['result']
        self.assertEqual(result['status'],'length_rejected');self.assertFalse(result['schema_validation_performed'])
        self.assertEqual((directory/'raw_text.txt').read_text(),'{"action":')
        self.assertEqual(probe.read_sealed(directory/'submission.json')['call_id'],'fc-local-fixture')
        self.assertEqual(result['cost']['output_tokens'],1024)
        with self.assertRaises(RuntimeError):probe.run(directory,remote_factory=lambda:remote)
        self.assertEqual(len(calls),1)

    def test_stop_schema_control_no_dispatch(self):
        directory=self.setup();remote,calls=self.remote()
        result=probe.run(directory,remote_factory=lambda:remote)['result']
        self.assertTrue(result['schema_valid']);self.assertFalse(result['action_dispatched']);self.assertEqual(len(calls),1)

    def test_unknown_and_lookup_failure_never_resubmit(self):
        directory=self.setup();remote,calls=self.remote(unknown=True)
        result=probe.run(directory,remote_factory=lambda:remote)['result'];self.assertEqual(result['status'],'unknown')
        with self.assertRaises(RuntimeError):probe.run(directory,remote_factory=lambda:remote)
        self.assertEqual(len(calls),1)
        other=self.setup()
        with self.assertRaises(RuntimeError):probe.run(other,remote_factory=lambda: (_ for _ in ()).throw(RuntimeError('Local lookup fail')))
        self.assertFalse((other/'admission.json').exists());self.assertTrue(probe.inspect(other)['ready_for_first_submission'])

    def test_fresh_namespace_and_tamper_guards(self):
        directory=self.setup()
        with self.assertRaises(RuntimeError):probe.prepare(directory)
        (directory/'payload.json').write_bytes(b'changed')
        with self.assertRaises(RuntimeError):probe.inspect(directory)

    def test_call_id_durable_before_poll_and_same_call_pending(self):
        directory=self.setup();remote,calls=self.remote();spawn=remote.generate.spawn;gets=[]
        def checked_spawn(*args):
            call=spawn(*args);original=call.get
            def get(timeout):
                self.assertEqual(probe.read_sealed(directory/'submission.json')['call_id'],'fc-local-fixture')
                gets.append(timeout)
                if len(gets)==1:raise TimeoutError('Synthetic pending interval')
                return original(timeout)
            call.get=get;return call
        remote.generate.spawn=checked_spawn
        result=probe.run(directory,remote_factory=lambda:remote)['result']
        self.assertEqual(len(calls),1);self.assertEqual(len(gets),2)
        self.assertEqual(result['receipt']['pending_polls'],1)
        self.assertGreaterEqual(result['observed_transport_elapsed_ms'],0)

    def test_partial_raw_capture_rejected_but_known_usage_preserved(self):
        directory=self.setup();remote,calls=self.remote('length');original=probe.sealed
        def fail_seal(path,value):
            if path.name=='raw_provider_result.json':
                probe.write_once(path,value);raise OSError('Synthetic raw-seal IO error')
            return original(path,value)
        with patch.object(probe,'sealed',side_effect=fail_seal):
            with self.assertRaises(RuntimeError):probe.run(directory,remote_factory=lambda:remote)
        result=probe.read_sealed(directory/'result.json')
        self.assertEqual(result['status'],'unknown');self.assertEqual(result['cost']['input_tokens'],6717)
        self.assertEqual(result['cost']['output_tokens'],1024);self.assertEqual(len(calls),1)
        self.assertFalse(result['action_dispatched'])
        with self.assertRaises(RuntimeError):probe.run(directory,remote_factory=lambda:remote)

    def test_corrupt_admission_refuses_inspection_and_resend(self):
        directory=self.setup();remote,calls=self.remote()
        probe.run(directory,remote_factory=lambda:remote)
        (directory/'admission.json').write_bytes(b'changed')
        with self.assertRaises(RuntimeError):probe.inspect(directory)
        with self.assertRaises(RuntimeError):probe.run(directory,remote_factory=lambda:remote)
        self.assertEqual(len(calls),1)

    def test_missing_call_id_never_polls_or_resends(self):
        directory=self.setup();gets=[];spawns=[]
        def spawn(*args):
            spawns.append(1)
            return SimpleNamespace(object_id=None,get=lambda **kw:gets.append(1))
        remote=SimpleNamespace(generate=SimpleNamespace(spawn=spawn))
        result=probe.run(directory,remote_factory=lambda:remote)['result']
        self.assertEqual(result['status'],'unknown');self.assertIsNone(result['actual_provider_requests'])
        self.assertEqual(probe.read_sealed(directory/'submission.json')['call_id'],None)
        self.assertFalse(gets)
        with self.assertRaises(RuntimeError):probe.run(directory,remote_factory=lambda:remote)
        self.assertEqual(spawns,[1])

    def test_exclusive_lock_refuses_nested_and_second_process(self):
        directory=self.setup()
        with probe.exclusive(directory):
            with self.assertRaises(FileExistsError):
                with probe.exclusive(directory):pass
            code='import os,sys; os.open(sys.argv[1],os.O_CREAT|os.O_EXCL|os.O_WRONLY)'
            completed=subprocess.run([sys.executable,'-I','-B','-c',code,str(directory/'exclusive.lock')],capture_output=True)
            self.assertNotEqual(completed.returncode,0)
        self.assertFalse((directory/'exclusive.lock').exists())


if __name__=='__main__':unittest.main()
