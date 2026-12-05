"""Host preflight and sealed predecessor readers, strictly zero RPC effects."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.deployments.modal_cm4_runtime import matched_pin_retry_service as service
from pipeline_v2.experiments.cm4_modal_runtime import handoff_operator as host
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from .test_matched_retry import Owners
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.effects import encoded
from hashlib import sha256
import json

ROOT=Path(__file__).resolve().parents[4]


class MatchedPinHostTests(unittest.TestCase):
    def snapshot(self):
        return host.read_json(ROOT/'pipeline_v2/reviews/cm4_provider_pins_20261203/predecessor-state.json')

    def fixture(self):
        original={'tasks':{'ta-original':{'app_id':'ap-pinned'}}}
        grant={'version':service.prior.VERSION,'run_id':service.prior.RUN,'manifest_sha256':service.OLD_MANIFEST,
            'owner':service.OLD_OWNER,'retained_predecessor':service.prior.predecessor(),
            'predecessor_evidence_sha256':fingerprint(original),'controller_requests':0,
            'helper_allowance':service.base.launch(service.OLD_MANIFEST)['runtime_profile']['helper_allowance'],
            'allowance_reset':False,'worker_restart':{'function_call_id':service.OLD_CALL,
            'initial_task_id':service.OLD_TASK,'input_id':'in-prior:1-1',
            'config_sha256':sha256(encoded(service.prior.launch(service.OLD_MANIFEST))).hexdigest()}}
        owners=Owners({'global-cpu-owner':service.OLD_OWNER,service.prior.GRANT_KEY:grant})
        config=service.launch('a'*64);snapshot=self.snapshot()
        task=lambda t:{'task_id':t,'app_id':'ap-pinned','finished_at':1,'status':'GENERIC_STATUS_FAILURE'}
        graph=[{'call_id':service.OLD_CALL,'status':'FAILURE','children':[],'task_id':service.OLD_TASK,'input_id':'in-prior:1-1'}]
        def inspect(*args,**kwargs):
            return service.inspect_predecessor(*args,**kwargs,inspect_task=task,load_graph=lambda:graph,
                load_state=lambda:snapshot,target_absent=lambda:True,
                original_inspector=lambda *a,**k:deepcopy(original))
        return config,owners,snapshot,inspect,task

    def test_actual_snapshot_reservation51_and_state_mutations_fail(self):
        snapshot=self.snapshot()
        proof=service.verify_state(snapshot)
        self.assertEqual(proof['admission_reservation'],{'input_tokens':51,'logical_items':1})
        for kind in ('submission','extra','generation','blob','provider','failure'):
            x=deepcopy(snapshot)
            if kind=='submission':x['paths'].append(service.ADMISSION.replace('admission.json','submission.json'))
            elif kind=='extra':x['paths'].append('work/unaccounted.json')
            elif kind=='generation':x['generations'][0]['seal']='a'*64
            elif kind=='blob':x['blobs'][next(iter(x['blobs']))]='00'
            elif kind=='provider':x['provider_source_hex']='00'
            else:x['failure']['message']='Other error'
            with self.subTest(kind=kind),self.assertRaises(RuntimeError):service.verify_state(x)

    def test_claim_keeps_reservation_owner_and_predecessor_terminal_reentry(self):
        config,owners,snapshot,inspect,task=self.fixture()
        before=owners.get(service.prior.GRANT_KEY)
        identity={'input_id':'in-pin:1-1','function_call_id':'fc-pin','task_id':'ta-pin'}
        grant,restarting=service.claim(owners,config,'a'*24,invocation=identity,
            inspect_task=task,predecessor_inspector=inspect)
        self.assertFalse(restarting)
        self.assertEqual(grant['value']['old_admission_reservation_preserved'],{'input_tokens':51,'logical_items':1})
        self.assertEqual(owners.get(service.prior.GRANT_KEY),before)
        self.assertEqual(owners.get('global-cpu-owner'),service.OLD_OWNER)
        with self.assertRaises(RuntimeError):service.claim(owners,config,'a'*24,
            invocation={**identity,'function_call_id':'fc-foreign'},inspect_task=task,predecessor_inspector=inspect)
        owners.values[service.GRANT_KEY+':terminal']={'manifest_sha256':'a'*64,'run_id':service.RUN,'status':'complete'}
        owners.values.pop('global-cpu-owner')
        proof=inspect(config,owners,current_invocation=identity)
        self.assertTrue(proof['state_proof']['admission_preserved'])
        with self.assertRaises(RuntimeError):inspect(config,owners,current_invocation={**identity,'function_call_id':'fc-wrong'})

    def test_actual_remote_snapshot_reader_matches_sealed_proof(self):
        from modal.volume import FileEntryType
        x=self.snapshot();prefix='runs/'+service.prior.RUN;raws={}
        for i,row in enumerate(x['generations'],1):
            raws[f'generations/{i:020d}.json']=bytes.fromhex(row['raw_hex'])
            raws[f'generations/{i:020d}.sha256']=row['seal'].encode()
        raws.update({'blobs/'+h:bytes.fromhex(v)for h,v in x['blobs'].items()})
        raws[service.FAILURE]=json.dumps(x['failure']).encode()
        class Volume:
            def iterdir(self,*args,**kwargs):return [SimpleNamespace(path=prefix+'/'+p,type=FileEntryType.FILE)for p in x['paths']]
            def read_file(self,path):return [raws[path.removeprefix(prefix+'/')]]
        actual=host._remote_pin_state(Volume(),service,host._old_provider_bytes(ROOT,service))
        self.assertEqual(service.verify_state(actual),service.verify_state(x))

    def test_preflight_preserves_owner_and_grants_rejects_existing_current_grant(self):
        config=service.launch('a'*64)
        plan={'stage':service.STAGE,'manifest_sha256':'a'*64,'target_run_id':service.RUN}
        owners=Owners({'global-cpu-owner':service.OLD_OWNER,service.prior.GRANT_KEY:{'preserve':51}})
        before=deepcopy(owners.values)
        with TemporaryDirectory(dir=ROOT/'cache') as d:
            write_once(Path(d)/'launch.json',config)
            host._preflight(owners,plan,d)
            self.assertEqual(owners.values,before)
            owners.values[service.GRANT_KEY]={'admitted':True}
            with self.assertRaises(RuntimeError):host._preflight(owners,plan,d)
            owners.values.pop(service.GRANT_KEY)
            owners.values['global-cpu-owner']={'wrong':True}
            with self.assertRaises(RuntimeError):host._preflight(owners,plan,d)

    def test_provider_bytes_are_old_sealed_overlay_not_current_source(self):
        from hashlib import sha256
        raw=host._old_provider_bytes(ROOT,service)
        self.assertEqual(sha256(raw).hexdigest(),service.OLD_PROVIDER_SHA)
        self.assertNotEqual(raw,(ROOT/'pipeline_v2/experiments/cm4_modal_runtime/compute/providers.py').read_bytes())
        with TemporaryDirectory(dir=ROOT/'cache') as d:
            with self.assertRaises(RuntimeError):host._old_provider_bytes(d,service)

    def test_reader_rejects_wrong_generation_before_reading_blobs(self):
        class Volume:
            reads=[]
            def iterdir(self,*args,**kwargs):return []
            def read_file(self,path):
                self.reads.append(path)
                return [b'{}'] if path.endswith('.json')else[b'wrong']
        volume=Volume()
        with self.assertRaises(RuntimeError):host._remote_pin_state(volume,service,b'provider')
        self.assertFalse(any('/blobs/'in n for n in volume.reads))

    def test_original_failure_reader_rejects_extra_state_and_bounded_read(self):
        from modal.volume import FileEntryType
        class Volume:
            def iterdir(self,prefix,**kwargs):
                return [SimpleNamespace(path=prefix+'/unexpected/submission.json',type=FileEntryType.FILE)]
            def read_file(self,path):raise AssertionError('Unexpected state must fail before read')
        with self.assertRaises(RuntimeError):host._remote_failure_state(None,Volume(),'old','failure.json')
        volume=SimpleNamespace(read_file=lambda _:iter([b'a'*4,b'b'*4]))
        with self.assertRaises(RuntimeError):host._bounded_remote_read(volume,'evidence',7)


if __name__=='__main__':unittest.main()
