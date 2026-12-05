"""Pre-execution successor gates; no Modal/provider calls or owner reset."""
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase,main

from pipeline_v2.deployments.modal_cm4_runtime import matched_retry_service as retry
from pipeline_v2.experiments.cm4_modal_runtime.effects import encoded
from pipeline_v2.deployments.modal_cm4_runtime.fresh_case_service import GRANT_KEY as FRESH


class Owners:
    def __init__(self,value):self.values=deepcopy(value)
    def get(self,key):return deepcopy(self.values.get(key))
    def put(self,key,value,skip_if_exists=False):
        if skip_if_exists and key in self.values:return False
        self.values[key]=deepcopy(value);return True


def fixture():
    config=retry.launch('a'*64);old=retry.base.launch(retry.OLD_MANIFEST)
    grant={'version':retry.base.VERSION,'run_id':retry.base.RUN,'manifest_sha256':retry.OLD_MANIFEST,
           'owner':deepcopy(retry.OLD_OWNER),'source_run_id':retry.base.SOURCE_RUN,
           'source_bundle_sha256':retry.base.SOURCE_BUNDLE_SHA,'controller_requests':0,
           'helper_allowance':old['runtime_profile']['helper_allowance'],
           'worker_restart':{'version':retry.worker_restart.VERSION,'function_call_id':retry.OLD_CALL,
                             'input_id':'in-original:1-1','initial_task_id':'ta-old',
                             'config_sha256':sha256(encoded(old)).hexdigest()}}
    owners=Owners({'global-cpu-owner':retry.OLD_OWNER,retry.base.GRANT_KEY:grant,'historic-fence':{'keep':True}})
    state={'paths':[retry.FAILURE_RELATIVE],'failure':{
        'error_type':'ValueError','message':"'/tmp/cm4-runtime-runs/"+retry.base.RUN+
        "/root/pipeline_v2/__init__.py' is not in the subpath of 'G:\\Git\\coliee-case-retrieval'",
        'correctness_checkpoint_written':False,'last_acknowledged_checkpoint':None,
        'resubmission_authorized':False,'cpu_usage':None}}
    graph=[{'call_id':retry.OLD_CALL,'input_id':'in-original','task_id':'ta-old','status':'FAILURE','children':[]}]
    def task(task_id):return {'task_id':task_id,'app_id':'ap-pinned','finished_at':1 if task_id!='ta-current' else 0,
                             'status':'GENERIC_STATUS_FAILURE' if task_id!='ta-current' else 'GENERIC_STATUS_UNSPECIFIED'}
    def inspect(config,owners,state_root=None,current_invocation=None):
        return retry.inspect_predecessor(config,owners,current_invocation=current_invocation,
                inspect_task=task,load_state=lambda:deepcopy(state),load_graph=lambda:deepcopy(graph),target_absent=lambda:True)
    return config,owners,state,graph,task,inspect


class MatchedRetryTests(TestCase):
    def test_predecessor_is_read_only_and_exactly_pinned(self):
        config,owners,_,_,_,inspect=fixture();before=deepcopy(owners.values)
        result=inspect(config,owners)
        self.assertEqual(result['status'],'VERIFIED_PREPROVIDER_RELOCATION_FAILURE')
        self.assertEqual(owners.values,before);self.assertEqual(result['old_provider_calls'],0)

    def test_nonterminal_graph_children_provider_state_and_mutations_reject(self):
        for mutation in ('owner','grant','fresh','extra_state','checkpoint','error','children','running','wrongcall'):
            with self.subTest(mutation=mutation):
                config,owners,state,graph,task,inspect=fixture()
                if mutation=='owner':owners.values['global-cpu-owner']['nonce']='another'
                elif mutation=='grant':owners.values[retry.base.GRANT_KEY]['controller_requests']=1
                elif mutation=='fresh':owners.values[FRESH]={'admitted':True}
                elif mutation=='extra_state':state['paths'].append('work/helper-rpc/calls/admission.json')
                elif mutation=='checkpoint':state['failure']['last_acknowledged_checkpoint']={'ordinal':1}
                elif mutation=='error':state['failure']['message']='some unrelated ValueError'
                elif mutation=='children':graph[0]['children']=[{'provider':'uncertain'}]
                elif mutation=='wrongcall':graph[0]['call_id']='fc-other'
                else:
                    def running(task_id):return {**task(task_id),'finished_at':0}
                    with self.assertRaises(RuntimeError):
                        retry.inspect_predecessor(config,owners,inspect_task=running,
                          load_state=lambda:state,load_graph=lambda:graph,target_absent=lambda:True)
                    continue
                with self.assertRaises(RuntimeError):inspect(config,owners)

    def test_one_new_fence_retains_old_owner_grant_and_scope(self):
        config,owners,_,_,task,inspect=fixture();before=deepcopy(owners.values)
        identity={'input_id':'in-successor','function_call_id':'fc-successor','task_id':'ta-current'}
        grant,restarting=retry.claim(owners,config,'a'*24,invocation=identity,inspect_task=task,predecessor_inspector=inspect)
        self.assertFalse(restarting);self.assertEqual(set(owners.values)-set(before),{retry.GRANT_KEY})
        self.assertTrue(all(owners.values[key]==value for key,value in before.items()))
        self.assertEqual(grant['value']['controller_requests'],0)
        self.assertFalse(grant['value']['allowance_reset'])
        self.assertEqual(grant['value']['owner'],retry.OLD_OWNER)
        with self.assertRaisesRegex(RuntimeError,'another invocation'):
            retry.claim(owners,config,'a'*24,invocation={**identity,'function_call_id':'fc-replay'},
                        inspect_task=task,predecessor_inspector=inspect)

    def test_target_scope_and_config_are_not_free_parameters(self):
        config,owners,state,graph,task,_=fixture()
        with self.assertRaises(RuntimeError):
            retry.inspect_predecessor(config,owners,inspect_task=task,load_state=lambda:state,
                                      load_graph=lambda:graph,target_absent=lambda:False)
        for field,value in [('target_run_id','arbitrary'),('max_new_controller_calls',1),('allowance_reset',True),
                            ('predecessor',{})]:
            with self.subTest(field=field),self.assertRaises((ValueError,RuntimeError)):
                retry.validate_config({**config,field:value},'a'*64,retry.RUN)

    def test_same_input_restart_keeps_single_fence_and_predecessor(self):
        config,owners,_,_,_,inspect=fixture()
        def task(task_id):return {'task_id':task_id,'app_id':'ap-pinned',
                                 'finished_at':0 if task_id=='ta-current' else 1,
                                 'status':'GENERIC_STATUS_UNSPECIFIED' if task_id=='ta-current' else 'GENERIC_STATUS_FAILURE'}
        identity={'input_id':'in-successor:1-1','function_call_id':'fc-successor','task_id':'ta-first'}
        first,_=retry.claim(owners,config,'a'*24,invocation=identity,inspect_task=task,predecessor_inspector=inspect)
        second,restarting=retry.claim(owners,config,'a'*24,
             invocation={**identity,'input_id':'in-successor:2-2','task_id':'ta-current'},
             inspect_task=task,predecessor_inspector=inspect)
        self.assertTrue(restarting);self.assertEqual(first,second)
        self.assertEqual(owners.get('global-cpu-owner'),retry.OLD_OWNER)

    def test_predecessor_changes_after_claim_block_without_clearing_fence(self):
        config,owners,_,_,task,inspect=fixture();calls=[]
        def changing(*args,**kwargs):
            calls.append(True)
            if len(calls)==2:raise RuntimeError('Predecessor changed after admission')
            return inspect(*args,**kwargs)
        with self.assertRaisesRegex(RuntimeError,'changed after admission'):
            retry.claim(owners,config,'a'*24,
                        invocation={'input_id':'in-successor','function_call_id':'fc-successor','task_id':'ta-current'},
                        inspect_task=task,predecessor_inspector=changing)
        self.assertIsNotNone(owners.get(retry.GRANT_KEY))
        self.assertEqual(owners.get('global-cpu-owner'),retry.OLD_OWNER)


if __name__=='__main__':main()
