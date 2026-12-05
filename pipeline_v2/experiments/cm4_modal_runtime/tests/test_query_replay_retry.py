"""Guarded retry tests backed by the captured failed replay's exact state."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from shutil import copytree
from tempfile import TemporaryDirectory
from unittest.mock import patch
import socket
import unittest

from pipeline_v2.deployments.modal_cm4_runtime import query_replay_retry_service as service
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare,handoff_operator,catalog_recovery

ROOT=Path(__file__).resolve().parents[4]
EVIDENCE=ROOT/'pipeline_v2/reviews/cm4_query_replay_checkpoint_20261204'
PROOF=EVIDENCE/'predecessor-proof.json'
STATE=EVIDENCE/'predecessor-state'


class Owners(dict):
    def put(self,key,value,skip_if_exists=False):
        if skip_if_exists and key in self:return False
        self[key]=deepcopy(value)
        return True


class QueryReplayRetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not PROOF.is_file() or not STATE.is_dir():
            raise unittest.SkipTest('Captured query replay predecessor evidence unavailable')
        cls.proof=read_json(PROOF)
        cls.contract=cls.proof['source_launch']['source_contract']
        cls.source_owners=deepcopy(cls.proof['owners'])

    def setUp(self):
        self.config=service.launch('a'*64,self.contract,self.proof)
        self.owners=Owners(self.source_owners)
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state_root=Path(self.tmp.name)
        (self.state_root/'runs').mkdir()
        copytree(STATE,self.state_root/'runs'/service.base.RUN)
        for method in ('connect','connect_ex'):
            guard=patch.object(socket.socket,method,side_effect=AssertionError('test attempted network access'))
            guard.start()
            self.addCleanup(guard.stop)

    def task_info(self,task_id,current=None):
        if task_id==service.OLD_TASK:
            return deepcopy(self.proof['task'])
        if task_id==current:
            return {'task_id':task_id,'app_id':self.proof['task']['app_id'],
                    'finished_at':0,'status':'GENERIC_STATUS_SUCCESS'}
        raise AssertionError('unexpected task lookup '+task_id)

    def inspect(self,config=None,owners=None,**kwargs):
        return service.inspect_predecessor(config or self.config,owners or self.owners,
            self.state_root,current_invocation=kwargs.pop('current_invocation',None),
            inspect_task=kwargs.pop('inspect_task',lambda task:self.task_info(task)),
            load_graph=kwargs.pop('load_graph',lambda:deepcopy(self.proof['graph'])),
            load_failure=kwargs.pop('load_failure',lambda:deepcopy(self.proof['failure'])),
            **kwargs)

    def invocation(self,task='ta-retry-first',call='fc-retry-first',input_id='in-retry:100-0'):
        return {'task_id':task,'function_call_id':call,'input_id':input_id}

    def inspection_adapter(self,config,owners,state_root,current_invocation=None):
        return self.inspect(config,owners,current_invocation=current_invocation)

    def test_captured_remote_state_matches_all_pinned_files_and_predecessor_is_zero_provider(self):
        result=self.inspect()
        self.assertEqual(result['status'],'VERIFIED_PREPROVIDER_CHECKPOINT_FAILURE')
        self.assertEqual(result['predecessor_calls'],0)
        self.assertFalse(result['allowance_reset'])
        self.assertEqual(result['retained_owner'],self.source_owners['global-cpu-owner'])

    def test_state_mutation_or_extra_file_blocks_retry(self):
        target=self.state_root/'runs'/service.base.RUN/'generations'/'00000000000000000001.json'
        original=target.read_bytes()
        target.write_bytes(original+b' ')
        with self.assertRaisesRegex(RuntimeError,'predecessor state changed'):
            self.inspect()
        target.write_bytes(original)
        (target.parent/'unexpected.json').write_text('{}',encoding='utf-8')
        with self.assertRaisesRegex(RuntimeError,'predecessor state changed'):
            self.inspect()

    def test_changed_owner_task_failure_graph_or_takeover_blocks_before_claim(self):
        bad=self.owners.copy()
        bad['global-cpu-owner']={'run_id':'foreign'}
        with self.assertRaisesRegex(RuntimeError,'predecessor owner/grant changed'):
            self.inspect(owners=Owners(bad))
        with self.assertRaisesRegex(RuntimeError,'old writer not positively terminal'):
            self.inspect(inspect_task=lambda task:{**self.proof['task'],'finished_at':0})
        with self.assertRaisesRegex(RuntimeError,'old terminal failure changed'):
            self.inspect(load_failure=lambda:{'type':'ValueError','message':'different'})
        graph=deepcopy(self.proof['graph'])
        graph[0]['children']=[{'call_id':'fc-provider'}]
        with self.assertRaisesRegex(RuntimeError,'old CPU graph changed'):
            self.inspect(load_graph=lambda:graph)
        self.owners[service.base.FENCE+':restart-after:'+service.OLD_TASK]={'task_id':'ta-late'}
        with self.assertRaisesRegex(RuntimeError,'unaccounted predecessor takeover'):
            self.inspect()

    def test_closed_launch_keeps_original_caps_and_rejects_mutation(self):
        self.assertEqual(service.validate_config(self.config,'a'*64,service.RUN),self.config)
        self.assertEqual(self.config['max_new_controller_calls'],1059)
        self.assertEqual(self.config['query_generation_calls'],21)
        self.assertEqual(self.config['combined_controller_cap'],1109)
        self.assertEqual(self.config['runtime_profile']['helper_allowance'],
                         self.proof['source_launch']['runtime_profile']['helper_allowance'])
        self.assertFalse(self.config['allowance_reset'])
        self.assertEqual(service.PROOF_SHA,'bfc33ff676785897ed3e8eac1ace8d8a2328299bbe9bdb3902d1c9b6539fe9b0')
        for field,value in (('max_new_controller_calls',1060),('query_generation_calls',22),
                ('combined_controller_cap',1110),('allowance_reset',True)):
            candidate=deepcopy(self.config);candidate[field]=value
            with self.subTest(field=field),self.assertRaises((RuntimeError,ValueError)):
                service.validate_config(candidate,'a'*64,service.RUN)
        candidate=deepcopy(self.config)
        candidate['predecessor_proof']['failure']['message']='rewritten failure'
        with self.assertRaises((RuntimeError,ValueError)):
            service.validate_config(candidate,'a'*64,service.RUN)

    def test_claim_once_same_input_restart_reuses_fence_and_preserves_old_owner_and_grants(self):
        first=self.invocation()
        task_lookup=lambda task:self.task_info(task,current=first['task_id'])
        grant,restarting=service.claim(self.owners,self.config,'a'*24,invocation=first,
            inspect_task=task_lookup,state_root=self.state_root,
            predecessor_inspector=self.inspection_adapter)
        self.assertFalse(restarting)
        self.assertEqual(self.owners['global-cpu-owner'],self.source_owners['global-cpu-owner'])
        self.assertEqual(self.owners[service.base.FENCE],self.source_owners[service.base.FENCE])
        self.assertEqual(self.owners[service.base.core.OLD_GRANT],
                         self.source_owners[service.base.core.OLD_GRANT])
        self.assertFalse(grant['value']['allowance_reset'])
        self.assertEqual(grant['value']['combined_controller_cap'],1109)

        second=self.invocation(task='ta-retry-second')
        def lookup(task):
            if task==first['task_id']:
                return {'task_id':task,'app_id':self.proof['task']['app_id'],'finished_at':123,
                        'status':'GENERIC_STATUS_SUCCESS'}
            return self.task_info(task,current=second['task_id'])
        restored,again=service.claim(self.owners,self.config,'a'*24,invocation=second,
            inspect_task=lookup,state_root=self.state_root,
            predecessor_inspector=self.inspection_adapter)
        self.assertTrue(again)
        self.assertEqual(restored,grant)
        repeated,again=service.claim(self.owners,self.config,'a'*24,invocation=second,
            inspect_task=lookup,state_root=self.state_root,
            predecessor_inspector=self.inspection_adapter)
        self.assertTrue(again)
        self.assertEqual(repeated,grant)
        foreign=self.invocation(task='ta-foreign',call='fc-new',input_id='in-new-request:1-0')
        with self.assertRaisesRegex(RuntimeError,'another invocation'):
            service.claim(self.owners,self.config,'a'*24,invocation=foreign,
                inspect_task=lambda task:self.task_info(task,current=foreign['task_id']),
                state_root=self.state_root,predecessor_inspector=self.inspection_adapter)
        self.assertEqual(self.owners['global-cpu-owner'],self.source_owners['global-cpu-owner'])

    def test_wrong_bundle_or_existing_retry_target_is_refused(self):
        invocation=self.invocation()
        with self.assertRaisesRegex(RuntimeError,'retry bundle binding differs'):
            service.claim(self.owners,self.config,'b'*24,invocation=invocation,
                state_root=self.state_root,predecessor_inspector=self.inspection_adapter)
        new_target=self.state_root/'runs'/service.RUN
        new_target.mkdir(parents=True)
        with self.assertRaisesRegex(RuntimeError,'new retry target already exists'):
            service.claim(self.owners,self.config,'a'*24,invocation=invocation,
                inspect_task=lambda task:self.task_info(task,current=invocation['task_id']),
                state_root=self.state_root,predecessor_inspector=self.inspection_adapter)
        self.assertNotIn(service.FENCE,self.owners)

    def test_failure_keeps_old_owner_success_releases_only_matching_owner_and_keeps_old_grants(self):
        invocation=self.invocation()
        grant,_=service.claim(self.owners,self.config,'a'*24,invocation=invocation,
            inspect_task=lambda task:self.task_info(task,current=invocation['task_id']),
            state_root=self.state_root,predecessor_inspector=self.inspection_adapter)
        failed={'status':'failure','error':{'type':'ValueError'},
            'unknown_cost':{'input_tokens':False,'output_tokens':False}}
        self.assertFalse(service.finish(self.owners,self.config,grant,failed))
        owner=self.source_owners['global-cpu-owner']
        self.assertEqual(self.owners['global-cpu-owner'],owner)
        self.assertNotIn('independent-case-terminal:'+service.RUN,self.owners)
        for key in (service.base.FENCE,service.base.core.OLD_GRANT,
                    'independent-experiment:source-attribution-retrieval-query-token-budget-v2:'
                    '053591.txt:3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989'):
            self.assertEqual(self.owners[key],self.source_owners[key])

        complete={'status':'partial','error':None,
            'unknown_cost':{'input_tokens':False,'output_tokens':False},'terminal_review':{'sha256':'c'*64}}
        self.assertTrue(service.finish(self.owners,self.config,grant,complete))
        self.assertIsNone(self.owners.get('global-cpu-owner'))
        later={'run_id':'later-run','nonce':'later'}
        self.owners['global-cpu-owner']=later
        self.assertTrue(service.finish(self.owners,self.config,grant,complete))
        self.assertEqual(self.owners['global-cpu-owner'],later)
        self.assertEqual(self.owners[service.base.FENCE],self.source_owners[service.base.FENCE])
        self.assertEqual(self.owners[service.base.core.OLD_GRANT],
                         self.source_owners[service.base.core.OLD_GRANT])

    def package_and_plan(self):
        folder=Path(self.tmp.name)/'package'
        (folder/'bundle').mkdir(parents=True)
        for name in ('manifest.json','base-manifest.json','overlay.tar','archive-reference.json'):
            (folder/'bundle'/name).write_text('{}',encoding='utf-8')
        manifest_sha=handoff_operator.digest(folder/'bundle/manifest.json')
        config=service.launch(manifest_sha,self.contract,self.proof)
        (folder/'launch.json').write_text(__import__('json').dumps(config),encoding='utf-8')
        request=handoff_prepare._default_request()
        request.update(stage=service.STAGE,run_id=service.RUN)
        metadata={'execution_target':{},'source_fingerprint':'f'*64}
        manifest={'remaining_budgets':{'embedding':{'max_requests':0},'reranker':{'max_requests':0}}}
        plan=handoff_prepare._plan(folder,request,metadata,manifest,config)
        return folder,config,plan

    def test_host_plan_launch_and_read_only_preflight_preserve_retry_limits(self):
        folder,config,plan=self.package_and_plan()
        self.assertEqual(plan['provider_request_caps'],{'controller':1080,'embedding':46,'reranker':24})
        self.assertEqual(plan['model_calls_authorized'],1150)
        self.assertEqual(plan['target_run_id'],service.RUN)
        self.assertEqual(handoff_prepare._validate_launch(service.STAGE,config,
            plan['manifest_sha256'],service.RUN),
            'pipeline_v2/deployments/modal_cm4_runtime/query_replay_retry_service.py')
        observed=[]
        original=service.inspect_predecessor
        def inspect(config_arg,owners_arg,state_root=None,current_invocation=None,**kwargs):
            observed.append((state_root,current_invocation,kwargs.get('load_state')))
            return original(config_arg,owners_arg,state_root,current_invocation,
                inspect_task=lambda task:self.proof['task'],
                load_graph=lambda:deepcopy(self.proof['graph']),
                load_failure=lambda:deepcopy(self.proof['failure']),**kwargs)
        with patch.object(service,'inspect_predecessor',side_effect=inspect):
            handoff_operator._preflight(self.owners,plan,folder)
        self.assertEqual(observed,[(None,'metadata-only',None)])
        self.assertNotIn(service.FENCE,self.owners)

    def test_remote_ready_reads_and_rejects_changed_predecessor_state(self):
        folder,config,plan=self.package_and_plan()
        source_generation=ROOT/'pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204/source-checkpoint/generations'

        class Volume:
            def __init__(self):self.corrupt=False
            def iterdir(self,prefix,recursive=False):
                if prefix=='runs/'+catalog_recovery.SOURCE_RUN+'/generations':
                    return [SimpleNamespace(path=prefix+'/'+f'{catalog_recovery.SOURCE_ORDINAL:020d}.json',type='FILE')]
                if prefix=='runs/'+service.base.RUN+'/' and recursive:
                    rows=[]
                    for path in sorted((self_state).rglob('*')):
                        if path.is_file():
                            rows.append(SimpleNamespace(path=prefix+path.relative_to(self_state).as_posix(),type='FILE'))
                    return rows
                if prefix=='runs/'+service.RUN:raise FileNotFoundError(prefix)
                return []
            def read_file(self,path):
                source_prefix='runs/'+catalog_recovery.SOURCE_RUN+'/generations/'
                if path.startswith(source_prefix):
                    name=path.removeprefix(source_prefix)
                    return [(source_generation/name).read_bytes()]
                prefix='runs/'+service.base.RUN+'/'
                if path.startswith(prefix):
                    data=(self_state/path.removeprefix(prefix)).read_bytes()
                    if self.corrupt and path.endswith('00000000000000000001.json'):data+=b' '
                    return [data]
                raise FileNotFoundError(path)

        self_state=self.state_root/'runs'/service.base.RUN
        volume=Volume()
        modal=SimpleNamespace(
            Dict=SimpleNamespace(from_name=lambda *a,**k:self.owners),
            Volume=SimpleNamespace(from_name=lambda *a,**k:volume),
            exception=SimpleNamespace(NotFoundError=FileNotFoundError))
        stats=SimpleNamespace(backlog=0,num_running_inputs=0,num_total_runners=0)
        function=SimpleNamespace(get_current_stats=lambda:stats)
        original=service.inspect_predecessor
        def inspect(config_arg,owners_arg,state_root=None,current_invocation=None,**kwargs):
            return original(config_arg,owners_arg,state_root,current_invocation,
                inspect_task=lambda task:self.proof['task'],
                load_graph=lambda:deepcopy(self.proof['graph']),
                load_failure=lambda:deepcopy(self.proof['failure']),**kwargs)
        with patch.object(service,'inspect_predecessor',side_effect=inspect):
            handoff_operator._remote_ready(modal,plan,folder,function)
            volume.corrupt=True
            with self.assertRaisesRegex(RuntimeError,'predecessor state changed'):
                handoff_operator._remote_ready(modal,plan,folder,function)


if __name__=='__main__':unittest.main()
