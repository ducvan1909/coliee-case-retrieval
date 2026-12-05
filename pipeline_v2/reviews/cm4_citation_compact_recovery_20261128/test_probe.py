"""Offline fake-provider checks; never submit a model request."""
import importlib.util
import ast
from hashlib import sha256
import json
from pathlib import Path
import socket
import shutil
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
        cls.authorization_temp=TemporaryDirectory(dir=probe.ROOT/'cache',prefix='cjr-test-')
        cls.addClassCleanup(cls.authorization_temp.cleanup)
        cls.parent=Path(cls.authorization_temp.name)/'parent';shutil.copytree(probe.ROOT/'cache/cjson1',cls.parent)
        cls.recovery=Path(cls.authorization_temp.name)/'recovery'
        probe.recovery_module().cancel(cls.parent,cls.recovery,
            call_factory=lambda ident:SimpleNamespace(cancel=lambda **kw:None))

    def prepare(self,directory,function_id='fu-local-fixture'):
        return probe.prepare(directory,function_id,parent_run_dir=self.parent,recovery_dir=self.recovery,client_stopped=True)

    def setup(self):
        temp=TemporaryDirectory(dir=probe.ROOT/'cache',prefix='t68test-');self.addCleanup(temp.cleanup)
        directory=Path(temp.name)/'probe';self.prepare(directory);return directory

    def remote(self,finish='stop',unknown=False):
        calls=[];meta=self.meta
        def spawn(prompt,schema,cap):
            calls.append((prompt,schema,cap))
            def get(timeout):
                if unknown: raise RuntimeError('Synthetic result uncertainty')
                return {**{k:meta[k] for k in ('model','revision','vllm_version','gpu')},
                    'structured_outputs_policy':{'config':dict(probe.EXPECTED_CONFIG),'xgrammar_version':'local-fixture-version',
                        'deployment_source_sha256':probe.digest(probe.DEPLOYMENT.read_bytes())},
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
        with self.assertRaises(RuntimeError):self.prepare(directory)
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

    def test_policy_missing_false_and_wrong_source_rejected_after_capture_with_known_cost(self):
        for mutation in ('missing','false','source','version_missing','version_empty'):
            with self.subTest(mutation=mutation):
                directory=self.setup();remote,calls=self.remote();spawn=remote.generate.spawn
                def changed_spawn(*args):
                    call=spawn(*args);get=call.get
                    def changed_get(timeout):
                        value=get(timeout)
                        if mutation=='missing':value.pop('structured_outputs_policy')
                        elif mutation=='false':value['structured_outputs_policy']['config']['disable_any_whitespace']=False
                        elif mutation=='source':value['structured_outputs_policy']['deployment_source_sha256']='0'*64
                        elif mutation=='version_missing':value['structured_outputs_policy'].pop('xgrammar_version')
                        else:value['structured_outputs_policy']['xgrammar_version']=''
                        return value
                    call.get=changed_get;return call
                remote.generate.spawn=changed_spawn
                value=probe.run(directory,remote_factory=lambda:remote)['result']
                self.assertEqual(value['status'],'failure');self.assertEqual(value['error'],'compact_json_policy_mismatch')
                self.assertFalse(value['schema_validation_performed']);self.assertFalse(value['action_dispatched'])
                self.assertEqual(value['cost'],{'input_tokens':6717,'output_tokens':40,'latency_ms':123.})
                self.assertTrue((directory/'raw_text.txt').is_file());self.assertEqual(len(calls),1)
                with self.assertRaises(RuntimeError):probe.run(directory,remote_factory=lambda:remote)

    def test_whitespace_length_rejected_even_when_policy_verified(self):
        directory=self.setup();remote,calls=self.remote('length');spawn=remote.generate.spawn
        def changed_spawn(*args):
            call=spawn(*args);get=call.get
            def changed_get(timeout):
                result=get(timeout);result['text']='{"action":'+(' \n'*1280);return result
            call.get=changed_get;return call
        remote.generate.spawn=changed_spawn
        value=probe.run(directory,remote_factory=lambda:remote)['result']
        self.assertEqual(value['status'],'length_rejected');self.assertTrue(value['receipt']['compact_json_policy_verified'])
        self.assertFalse(value['schema_validation_performed']);self.assertFalse(value['action_dispatched'])
        self.assertEqual(value['cost']['output_tokens'],1024);self.assertEqual(len(calls),1)

    def test_real_loader_pin_mismatch_refuses_before_admission_or_generate(self):
        import modal
        directory=self.setup();calls=[];hydrated=[]
        method=SimpleNamespace(object_id='fu-wrong-pin',spawn=lambda *args:calls.append(args))
        method.hydrate=lambda:(hydrated.append(1)or method)
        instance=SimpleNamespace(generate=method)
        with patch.object(modal.Cls,'from_name',return_value=lambda:instance):
            with self.assertRaisesRegex(RuntimeError,'function pin differs'):probe.run(directory)
        self.assertEqual(hydrated,[1]);self.assertFalse(calls);self.assertFalse((directory/'admission.json').exists())
        self.assertTrue(probe.inspect(directory)['ready_for_first_submission'])

    def test_explicit_prepare_pin_required_before_namespace_creation(self):
        with TemporaryDirectory(dir=probe.ROOT/'cache')as temp:
            directory=Path(temp)/'probe'
            with self.assertRaises(RuntimeError):self.prepare(directory,'')
            self.assertFalse(directory.exists())

    def test_deployment_load_passes_policy_and_verifies_effective_engine_configuration(self):
        # Execute only the actual load method AST with fake local libraries; no Modal/GPU/model.
        source=ast.parse(probe.DEPLOYMENT.read_text(encoding='utf-8'))
        cls=next(n for n in source.body if isinstance(n,ast.ClassDef)and n.name=='Qwen')
        load=next(n for n in cls.body if isinstance(n,ast.FunctionDef)and n.name=='load');load.decorator_list=[]
        code=compile(ast.Module(body=[load],type_ignores=[]),str(probe.DEPLOYMENT),'exec')
        for enabled in (True,False):
            calls=[]
            def fake_llm(**kw):
                calls.append(kw)
                effective=SimpleNamespace(backend='xgrammar',disable_any_whitespace=enabled)
                return SimpleNamespace(llm_engine=SimpleNamespace(vllm_config=SimpleNamespace(structured_outputs_config=effective)))
            values={'__file__':str(probe.DEPLOYMENT),'perf_counter':lambda:1.,'print':lambda *a,**kw:None,
                'MODEL':self.meta['model'],'MODEL_REVISION':self.meta['revision'],'VLLM_VERSION':self.meta['vllm_version'],
                'MAX_CONTEXT_TOKENS':12288,'STRUCTURED_OUTPUTS_CONFIG':dict(probe.EXPECTED_CONFIG),
                'cache':SimpleNamespace(commit=lambda:None),'Path':Path,'sha256':sha256,'version':lambda package:'fixture-xgrammar'}
            hf=SimpleNamespace(snapshot_download=lambda *a,**kw:'/local/'+self.meta['revision'])
            torch=SimpleNamespace(cuda=SimpleNamespace(get_device_name=lambda index:'NVIDIA L40S',device_count=lambda:1))
            vllm=SimpleNamespace(LLM=fake_llm,__version__=self.meta['vllm_version'])
            exec(code,values);instance=SimpleNamespace()
            with patch.dict(sys.modules,{'huggingface_hub':hf,'torch':torch,'vllm':vllm}):
                if enabled:values['load'](instance)
                else:
                    with self.assertRaisesRegex(RuntimeError,'Effective structured-output'):values['load'](instance)
            self.assertEqual(calls[0]['structured_outputs_config'],probe.EXPECTED_CONFIG)
            if enabled:
                self.assertEqual(instance.structured_outputs_config,probe.EXPECTED_CONFIG)
                self.assertEqual(instance.xgrammar_version,'fixture-xgrammar')
                self.assertEqual(instance.deployment_source_sha256,probe.digest(probe.DEPLOYMENT.read_bytes()))


if __name__=='__main__':unittest.main()
