"""Local fake cancellation/observation; no Modal/network calls."""
import importlib.util
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout
import io

definition=importlib.util.spec_from_file_location('compact_recovery_test',Path(__file__).with_name('recover.py'))
r=importlib.util.module_from_spec(definition);definition.loader.exec_module(r)
ROOT=Path(__file__).resolve().parents[3]


class RecoveryTests(unittest.TestCase):
    def setup(self):
        temp=TemporaryDirectory(prefix='cjr-',dir=ROOT/'cache');self.addCleanup(temp.cleanup)
        parent=Path(temp.name)/'parent';shutil.copytree(ROOT/'cache/cjson1',parent)
        return parent,Path(temp.name)/'recovery'

    def test_cancel_once_exact_call_ack_not_terminal_no_parent_mutation(self):
        parent,out=self.setup();before=r.inventory(parent);calls=[]
        def factory(ident):
            self.assertEqual(ident,r.CALL_ID)
            def cancel(**kw):
                self.assertTrue((out/'cancel_requested.json.sha256.json').is_file())
                calls.append(kw)
            return SimpleNamespace(cancel=cancel)
        result=r.cancel(parent,out,call_factory=factory)
        self.assertTrue(result['cancel_api_acknowledged']);self.assertFalse(result['terminal_cancellation_confirmed'])
        self.assertEqual(result['cost'],dict.fromkeys(('input_tokens','output_tokens','latency_ms')))
        self.assertEqual(calls,[{'terminate_containers':False}]);self.assertEqual(before,r.inventory(parent))
        with self.assertRaises(FileExistsError):r.cancel(parent,out,call_factory=factory)
        self.assertEqual(len(calls),1)
        with self.assertRaises(RuntimeError):r.replacement_binding(parent,out,False)
        self.assertTrue(r.replacement_binding(parent,out,True)['ag_reported_local_client_stopped'])

    def test_bad_id_or_seal_refused_before_rpc(self):
        for wrongid in (False,True):
            parent,out=self.setup();calls=[];path=parent/'submission.json'
            if wrongid:
                value=r.read_sealed(path);value['call_id']='fc-unrelated';path.unlink();path.with_name(path.name+'.sha256.json').unlink();r.sealed(path,value)
            else:path.write_bytes(b'{}')
            with self.assertRaises(RuntimeError):r.cancel(parent,out,call_factory=lambda ident:calls.append(ident))
            self.assertFalse(calls);self.assertFalse(out.exists())

    def test_cancel_error_and_unknown_observation_keep_usage_unknown(self):
        parent,out=self.setup()
        def fail(**kw):raise RuntimeError('synthetic cancellation error')
        result=r.cancel(parent,out,call_factory=lambda ident:SimpleNamespace(cancel=fail))
        self.assertFalse(result['cancel_api_acknowledged'])
        with self.assertRaises(RuntimeError):r.replacement_binding(parent,out,True)
        for error,status in ((TimeoutError('pending'),'pending'),(RuntimeError('not necessarily cancelled'),'unknown')):
            def get(**kw):self.assertEqual(kw,{'timeout':0});raise error
            result=r.observe(parent,out,call_factory=lambda ident:SimpleNamespace(get=get))
            self.assertEqual(result['status'],status);self.assertIsNone(result['cost']['input_tokens'])
            self.assertFalse(result['terminal_cancellation_confirmed'])

    def test_observed_result_raw_and_known_cost_without_dispatch(self):
        parent,out=self.setup();r.cancel(parent,out,call_factory=lambda ident:SimpleNamespace(cancel=lambda **kw:None))
        value={'text':'{"unfinished":','input_tokens':6717,'output_tokens':1024,'latency_seconds':1.25,'finish_reason':'length'}
        result=r.observe(parent,out,call_factory=lambda ident:SimpleNamespace(get=lambda **kw:value))
        self.assertEqual(result['status'],'provider_result_received');self.assertFalse(result['action_dispatched'])
        self.assertEqual(result['cost'],{'input_tokens':6717,'output_tokens':1024,'latency_ms':1250.})
        self.assertEqual(r.read_sealed(out/'observations/0/provider_result.json'),value)

    def test_cancel_cli_failure_is_nonzero_after_durable_receipt_success_is_zero(self):
        for success in (False,True):
            parent,out=self.setup()
            def operation(**kw):
                if not success:raise RuntimeError('synthetic cancel failed')
            original=r.cancel
            def local_cancel(parent,out):return original(parent,out,call_factory=lambda ident:SimpleNamespace(cancel=operation))
            with patch.object(r,'cancel',side_effect=local_cancel),patch.object(sys,'argv',
                    ['recover.py','cancel','--run-dir',str(parent),'--out-dir',str(out)]),redirect_stdout(io.StringIO()):
                if success:r.main()
                else:
                    with self.assertRaises(SystemExit)as caught:r.main()
                    self.assertEqual(caught.exception.code,2)
            self.assertIs(r.read_sealed(out/'cancel_result.json')['cancel_api_acknowledged'],success)


if __name__=='__main__':unittest.main()
