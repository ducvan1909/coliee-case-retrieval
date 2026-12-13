"""Independent regression coverage for the append-only timeout continuation."""
import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from pipeline_v2.experiments.cm4_reranker_targeted import continuation, core, replay

ROOT = Path(__file__).resolve().parents[3]


class ContinuationRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = core.build(ROOT)
        cls._class_tmp = tempfile.TemporaryDirectory()
        sandbox = Path(cls._class_tmp.name)
        source_base, source_execution, _ = continuation.paths(ROOT)
        cls._class_base = sandbox/core.CACHE
        cls._class_base.mkdir(parents=True)
        for name in ('input.json','owner.json'): shutil.copy2(source_base/name,cls._class_base/name)
        cls._class_execution = cls._class_base/'execution'
        shutil.copytree(source_execution,cls._class_execution)
        cls._class_new = cls._class_base/'timeoutfix-v1'
        cls._class_paths = mock.patch.object(continuation,'paths',lambda _root:(cls._class_base,cls._class_execution,cls._class_new))
        cls._class_owner = mock.patch.object(replay,'check_owner',lambda _payload,_root:cls._class_execution)
        cls._class_paths.start();cls._class_owner.start()
        continuation.prepare(ROOT)
        cls.payload, cls.manifest = continuation.validate(ROOT)

    def test_prepared_manifest_pins_real_three_call_history_and_only_five_remaining_cells(self):
        m = self.manifest
        self.assertEqual(m['inherited_calls'], continuation.INHERITED_CALLS)
        self.assertEqual(len(m['inherited_calls']), 3)
        self.assertEqual(m['max_new_calls'], 5)
        self.assertEqual(m['new_cells'], replay.cells(self.payload)[3:])
        self.assertEqual(len(m['new_cells']), 5)
        self.assertEqual(m['automatic_retries'], 0)
        self.assertEqual(m['max_wait_seconds'], 1200)
        _, execution, _ = continuation.paths(ROOT)
        self.assertEqual(core.read(execution/'4b-9dc081ddd437c8a8-submission.json')['call_id'],
                         'fc-01M9PWZ5XAGJS6XVJQ3Z1618FE')
        self.assertTrue((execution/'4b-9dc081ddd437c8a8-error.json').exists())
        self.assertFalse((execution/'4b-9dc081ddd437c8a8-receipt.json').exists())

    def test_wait_call_catches_builtin_timeout_then_returns_same_call_result(self):
        class ModalTimeout(Exception): pass
        modal_stub = SimpleNamespace(exception=SimpleNamespace(TimeoutError=ModalTimeout))
        call = SimpleNamespace(object_id='fc-same', get=mock.Mock(side_effect=[TimeoutError('still running'), '{"status":"success"}']))
        with mock.patch.dict('sys.modules', {'modal':modal_stub}):
            result = continuation.wait_call(call, ROOT)
        self.assertEqual(result, {'status':'success'})
        self.assertEqual(call.get.call_count, 2)
        self.assertEqual([c.kwargs['timeout'] for c in call.get.call_args_list], [10, 10])

    def test_wait_call_catches_modal_timeout_but_does_not_swallow_transport_failure(self):
        class ModalTimeout(Exception): pass
        modal_stub = SimpleNamespace(exception=SimpleNamespace(TimeoutError=ModalTimeout))
        call = SimpleNamespace(object_id='fc-modal-timeout', get=mock.Mock(side_effect=[ModalTimeout(), '{"ok":true}']))
        with mock.patch.dict('sys.modules', {'modal':modal_stub}):
            self.assertEqual(continuation.wait_call(call, ROOT), {'ok':True})
        failing = SimpleNamespace(object_id='fc-network', get=mock.Mock(side_effect=ConnectionError('transport lost')))
        with mock.patch.dict('sys.modules', {'modal':modal_stub}):
            with self.assertRaisesRegex(ConnectionError, 'transport lost'):
                continuation.wait_call(failing, ROOT)
        failing.get.assert_called_once_with(timeout=10)

    def test_wait_call_obeys_total_1200_second_deadline_and_pause(self):
        class ModalTimeout(Exception): pass
        modal_stub = SimpleNamespace(exception=SimpleNamespace(TimeoutError=ModalTimeout))
        call = SimpleNamespace(object_id='fc-deadline', get=mock.Mock(side_effect=TimeoutError('pending')))
        with mock.patch.dict('sys.modules', {'modal':modal_stub}), \
             mock.patch.object(continuation.time, 'monotonic', side_effect=[0, 0, 1200, 1201]):
            with self.assertRaisesRegex(TimeoutError, '1200 second'):
                continuation.wait_call(call, ROOT)
        call.get.assert_called_once_with(timeout=10)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)/core.CACHE
            base.mkdir(parents=True); (base/'PAUSE').write_text('stop', encoding='utf-8')
            with mock.patch.object(continuation, 'paths', lambda _root:(base,base/'execution',base/'timeoutfix-v1')):
                with mock.patch.dict('sys.modules', {'modal':modal_stub}):
                    with self.assertRaisesRegex(ValueError, 'PAUSE'):
                        continuation.wait_call(call, tmp)
        self.assertEqual(call.get.call_count, 1)

    @classmethod
    def tearDownClass(cls):
        cls._class_paths.stop();cls._class_owner.stop();cls._class_tmp.cleanup()

    def _sandbox_campaign(self):
        tmp = tempfile.TemporaryDirectory()
        sandbox = Path(tmp.name)
        source_base, source_execution, _ = continuation.paths(ROOT)
        base = sandbox/core.CACHE
        base.mkdir(parents=True)
        for name in ('input.json','owner.json'):
            shutil.copy2(source_base/name, base/name)
        execution = base/'execution'
        shutil.copytree(source_execution, execution)
        new = base/'timeoutfix-v1'
        patch_paths = mock.patch.object(continuation, 'paths', lambda _root:(base,execution,new))
        patch_owner = mock.patch.object(replay, 'check_owner', lambda _payload,_root:execution)
        patch_paths.start(); patch_owner.start()
        continuation.prepare(ROOT)
        return tmp,base,execution,new,patch_paths,patch_owner

    @staticmethod
    def _score_receipt(payload, cell, inspector):
        arm=cell['arm'];mod=core.ARMS[arm]
        request=next(r for r in payload['requests'] if r['id']==cell['request_id'])
        pair_tokens=inspector['pair_tokens'][request['id']]
        return {'model':mod.MODEL,'revision':mod.REVISION,'batch_size':1,'max_tokens':8192,
            'dtype':'bfloat16','request_sha256':request['request_sha256'],'input_binding':payload['binding'],
            'operation':'score','status':'success','gpu':'NVIDIA L4','worker_pins':mod.worker_pins(),
            'pair_tokens':pair_tokens,'scores':[0.5]*len(pair_tokens),'input_tokens':sum(pair_tokens),
            'output_tokens':0,'score_seconds':1.2,'load_seconds':0.8,'cost_usd':None}

    def test_collect_resumes_the_saved_inflight_call_id_and_keeps_old_artifacts(self):
        tmp,base,execution,new,patch_paths,patch_owner=self._sandbox_campaign()
        self.addCleanup(tmp.cleanup); self.addCleanup(patch_paths.stop); self.addCleanup(patch_owner.stop)
        cell=replay.cells(self.payload)[2]
        before={p.name:p.read_bytes() for p in execution.iterdir()}
        inspector=core.read(execution/'4b-inspect-receipt.json')
        returned=self._score_receipt(self.payload,cell,inspector)
        call=SimpleNamespace(object_id=continuation.INHERITED_CALLS[cell['label']],
                             get=mock.Mock(return_value=json.dumps(returned)))
        modal_stub=SimpleNamespace(FunctionCall=SimpleNamespace(from_id=mock.Mock(return_value=call)))
        with mock.patch.dict('os.environ', {'MODAL_PROFILE':'ducvan122006','MODAL_ENVIRONMENT':'main'}, clear=False), \
             mock.patch.dict('sys.modules', {'modal':modal_stub}):
            status=continuation.collect(ROOT)
        modal_stub.FunctionCall.from_id.assert_called_once_with(continuation.INHERITED_CALLS[cell['label']])
        call.get.assert_called_once_with(timeout=10)
        self.assertEqual(core.read(execution/f"{cell['label']}-receipt.json"), returned)
        self.assertTrue((new/f"{cell['label']}-collection-0000.json").exists())
        for name,raw in before.items(): self.assertEqual((execution/name).read_bytes(),raw)
        _,manifest=continuation.validate(ROOT)
        self.assertEqual(manifest['max_new_calls'],5)
        self.assertEqual(status['recovery_records'][0]['record']['status'],'SUCCESS')

    def test_unknown_inflight_without_saved_id_blocks_collection(self):
        tmp,base,execution,new,patch_paths,patch_owner=self._sandbox_campaign()
        self.addCleanup(tmp.cleanup); self.addCleanup(patch_paths.stop); self.addCleanup(patch_owner.stop)
        cell=replay.cells(self.payload)[3]
        run_claim={'manifest_sha256':continuation.pinned(new/'manifest.json')}
        core.write(new/'run-owner.json',run_claim)
        core.write(execution/f"{cell['label']}-admission.json",{
            'binding':replay.binding(self.payload,cell),'at_unix':1,
            'continuation_manifest_sha256':run_claim['manifest_sha256']})
        modal_stub=SimpleNamespace(FunctionCall=SimpleNamespace(from_id=mock.Mock(side_effect=AssertionError('must not fetch'))))
        with mock.patch.dict('os.environ', {'MODAL_PROFILE':'ducvan122006','MODAL_ENVIRONMENT':'main'}, clear=False), \
             mock.patch.dict('sys.modules', {'modal':modal_stub}):
            with self.assertRaisesRegex(ValueError,'without saved call ID'):
                continuation.collect(ROOT)
        modal_stub.FunctionCall.from_id.assert_not_called()

    def test_run_executes_only_five_new_score_cells_once(self):
        tmp,base,execution,new,patch_paths,patch_owner=self._sandbox_campaign()
        self.addCleanup(tmp.cleanup); self.addCleanup(patch_paths.stop); self.addCleanup(patch_owner.stop)
        # Reconcile the historical in-flight score on the isolated copy first.
        cell=replay.cells(self.payload)[2]
        score=self._score_receipt(self.payload,cell,core.read(execution/'4b-inspect-receipt.json'))
        core.write(execution/f"{cell['label']}-receipt.json",score)
        calls=[]; function_pins=core.read(execution/'functions.json')
        execution_ref=execution
        class FakeCall:
            def __init__(self,cell): self.object_id='fc-fake-'+cell['label']; self.cell=cell
            def get(self,timeout):
                self.timeout=timeout
                return json.dumps(ContinuationRegressionTests._score_receipt(self_payload,self.cell,core.read(execution_ref/(self.cell['arm']+'-inspect-receipt.json'))))
        self_payload=self.payload
        class FakeMethod:
            def __init__(self,arm): self.arm=arm; self.object_id=function_pins[arm]['score']
            def hydrate(self): return SimpleNamespace(object_id=self.object_id)
            def spawn(self,wire,binding):
                cell=next(c for c in replay.cells(self_payload) if c['arm']==self.arm and c['operation']=='score' and c['request_id']==wire['id'])
                calls.append(cell['label']); return FakeCall(cell)
        class FakeInstance:
            def __init__(self,arm): self.score=FakeMethod(arm)
        class FakeCls:
            @staticmethod
            def from_name(app,name,environment_name):
                arm='4b' if '4b' in app else '8b'
                return lambda:FakeInstance(arm)
        class ModalTimeout(Exception): pass
        modal_stub=SimpleNamespace(Cls=FakeCls,exception=SimpleNamespace(TimeoutError=ModalTimeout),
                                   FunctionCall=SimpleNamespace(from_id=mock.Mock()))
        with mock.patch.dict('os.environ', {'MODAL_PROFILE':'ducvan122006','MODAL_ENVIRONMENT':'main'}, clear=False), \
             mock.patch.dict('sys.modules', {'modal':modal_stub}):
            continuation.run(ROOT)
            self.assertEqual(calls,[c['label'] for c in replay.cells(self.payload)[3:]])
            with self.assertRaisesRegex(ValueError,'already admitted work'):
                continuation.run(ROOT)
        self.assertEqual(len(calls),5)
        self.assertFalse(any(label.endswith('inspect') for label in calls))
        self.assertEqual(len({core.read(execution/f"{label}-submission.json")['call_id']
                              for label in [c['label'] for c in replay.cells(self.payload)[:3]]}),3)
        scores=replay.load_scores(self.payload,ROOT)
        self.assertEqual(set(scores),{'4b','8b'})
        self.assertEqual(len(list(new.glob('*collection-*.json'))),0)

    def test_history_and_function_drift_are_rejected_before_new_calls(self):
        tmp,base,execution,new,patch_paths,patch_owner=self._sandbox_campaign()
        self.addCleanup(tmp.cleanup); self.addCleanup(patch_paths.stop); self.addCleanup(patch_owner.stop)
        pinned_file=next(iter(continuation.core.read(new/'manifest.json')['history_pins']))
        (execution/pinned_file).write_text('drift',encoding='utf-8')
        with self.assertRaisesRegex(ValueError,'history drift'):
            continuation.validate(ROOT)
