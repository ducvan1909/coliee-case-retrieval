"""Offline protocol tests only; fake metadata, autoscaler and hash command."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import AsyncMock,patch

from . import cpu_source_probe as p


IDENTITY={'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'}
EXPECTED={'pipeline_v2/old.py':sha256(b'old').hexdigest()}
HISTORY=[{'version':'v2','time_deployed':'2026-11-30 13:45:00+07:00'}]


class FakeBackend:
    def __init__(self):
        self.calls=[];self.warmed=False;self.restored=False;self.raise_warm=None;self.raise_exec=None
        self.raise_restore=False;self.bad_hash=False;self.history_calls=0;self.drift_at=None
        self.busy=False;self.bad_function=False;self.bad_task=False;self.delay_ready=False;self.bad_nonce=False
        self.initial_backlog=False

    def apps(self):
        self.calls.append('apps')
        return [{'app_id':'ap-cpu','description':p.APP,'state':'deployed','tasks':'1'if self.busy else'0'}]

    def history(self,app):
        self.calls.append('history');self.history_calls+=1
        return ([{'version':'v3','time_deployed':'2026-11-30 13:46:00+07:00'}]
            if self.drift_at is not None and self.history_calls>=self.drift_at else HISTORY)

    def containers(self,app=None):
        self.calls.append('containers')
        if not self.warmed or self.restored or self.delay_ready:return []
        return [{'app_id':'ap-cpu','app_name':p.APP,'container_id':'ta-cpu'}]

    def function_id(self):return 'fu-other'if self.bad_function else p.FUNCTION

    def stats(self):
        return {'backlog':int(self.initial_backlog),'num_running_inputs':0,
            'num_total_runners':int(self.warmed and not self.restored)}

    def warm(self):
        self.calls.append('warm');self.warmed=True
        if self.raise_warm:raise self.raise_warm('fixture')

    def restore(self):
        self.calls.append('restore')
        if self.raise_restore:raise RuntimeError('credential-like-text-must-not-save')
        self.restored=True

    def task_info(self,container):
        self.calls.append('task_info')
        return {'app_id':'ap-foreign'if self.bad_task else'ap-cpu','container_id':container,'started_at':1.0,'finished_at':0}

    def exec_hash(self,container,command):
        self.calls.append('exec')
        if self.raise_exec:raise self.raise_exec('sensitive fixture')
        namespace={}
        # Extract nonce literal only, do not execute the remote hash script.
        import ast
        module=ast.parse(command)
        nonce=next(ast.literal_eval(node.value)for node in module.body if isinstance(node,ast.Assign)
            and any(isinstance(t,ast.Name)and t.id=='nonce'for t in node.targets))
        stdout=p.MARKER+json.dumps({'nonce':'wrong'if self.bad_nonce else nonce,'root':'/opt/cm4',
            'files':[{'path':name,'sha256':'0'*64 if self.bad_hash else digest,'bytes':3}for name,digest in EXPECTED.items()]})
        return {'stdout':stdout.encode(),'stderr':b'','exit_code':0,'phase':'captured','error_type':None,
            'stream_complete':{'stdout':True,'stderr':True},'stream_errors':{}}


class ProbeTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.output=Path(self.temp.name)/'probe';self.backend=FakeBackend();self.time=0

    def clock(self):return self.time
    def wait(self,seconds):self.time+=seconds
    def probe(self,**kw):
        return p.probe(self.output,self.backend,IDENTITY,EXPECTED,confirmed=True,
            clock=self.clock,wait=self.wait,**kw)

    def test_success_hashes_exact_and_restores_zero_without_function_input(self):
        value=self.probe()
        self.assertEqual(value['verified_code_files'],1)
        self.assertFalse(value['read_only_overall']);self.assertTrue(value['cpu_container_can_start_and_bill'])
        self.assertEqual(value['function_inputs_submitted'],0);self.assertFalse(value['resend_authorized'])
        self.assertTrue(value['cpu_container_quiescence_confirmed'])
        self.assertEqual(self.backend.calls.count('warm'),1);self.assertEqual(self.backend.calls.count('exec'),1)
        self.assertEqual(self.backend.calls.count('restore'),1)
        self.assertEqual(json.loads((self.output/'cleanup.json').read_text())['autoscaler_min_zero_restored'],True)

    def test_declared_confirmation_and_profile_required_before_remote(self):
        with self.assertRaises(ValueError):p.probe(self.output,self.backend,IDENTITY,EXPECTED)
        with self.assertRaises(ValueError):p.probe(self.output,self.backend,{**IDENTITY,'profile':'old'},EXPECTED,confirmed=True)
        self.assertEqual(self.backend.calls,[])

    def test_wrong_function_or_initial_busy_or_backlog_never_warms(self):
        for attribute in ('bad_function','busy','initial_backlog'):
            with self.subTest(attribute=attribute):
                self.backend=FakeBackend();setattr(self.backend,attribute,True)
                with self.assertRaises(ValueError):self.probe()
                self.assertNotIn('warm',self.backend.calls)

    def test_new_deployment_refused_before_warming(self):
        self.backend.history=lambda app:[{'version':'v3','time_deployed':'2026-11-30 14:00:00+07:00'}]
        with self.assertRaises(ValueError):self.probe()
        self.assertNotIn('warm',self.backend.calls)

    def test_history_drift_during_warm_exec_and_cleanup_is_failure(self):
        for ordinal in (2,3,4):
            with self.subTest(ordinal=ordinal):
                self.output=Path(self.temp.name)/f'probe{ordinal}';self.backend=FakeBackend();self.backend.drift_at=ordinal
                with self.assertRaises((ValueError,RuntimeError)):self.probe()
                self.assertEqual(self.backend.calls.count('restore'),1)
                self.assertTrue((self.output/'failure.json').exists());self.assertFalse((self.output/'result.json').exists())

    def test_warm_rpc_may_apply_then_fail_cleanup_still_runs(self):
        self.backend.raise_warm=RuntimeError
        with self.assertRaises(RuntimeError):self.probe()
        self.assertTrue(self.backend.restored);self.assertNotIn('exec',self.backend.calls)

    def test_exec_failure_and_interrupt_cleanup_once_and_no_resend(self):
        for failure in (RuntimeError,KeyboardInterrupt):
            with self.subTest(failure=failure):
                self.output=Path(self.temp.name)/failure.__name__;self.backend=FakeBackend();self.backend.raise_exec=failure
                with self.assertRaises(failure):self.probe()
                self.assertTrue(self.backend.restored)
                self.assertEqual(self.backend.calls.count('exec'),1)
                self.assertFalse(json.loads((self.output/'failure.json').read_text())['resend_authorized'])

    def test_cleanup_failure_records_exact_manual_command_without_error_text(self):
        self.backend.raise_restore=True
        with self.assertRaises(RuntimeError):self.probe()
        record=json.loads((self.output/'cleanup.json').read_text())
        self.assertEqual(record['manual_cleanup_command'],p.MANUAL_CLEANUP)
        self.assertFalse(record['autoscaler_min_zero_restored'])
        self.assertNotIn('credential-like-text',json.dumps(record))

    def test_hash_or_nonce_or_task_identity_mismatch_remains_failure(self):
        for attribute in ('bad_hash','bad_nonce','bad_task'):
            with self.subTest(attribute=attribute):
                self.output=Path(self.temp.name)/attribute;self.backend=FakeBackend();setattr(self.backend,attribute,True)
                with self.assertRaises(ValueError):self.probe()
                self.assertTrue(self.backend.restored);self.assertFalse((self.output/'result.json').exists())

    def test_cpu_start_deadline_restores_without_inference_retry(self):
        self.backend.delay_ready=True
        with self.assertRaises(TimeoutError):self.probe(timeout_seconds=3)
        self.assertTrue(self.backend.restored);self.assertNotIn('exec',self.backend.calls)

    def test_existing_output_and_unknown_history_shape_preserved(self):
        self.output.mkdir();(self.output/'old').write_bytes(b'keep')
        with self.assertRaises(ValueError):self.probe()
        self.assertEqual((self.output/'old').read_bytes(),b'keep');self.assertNotIn('warm',self.backend.calls)
        for rows in ({},[],[{'version':'v2','time_deployed':'2026-11-30 06:45:00'}],
                [{'version':'v2','time_deployed':'2026-11-30 06:48:33+00:00'}]):
            with self.assertRaises(ValueError):p.parse_history(rows)

    def test_full_frozen197_inventory_is_safe_and_command_bounded(self):
        code=p.pinned_code();self.assertEqual(len(code),197)
        command=p.hash_command(code,'0'*32)
        self.assertLess(len(command),28000)
        self.assertNotIn('import modal',command);self.assertNotIn('os.environ',command)
        with patch('subprocess.run')as run:
            with self.assertRaises(ValueError):p.CLIBackend(None).cli('x'*30001)
            run.assert_not_called()

    def test_hash_exec_uses_sdk_managed_bridge_instead_of_cli(self):
        from modal._utils.async_utils import synchronizer
        with patch.object(synchronizer,'create_blocking',return_value=lambda *args:('SDK',args))as bridge,\
                patch('subprocess.run',side_effect=AssertionError('Hash exec must not use CLI')):
            value=p.CLIBackend(None).exec_hash('ta-cpu','fixed command')
        bridge.assert_called_once_with(p.sdk_exec_capture)
        self.assertEqual(value,('SDK',('ta-cpu','fixed command')))

    def test_missing_extra_or_duplicate_output_paths_refused(self):
        good={'nonce':'n','root':'/opt/cm4','files':[{'path':'pipeline_v2/old.py','sha256':EXPECTED['pipeline_v2/old.py'],'bytes':3}]}
        for files in ([],good['files']*2,[{'path':'pipeline_v2/foreign.py','sha256':'0'*64,'bytes':0}]):
            with self.subTest(files=files),self.assertRaises(ValueError):
                p.validate_hash_output(p.MARKER+json.dumps({**good,'files':files}),EXPECTED,'n')

    def test_unsafe_manifest_code_paths_rejected(self):
        for name in ('../escape.py','pipeline_v2/../escape.py','pipeline_v2/reviews/secret.py','pipeline_v2/a.txt','/etc/passwd'):
            with self.subTest(name=name):
                path=Path(self.temp.name)/'manifest.json';raw=json.dumps({'code':{name:'0'*64}}).encode();path.write_bytes(raw)
                with patch.object(p,'MANIFEST_SHA',sha256(raw).hexdigest()),self.assertRaises(ValueError):p.pinned_code(path)

    def test_during_function_input_blocks_hash_and_cleanup_success_is_distinct(self):
        def stats():
            return {'backlog':0,'num_running_inputs':int(self.backend.warmed and not self.backend.restored),
                'num_total_runners':int(self.backend.warmed and not self.backend.restored)}
        self.backend.stats=stats
        with self.assertRaises(ValueError):self.probe()
        self.assertNotIn('exec',self.backend.calls);self.assertTrue(self.backend.restored)

    def test_post_restore_metadata_failure_does_not_claim_reset_failed(self):
        self.backend.drift_at=4
        with self.assertRaises(RuntimeError):self.probe()
        value=json.loads((self.output/'cleanup.json').read_text())
        self.assertTrue(value['autoscaler_min_zero_restored'])
        self.assertEqual(value['cleanup_phase'],'verify_final_metadata')

    def test_pending_task_is_polled_until_started_before_hash_exec(self):
        original=self.backend.task_info;seen=[]
        def info(container):
            value=original(container);seen.append(value)
            if len(seen)==1:value['started_at']=0
            return value
        self.backend.task_info=info
        self.probe()
        self.assertEqual(len(seen),2);self.assertGreater(self.time,0)
        self.assertLess(self.backend.calls.index('task_info'),self.backend.calls.index('exec'))
        saved=json.loads((self.output/'cpu-task-info.json').read_text())
        self.assertGreater(saved['started_at'],0)

    def test_stuck_pending_task_hits_deadline_then_restores_without_exec(self):
        original=self.backend.task_info
        self.backend.task_info=lambda container:{**original(container),'started_at':0}
        with self.assertRaises(TimeoutError):self.probe(timeout_seconds=3)
        self.assertTrue(self.backend.restored);self.assertNotIn('exec',self.backend.calls)
        self.assertFalse((self.output/'cpu-task-info.json').exists())

    def test_malformed_start_or_finished_task_fails_immediately(self):
        original=self.backend.task_info
        for key,value in [('started_at',-1),('started_at',None),('started_at','1'),('started_at',True),
                ('started_at',float('nan')),('started_at',float('inf')),('finished_at',1)]:
            with self.subTest(key=key,value=value):
                self.output=Path(self.temp.name)/f'invalid{len(list(Path(self.temp.name).iterdir()))}'
                self.backend=FakeBackend();original=self.backend.task_info
                self.backend.task_info=lambda container,key=key,value=value:{**original(container),key:value}
                with self.assertRaises(ValueError):self.probe()
                self.assertEqual(self.time,0);self.assertNotIn('exec',self.backend.calls);self.assertTrue(self.backend.restored)

    def test_task_info_uses_modal_managed_loop_without_rpc_or_asyncio_run(self):
        from types import SimpleNamespace
        from modal._utils.async_utils import synchronizer
        seen=[];inside_bridge=[]
        async def task_get_info(request):
            self.assertEqual(inside_bridge,[True])
            seen.append(request.task_id)
            return SimpleNamespace(app_id='ap-cpu',info=SimpleNamespace(id='ta-cpu',started_at=1.0,finished_at=0.0))
        def fake_managed_bridge(async_function):
            # No sockets/real SDK loop: the fake Client and RPC complete inline.
            # This verifies adapter routing, not grpclib loop integration.
            def run():
                inside_bridge.append(True);coroutine=async_function()
                try:
                    coroutine.send(None)
                except StopIteration as done:return done.value
                else:raise AssertionError('Fake metadata coroutine unexpectedly suspended')
                finally:inside_bridge.pop();coroutine.close()
            return run
        client=SimpleNamespace(stub=SimpleNamespace(TaskGetInfo=task_get_info))
        with patch('modal.client._Client.from_env',new=AsyncMock(return_value=client)),\
                patch('asyncio.run',side_effect=AssertionError('Adapter must use Modal managed bridge')),\
                patch.object(synchronizer,'create_blocking',side_effect=fake_managed_bridge)as bridge:
            backend=p.CLIBackend(None)
            one=backend.task_info('ta-cpu');two=backend.task_info('ta-cpu')
        self.assertEqual(bridge.call_count,2)
        self.assertEqual(one,two);self.assertEqual(one['started_at'],1.0)
        self.assertEqual(seen,['ta-cpu','ta-cpu'])


if __name__=='__main__':main()
