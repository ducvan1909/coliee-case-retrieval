"""Offline retry authorization tests using captured read-only predecessor proof."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_retry_service as service
from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_service as base

ROOT=Path(__file__).resolve().parents[4]


class Owners(dict):
    def put(self,key,value,skip_if_exists=False):
        if skip_if_exists and key in self:return False
        self[key]=deepcopy(value);return True


class RetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        snapshot=ROOT/'cache/lc412-retry/predecessor-snapshot.json'
        launch=ROOT/'cache/cm4-prepared/a2c06ca12d4870c03e123e63-652d3e13ec68/launch.json'
        if not snapshot.is_file()or not launch.is_file():raise unittest.SkipTest('Captured predecessor unavailable')
        cls.snapshot=read_json(snapshot);cls.old=read_json(launch)

    def setUp(self):
        self.attestation=service.build_attestation(self.snapshot,self.old)
        self.config=service.launch('b'*64,self.old['source_contract'],self.attestation)
        self.owners=Owners(deepcopy(self.snapshot['owners']))

    def inspect(self,config,owners,state_root=None,current_invocation=None,**kwargs):
        return service.inspect_predecessor(config,owners,state_root,current_invocation,
            inspect_task=lambda task:self.snapshot['tasks'][task],
            load_graph=lambda:deepcopy(self.snapshot['call_graph']),
            load_failure=lambda:deepcopy(self.snapshot['failure']),**kwargs)

    def test_exact_evidence_and_scope(self):
        self.assertEqual(service.validate_config(self.config,'b'*64,service.core.TARGET),self.config)
        self.assertEqual(self.config['source_contract'],self.old['source_contract'])
        self.assertEqual(self.config['max_new_controller_calls'],1014)
        self.assertEqual(self.config['source_contract']['remaining_helper_requests'],{'embedding':5,'reranker':6})
        self.assertFalse(self.config['allowance_reset'])
        self.assertNotEqual(service.FENCE,base.FENCE)
        lineage=service.lineage(self.config)
        self.assertEqual(lineage['predecessor_call_id'],service.OLD_CALL)
        self.assertEqual(lineage['predecessor_source_proof_sha256'],self.attestation['snapshot_sha256'])
        self.assertNotIn('retry_lineage',self.config['source_contract'])

    def test_mutated_predecessor_evidence_rejected(self):
        mutations=[lambda s:s.update(call_id='fc-foreign'),
            lambda s:s.update(input_id=service.OLD_GRAPH_INPUT),
            lambda s:s.update(config_sha256=service.OLD_CONFIG_BINDING),
            lambda s:s.update(target_absent=False),
            lambda s:s['failure'].update(type='TimeoutError'),
            lambda s:s['failure'].update(message='another error'),
            lambda s:s['call_graph'][0].update(status='RUNNING'),
            lambda s:s['call_graph'][0].update(children=[{}]),
            lambda s:s['tasks'][service.OLD_TASK].update(finished_at=0),
            lambda s:s['owners'].pop(base.FENCE),
            lambda s:s['owners'][base.grant_key(self.old['source_contract'])].update(max_new_controller_calls=1109)]
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                snapshot=deepcopy(self.snapshot);mutation(snapshot)
                with self.assertRaises((RuntimeError,ValueError)):
                    service.build_attestation(snapshot,self.old)

    def test_read_only_inspection_checks_live_old_grants_and_absence(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            before=deepcopy(self.owners)
            self.inspect(self.config,self.owners,directory)
            self.assertEqual(before,self.owners)
            target=Path(directory)/'runs'/service.core.TARGET;target.mkdir(parents=True)
            with self.assertRaisesRegex(RuntimeError,'target must be absent'):
                self.inspect(self.config,self.owners,directory)
            # Existing paths are allowed only in the authenticated reentry
            # route; claim() then runs the common immutable takeover protocol.
            self.inspect(self.config,self.owners,directory,current_invocation={'not':'used here'})
            self.owners[base.FENCE]['max_new_controller_calls']=1109
            with self.assertRaisesRegex(RuntimeError,'predecessor grant changed'):
                self.inspect(self.config,self.owners,directory,current_invocation={})

    def test_late_old_takeover_or_task_change_rejected(self):
        key=base.FENCE+':restart-after:'+service.OLD_TASK
        self.owners[key]={'task_id':'ta-late'}
        with self.assertRaisesRegex(RuntimeError,'takeover chain changed'):
            self.inspect(self.config,self.owners,target_absent=lambda:True)
        self.owners.pop(key)
        with self.assertRaisesRegex(RuntimeError,'task proof changed'):
            service.inspect_predecessor(self.config,self.owners,target_absent=lambda:True,
                inspect_task=lambda task:{**self.snapshot['tasks'][task],'finished_at':0})

    def test_best_effort_graph_task_may_fill_only_exact_terminal_writer(self):
        for task in ('',service.OLD_TASK,'ta-foreign'):
            graph=deepcopy(self.snapshot['call_graph']);graph[0]['task_id']=task
            kwargs={'inspect_task':lambda task:self.snapshot['tasks'][task],
                'load_graph':lambda:graph,'load_failure':lambda:self.snapshot['failure'],
                'target_absent':lambda:True}
            if task=='ta-foreign':
                with self.assertRaisesRegex(RuntimeError,'complete old takeover chain'):
                    service.inspect_predecessor(self.config,self.owners,**kwargs)
            else:service.inspect_predecessor(self.config,self.owners,**kwargs)

    def test_first_claim_and_same_input_takeover_preserve_old_grants(self):
        first={'input_id':'in-new-retry:0-0','function_call_id':'fc-new-retry','task_id':'ta-retry-first'}
        second={**first,'task_id':'ta-retry-second'}
        def task_info(task):
            return {'task_id':task,'app_id':'ap-retry','finished_at':0 if task==second['task_id']else 123,
                'status':'GENERIC_STATUS_SUCCESS'}
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            grant,restarting=service.claim(self.owners,self.config,invocation=first,state_root=directory,
                predecessor_inspector=self.inspect)
            self.assertFalse(restarting)
            self.assertEqual(self.owners[service.grant_key(self.config['source_contract'])],grant)
            # The new retry may have its own checkpoint now; no fresh child or
            # allowance reset is created when the same Modal input restarts.
            (Path(directory)/'runs'/service.core.TARGET).mkdir(parents=True)
            restored,again=service.claim(self.owners,self.config,invocation=second,state_root=directory,
                predecessor_inspector=self.inspect,inspect_task=task_info)
            self.assertTrue(again);self.assertEqual(restored,grant)
            for key,value in self.snapshot['owners'].items():self.assertEqual(self.owners[key],value)
            foreign={**second,'input_id':'in-foreign'}
            with self.assertRaisesRegex(RuntimeError,'another invocation'):
                service.claim(self.owners,self.config,invocation=foreign,state_root=directory,
                    predecessor_inspector=self.inspect,inspect_task=task_info)

    def test_absent_target_checked_again_after_atomic_claim(self):
        checks=[]
        def inspect(*args,**kwargs):
            checks.append(True)
            if len(checks)==2:raise RuntimeError('target must be absent')
        first={'input_id':'in-new-retry:0-0','function_call_id':'fc-new-retry','task_id':'ta-retry-first'}
        with self.assertRaisesRegex(RuntimeError,'target must be absent'):
            service.claim(self.owners,self.config,invocation=first,predecessor_inspector=inspect)
        self.assertEqual(len(checks),2)
        self.assertIn(service.FENCE,self.owners) # failed admission stays fenced


if __name__=='__main__':unittest.main()
