"""Request identity must survive the capture-to-provider crash boundary."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.raw_capture import _sealed,wrap_transport
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_modal_runtime.effects import (
    EffectJournal,FunctionProxy,UnknownEffectError,bind_controller_transport)
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
from . import test_worker_restart as fixtures


class ControllerEffectBindingTests(TestCase):
    def test_actual_capture_wrapper_binds_request_before_provider_dispatch(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as directory:
            root=Path(directory);job=root/'native';calls=[];request='b'*64
            journal=EffectJournal(root/'effects',lambda why:calls.append(why),controller_capture_root=job/'raw_requests')
            class Remote:
                def spawn(self,*args):
                    row=read_json(next((root/'effects').glob('*/attempt.json')))
                    self_test.assertEqual(row['controller_request_binding']['request_id'],request)
                    self_test.assertEqual(calls,['provider_attempt:controller'])
                    calls.append('fixture_provider_dispatch')
                    return SimpleNamespace(object_id='fc-local-fixture')
            proxy=FunctionProxy(Remote(),journal,'controller');self_test=self
            class Base:
                def __init__(self,**kwargs):pass
                def _send(self,payload,request_id,schema,receipt,*,frozen_spec=None):
                    return proxy.spawn('PROMPT',schema,20).object_id
            transport=bind_controller_transport(wrap_transport(Base,job),journal)()
            self.assertEqual(transport._send(b'{}',request,{'type':'object'},{},
                frozen_spec={'output_token_cap':20}),'fc-local-fixture')
            attempt=read_json(next((root/'effects').glob('*/attempt.json')))
            capture=job/'raw_requests'/request/'attempt.json'
            self.assertEqual(attempt['controller_request_binding']['raw_capture_attempt_sha256'],
                sha256(capture.read_bytes()).hexdigest())
            self.assertIsNone(journal._controller_request)

    def test_strict_journal_without_current_request_cannot_dispatch(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as directory:
            root=Path(directory);journal=EffectJournal(root/'effects',lambda why:None,
                controller_capture_root=root/'native/raw_requests')
            with self.assertRaisesRegex(UnknownEffectError,'admitted request ID'):
                journal.begin('controller','spawn',['PROMPT',{},20],{})
            self.assertFalse(list((root/'effects').glob('*/attempt.json')))

    def test_identical_old_payload_never_supplies_new_request_receipt(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as directory:
            root=Path(directory);e,t,j,s,events,raw=fixtures.ControllerRecoveryTests().fixture(root)
            old=root/'native/raw_requests'/('a'*64)/'attempt.json';new_id='b'*64
            capture=read_json(old);capture['request_id']=new_id
            path=root/'native/raw_requests'/new_id/'attempt.json';path.parent.mkdir()
            _sealed(path,capture);e.state().in_flight['request_id']=new_id
            with self.assertRaisesRegex(UnknownEffectError,'No unique durable provider attempt'):
                worker_restart.recover_controller(e,t,j,s,lambda why:None,
                    resolve_call=lambda _:self.fail('No RPC allowed'))
            self.assertFalse(events)

    def test_equal_payloads_with_distinct_request_bindings_recover_only_current(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as directory:
            root=Path(directory);e,t,j,s,events,raw=fixtures.ControllerRecoveryTests().fixture(root)
            new_id='b'*64;capture=read_json(root/'native/raw_requests'/('a'*64)/'attempt.json')
            capture['request_id']=new_id;path=root/'native/raw_requests'/new_id/'attempt.json';path.parent.mkdir()
            _sealed(path,capture);e.state().in_flight['request_id']=new_id
            with j.controller_request(new_id):folder=j.begin('controller','spawn',['PROMPT',{'type':'object'},20],{})
            j.submitted(folder,'fc-current-request');j.returned(folder,raw)
            worker_restart.recover_controller(e,t,j,s,lambda why:None,
                resolve_call=lambda _:self.fail('Already returned raw needs no RPC'))
            self.assertEqual(events[0][0][0],new_id)
            self.assertEqual(events[0][1]['transport_metadata']['call_id'],'fc-current-request')

    def test_unbound_legacy_effect_is_not_recovered_even_for_equal_payload(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache')as directory:
            root=Path(directory);e,t,j,s,events,_=fixtures.ControllerRecoveryTests().fixture(root)
            path=next((root/'effects').glob('*/attempt.json'));value=read_json(path)
            del value['controller_request_binding']
            from pipeline_v2.experiments.cm4_modal_runtime.effects import encoded
            path.write_bytes(encoded(value))
            with self.assertRaisesRegex(UnknownEffectError,'No unique durable provider attempt'):
                worker_restart.recover_controller(e,t,j,s,lambda why:None)
            self.assertFalse(events)
