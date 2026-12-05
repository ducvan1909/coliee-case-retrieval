"""Actual Modal PIPE process/readers with fake router; no network or model.

The single-thread selector loop skips its cross-thread wakeup socket because
all test IO is fake. It runs real asyncio tasks/timers and SDK reader logic;
this does not claim real grpclib/Modal managed-loop integration.
"""
import asyncio
import json
import selectors
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch

from modal.exception import ExecTimeoutError
from modal_proto import api_pb2,task_command_router_pb2 as sr_pb2
from . import cpu_source_probe as p
from .test_cpu_source_probe import FakeBackend,IDENTITY,EXPECTED


class OfflineLoop(asyncio.SelectorEventLoop):
    def __init__(self):
        class NoIOSelector(selectors.SelectSelector):
            def select(self,timeout=None):
                if self.get_map():raise AssertionError('Offline tests must not open sockets')
                if timeout is None:raise AssertionError('Offline task stalled without a deadline')
                if timeout>0:time.sleep(timeout)
                return []
        super().__init__(selector=NoIOSelector())
    def _make_self_pipe(self):self._ssock=self._csock=None
    def _close_self_pipe(self):pass
    def _write_to_self(self):pass


class FakeRouter:
    def __init__(self,stdout=b'late stdout',stderr=b'late stderr',exit_code=0):
        self.stdout=stdout;self.stderr=stderr;self.exit_code=exit_code;self.started=[]
        self.wait_done=False;self.delivered_after_wait=[];self.read_error=None;self.wait_error=None
        self.start_error=None;self.empty_chunk=False;self.never_stdout=False

    async def exec_start(self,request):
        self.started.append(request)
        if self.start_error:raise self.start_error('hidden sensitive exception')

    async def exec_wait(self,*args):
        self.wait_done=True
        if self.wait_error:raise self.wait_error('hidden sensitive exception')
        return sr_pb2.TaskExecWaitResponse(code=self.exit_code)

    async def exec_stdio_read(self,task,execution,fd,deadline):
        # wait() finishes before either stream delivers its first byte.
        await asyncio.sleep(.001)
        self.delivered_after_wait.append(self.wait_done)
        is_out=fd==api_pb2.FILE_DESCRIPTOR_STDOUT
        if is_out and self.never_stdout:await asyncio.sleep(10)
        value=self.stdout if is_out else self.stderr
        if value or self.empty_chunk:yield SimpleNamespace(data=value)
        if is_out and self.read_error:raise self.read_error('hidden sensitive exception')


class SDKStreamsTests(TestCase):
    def setUp(self):
        self.loop=OfflineLoop();self.addCleanup(self.loop.close)
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.output=Path(self.temp.name)

    def capture(self,router,timeout=1):
        from modal._utils.async_utils import synchronizer
        async def client():return object()
        async def factory(client,container):return router
        # SDK readers require the current loop to be the SDK-managed loop.
        # Bind that identity check to this no-network loop for the fixture.
        with patch.object(synchronizer,'_get_loop',return_value=self.loop):
            return self.loop.run_until_complete(p.sdk_exec_capture('ta-fake','print("hash")',
                client_factory=client,router_factory=factory,timeout_seconds=timeout))

    def test_actual_sdk_pipe_drains_delayed_stdout_stderr_after_exit(self):
        router=FakeRouter();result=self.capture(router)
        self.assertEqual((result['stdout'],result['stderr'],result['exit_code']),(b'late stdout',b'late stderr',0))
        self.assertEqual(router.delivered_after_wait,[True,True]);self.assertEqual(result['phase'],'captured')
        self.assertEqual(result['stream_complete'],{'stdout':True,'stderr':True})
        request=router.started[0]
        self.assertEqual(list(request.command_args),['python','-I','-S','-B','-c','print("hash")'])
        self.assertEqual(request.stdout_config,sr_pb2.TaskExecStdoutConfig.TASK_EXEC_STDOUT_CONFIG_PIPE)

    def test_nonzero_remote_exit_preserved_and_rejected_before_validation(self):
        result=self.capture(FakeRouter(exit_code=23))
        with self.assertRaises(RuntimeError):p.persist_exec_capture(self.output,result)
        self.assertEqual(json.loads((self.output/'hash-exec-receipt.json').read_bytes())['exit_code'],23)
        self.assertEqual((self.output/'hash-exec.stderr.bin').read_bytes(),b'late stderr')

    def test_timeout_swallowed_by_sdk_is_detected_even_with_valid_looking_output(self):
        router=FakeRouter(stdout=(p.MARKER+'{}\n').encode());router.read_error=ExecTimeoutError
        result=self.capture(router)
        self.assertEqual(result['exit_code'],0);self.assertEqual(result['stream_errors']['stdout'],'ExecTimeoutError')
        self.assertFalse(result['stream_complete']['stdout'])
        with self.assertRaises(RuntimeError):p.persist_exec_capture(self.output,result)

    def test_wait_timeout_cannot_be_success_even_when_both_streams_finish(self):
        router=FakeRouter();router.wait_error=ExecTimeoutError;result=self.capture(router)
        self.assertEqual(result['exit_code'],-1);self.assertIn('wait',result['stream_errors'])
        with self.assertRaises(RuntimeError):p.persist_exec_capture(self.output,result)

    def test_read_failure_retains_partial_bytes_and_error_type_only(self):
        router=FakeRouter(stdout=b'partial');router.read_error=ValueError;result=self.capture(router)
        with self.assertRaises(RuntimeError):p.persist_exec_capture(self.output,result)
        self.assertEqual(result['stdout'],b'partial')
        self.assertNotIn('hidden sensitive',json.dumps(json.loads((self.output/'hash-exec-receipt.json').read_bytes())))

    def test_capture_limit_is_bounded_and_not_complete(self):
        result=self.capture(FakeRouter(stdout=b'x'*(p.EXEC_LIMITS['stdout']+1)))
        self.assertEqual(len(result['stdout']),p.EXEC_LIMITS['stdout'])
        self.assertFalse(result['stream_complete']['stdout'])
        with self.assertRaises(RuntimeError):p.persist_exec_capture(self.output,result)

    def test_start_error_records_possible_attempt_without_duplicate_start(self):
        router=FakeRouter();router.start_error=RuntimeError;result=self.capture(router)
        self.assertTrue(result['exec_start_attempted']);self.assertEqual(len(router.started),1)
        self.assertEqual(result['phase'],'exec_start');self.assertIsNone(result['exit_code'])

    def test_local_deadline_does_not_accept_exit_before_incomplete_stream(self):
        router=FakeRouter();router.never_stdout=True;result=self.capture(router,.015)
        self.assertEqual(result['error_type'],'TimeoutError');self.assertFalse(result['stream_complete']['stdout'])
        self.assertEqual(result['exit_code'],0)

    def test_empty_chunk_is_not_clean_eof(self):
        router=FakeRouter(stdout=b'');router.empty_chunk=True;result=self.capture(router)
        self.assertFalse(result['stream_complete']['stdout']);self.assertIn('stdout',result['stream_errors'])

    def test_probe_missing_or_duplicate_marker_keeps_capture_and_cleans_up(self):
        for suffix,raw in [('none',b''),('duplicate',(p.MARKER+'{}\n'+p.MARKER+'{}\n').encode())]:
            backend=FakeBackend()
            backend.exec_hash=lambda *args,raw=raw:self.capture(FakeRouter(stdout=raw,stderr=b''))
            output=self.output/suffix
            with self.subTest(suffix=suffix),self.assertRaises(ValueError):
                p.probe(output,backend,IDENTITY,EXPECTED,confirmed=True,wait=lambda _:None)
            self.assertTrue(backend.restored);self.assertTrue((output/'hash-exec-receipt.json').exists())
            self.assertFalse((output/'result.json').exists())

    def test_probe_nonzero_or_incomplete_capture_kept_and_cleanup_done(self):
        for suffix,code,timeout in [('exit',5,False),('partial',0,True)]:
            router=FakeRouter(exit_code=code)
            if timeout:router.read_error=ExecTimeoutError
            backend=FakeBackend();backend.exec_hash=lambda *args,router=router:self.capture(router)
            output=self.output/suffix
            with self.assertRaises(RuntimeError):p.probe(output,backend,IDENTITY,EXPECTED,confirmed=True,wait=lambda _:None)
            self.assertTrue(backend.restored);self.assertTrue((output/'hash-exec-receipt.json').exists())
            self.assertFalse((output/'mounted-source-hashes.json').exists())

    def test_stream_artifacts_are_write_once(self):
        result=self.capture(FakeRouter(stdout=b'one',stderr=b''));p.persist_exec_capture(self.output,result)
        with self.assertRaises(FileExistsError):p.persist_exec_capture(self.output,result)
        self.assertEqual((self.output/'hash-exec.stdout.bin').read_bytes(),b'one')

    def test_invalid_utf8_preserved_before_decode_rejection(self):
        result=self.capture(FakeRouter(stdout=b'\xff',stderr=b''))
        with self.assertRaises(UnicodeDecodeError):p.persist_exec_capture(self.output,result)
        self.assertEqual((self.output/'hash-exec.stdout.bin').read_bytes(),b'\xff')
        self.assertTrue((self.output/'hash-exec-receipt.json').exists())

    def test_probe_success_with_real_sdk_readers_and_delayed_valid_hash(self):
        backend=FakeBackend();original=backend.exec_hash
        def exec_hash(container,command):
            expected=original(container,command)
            return self.capture(FakeRouter(stdout=expected['stdout'],stderr=b''))
        backend.exec_hash=exec_hash
        output=self.output/'success'
        value=p.probe(output,backend,IDENTITY,EXPECTED,confirmed=True,wait=lambda _:None)
        self.assertEqual(value['verified_code_files'],1);self.assertTrue(backend.restored)
        receipt=json.loads((output/'hash-exec-receipt.json').read_bytes())
        self.assertEqual(receipt['exit_code'],0);self.assertEqual(receipt['stream_complete'],{'stdout':True,'stderr':True})
        self.assertFalse(value['resend_authorized'])


if __name__=='__main__':main()
