"""Real delta journals with exact source packets and synthetic, offline replies."""
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase,SkipTest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.deployments.modal_cm4_runtime import restart_service,query_replay_service
from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core,query_replay_generation as generation
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_query_replay_generation import ROOT,SOURCE,FakeProvider,part


class Crash(BaseException):pass


class QueryReplayCheckpointTests(TestCase):
    @classmethod
    def setUpClass(cls):
        if not(SOURCE/'restored/work/native/session/events.sqlite3').is_file():
            raise SkipTest('Exact paid survey export required')
        cls.manifest={'code':{'fixture':'0'*64}}
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            cls.plan=core.prepare(ROOT,cls.manifest,directory,part())

    def setUp(self):
        for name in ('connect','connect_ex'):
            mocked=patch.object(socket.socket,name,side_effect=AssertionError('No network/provider'))
            mocked.start();self.addCleanup(mocked.stop)

    def checkpoint(self,base,name='initial',restore=False):
        work=base/name/'work';mutable=base/name/'m3_runtime'
        work.mkdir(parents=True);mutable.mkdir(parents=True)
        cp=DeltaCheckpoints(base/'state',{'work':work,'m3_runtime':mutable},lambda:None,
            {'bundle_sha256':'0'*64,'run_id':'offline-query-replay'})
        if restore:cp.restore()
        return work,mutable,cp

    def run_generations(self,work,mutable,cp,provider):
        return restart_service._run_query_generations(core,ROOT,self.manifest,work,part(),cp,mutable,
            method=provider,resolve=provider.resolve,wait=provider.wait)

    def crash_at(self,cp,label):
        original=cp.write
        def write(reason,changes=None):
            result=original(reason,changes=changes)
            if reason==label:raise Crash(label)
            return result
        return patch.object(cp,'write',side_effect=write)

    def test_saved_call_and_raw_restore_then_all21_complete_restore_without_rpc(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            base=Path(directory);provider=FakeProvider(self.plan)
            work,mutable,cp=self.checkpoint(base)
            with self.crash_at(cp,'query_replay_generation_submitted'),self.assertRaises(Crash):
                self.run_generations(work,mutable,cp,provider)
            self.assertEqual(len(provider.calls),1)
            work,mutable,cp=self.checkpoint(base,'after-submission',True)
            self.assertTrue((work/'query-replay-plan.json.sha256').is_file())
            self.assertEqual(len(read_json(work/'query-replay-plan.json')['items']),21)
            with self.crash_at(cp,'query_replay_generation_raw'),self.assertRaises(Crash):
                self.run_generations(work,mutable,cp,provider)
            self.assertEqual(len(provider.calls),1)
            work,mutable,cp=self.checkpoint(base,'after-raw',True)
            first=next(iter(provider.calls.values()))
            def wait(call,telemetry):
                self.assertNotEqual(call.object_id,first.object_id,'Saved raw must avoid RPC')
                return call.raw
            with patch.object(provider,'wait',side_effect=wait):
                self.assertIsNone(self.run_generations(work,mutable,cp,provider))
            self.assertEqual(len(provider.calls),21)
            before=generation.usage(work/'query-generation')
            self.assertEqual(before['physical_requests'],21)
            self.assertEqual(before['unknown_calls'],0)
            self.assertEqual(len(list((work/'query-generation').glob('*/receipt.json'))),21)
            self.assertFalse(cp.failed)
            work,mutable,cp=self.checkpoint(base,'complete-restored',True)
            with (patch.object(provider,'spawn',side_effect=AssertionError('No resend')),
                    patch.object(provider,'resolve',side_effect=AssertionError('No RPC')),
                    patch.object(provider,'wait',side_effect=AssertionError('No RPC'))):
                self.assertIsNone(self.run_generations(work,mutable,cp,provider))
            self.assertEqual(generation.usage(work/'query-generation'),before)
            self.assertEqual(len(generation.load_complete(work,self.plan)),21)

    def test_admission_crash_restore_never_spawns_unknown_call(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            base=Path(directory);provider=FakeProvider(self.plan)
            work,mutable,cp=self.checkpoint(base)
            with self.crash_at(cp,'query_replay_generation_admitted'),self.assertRaises(Crash):
                self.run_generations(work,mutable,cp,provider)
            self.assertEqual(len(provider.calls),0)
            work,mutable,cp=self.checkpoint(base,'restored',True)
            with patch.object(provider,'spawn',side_effect=AssertionError('Unknown admission cannot resend')):
                error=self.run_generations(work,mutable,cp,provider)
            self.assertIsInstance(error,HarnessError)
            self.assertIn('unknown generation admission',str(error))
            self.assertFalse(cp.failed)

    def test_invalid_generation_terminal_both_files_survive_restore(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            base=Path(directory);provider=FakeProvider(self.plan);provider.invalid=True
            work,mutable,cp=self.checkpoint(base)
            error=self.run_generations(work,mutable,cp,provider)
            self.assertIsInstance(error,HarnessError)
            result=query_replay_service.generation_failure(work,error)
            write_once(work/'worker-terminal-result.json',result)
            restart_service._checkpoint_service_result(work,cp,result)
            self.assertFalse(cp.failed)
            self.assertEqual(result['components']['query_generation']['physical_requests'],1)
            self.assertEqual(result['components']['query_generation']['invalid_calls'],1)
            work,mutable,cp=self.checkpoint(base,'restored',True)
            self.assertEqual(read_json(work/'service-native-result.json'),result)
            worker=read_json(work/'worker-terminal-result.json')
            self.assertEqual(worker['error'],result['error'])
            self.assertEqual(worker['components'],result['components'])
            self.assertEqual(generation.usage(work/'query-generation')['invalid_calls'],1)

    def test_original_publication_failure_is_not_converted_to_generation_failure(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            work,mutable,cp=self.checkpoint(Path(directory));provider=FakeProvider(self.plan)
            cp.write('fixture-base')
            original=OSError('fixture commit uncertain')
            with patch.object(cp,'commit',side_effect=original),self.assertRaises(OSError)as caught:
                self.run_generations(work,mutable,cp,provider)
            self.assertIs(caught.exception,original)
            self.assertTrue(cp.failed)
            self.assertEqual(len(provider.calls),0)
            self.assertFalse((work/'service-native-result.json').exists())
            self.assertFalse((work/'worker-terminal-result.json').exists())

    def test_original_writer_failure_propagates_even_without_poisoned_checkpoint(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            work,mutable,cp=self.checkpoint(Path(directory));provider=FakeProvider(self.plan)
            original=OSError('fixture admission writer failure');open_path=Path.open
            def fail_admission(path,*args,**kwargs):
                if path.name=='admission.json':raise original
                return open_path(path,*args,**kwargs)
            with patch.object(Path,'open',fail_admission),self.assertRaises(OSError)as caught:
                self.run_generations(work,mutable,cp,provider)
            self.assertIs(caught.exception,original)
            self.assertFalse(cp.failed)
            self.assertEqual(len(provider.calls),0)
            self.assertFalse((work/'service-native-result.json').exists())
            self.assertFalse((work/'worker-terminal-result.json').exists())
