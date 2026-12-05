"""New-purpose wave/cache/recovery uses deterministic providers only."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
import socket

from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.compute.core import freeze,action_binding
from pipeline_v2.experiments.cm4_modal_runtime.cloud_wave import CloudWaveRunner,CheckpointJournal,HelperCapacityError
from pipeline_v2.experiments.cm4_modal_runtime.retrieval_policy import QUERY_SOURCE_POLICY,REASON_SOURCE_POLICY
from pipeline_v2.experiments.context_manager_v2.tests import test_retrieval_query_contract as contract_fixtures
from . import test_reason_source_wave as providers


class RetrievalQueryWaveTests(TestCase):
    def setUp(self):
        for name in ('connect','connect_ex'):
            p=patch.object(socket.socket,name,side_effect=AssertionError('No provider/network'))
            p.start();self.addCleanup(p.stop)

    def plan(self,equal=False):
        raw,c=contract_fixtures.RetrievalQueryContractTests().context()
        c['source_gate'].pop('g2');c['survey']['completion']='closure'
        row=c['source_gate']['g1']
        if equal:row['retrieval_query']=row['requested_args']['retrieval_query']=row['proposition']['text']
        with patch('pipeline_v2.experiments.cm4_modal_runtime.compute.core.survey_policy.permit',return_value={'decision_fingerprint':'x'}):
            plan=freeze(c,'000001.txt',raw,{'embedding':{},'reranker':{}},
                token_budget=lambda text:{'accepted':True,'input_tokens':3},retrieval_policy=QUERY_SOURCE_POLICY)
        plan['runtime']={'limits':{'embedding':{'max_requests':2,'max_input_tokens':100},
            'reranker':{'max_requests':1,'max_reserved_tokens':3000000}},'reranker_function_id':'offline'}
        return raw,c,plan

    def runner(self,tmp,raw,plan,embed,rank):
        model_query=plan['items'][0]['action']['args']['_m6_need']['retrieval_query']
        class Session:
            def prepare_lexical(this,text,*args):return {'channels':{'case_bm25':[],'passage_bm25':[]}}
            def search_with_attested_query_vector(this,text,*args,**kwargs):
                case='000002.txt' if text==model_query else '000003.txt';digest=sha256(raw).hexdigest()
                lead={'case_id':case,'rank':1,'score':1.,'source_hash':digest,'span_bytes':[0,len(raw)],
                    'open_ref':{'case_id':case,'source_hash':digest,'passage_ids':['p'+case]}}
                return {'query_case':'000001.txt','query_sha256':sha256(text.encode()).hexdigest(),'request_id':case,
                    'channels':{'case_bm25':[],'passage_bm25':[lead],'dense_passage':[]}}
        journal=CheckpointJournal(Path(tmp)/'journal',plan['runtime']['limits'],lambda reason:None)
        return CloudWaveRunner(tmp,plan,Session(),lambda case:raw,None,embed,rank,
            journal=journal,checkpoint=lambda reason:None,wait=lambda call,receipt:call)

    def test_query_only_hit_publication_source_rerank_cache_and_zero_charge_reuse(self):
        raw,c,plan=self.plan();embed=providers.Provider();rank=providers.Provider(True)
        with TemporaryDirectory()as tmp:
            runner=self.runner(tmp,raw,plan,embed,rank);runner.run()
            value=storage.read(runner.cache.path(plan['items'][0]['item_id']))
            self.assertEqual(set(value['candidates']),{'000002.txt','000003.txt'})
            self.assertEqual(set(value['observation']['dual_retrieval']['branches']),{'source','retrieval_query'})
            self.assertEqual(rank.payloads[0]['query'],plan['items'][0]['query'])
            self.runner(tmp,raw,plan,embed,rank).run()
            self.assertEqual((len(embed.payloads),len(rank.payloads)),(2,1))
            action=plan['items'][0]['action']
            with patch('pipeline_v2.experiments.cm4_modal_runtime.compute.cache.survey_policy.permit',
                       return_value={'decision_fingerprint':plan['items'][0]['decision_fingerprint']}):
                result=runner.cache.lookup(action,c,lambda case:raw)
                self.assertEqual(set(result.candidates),{'000002.txt','000003.txt'})
                bad=deepcopy(c);bad['source_gate']['g1']['retrieval_query']='Other query'
                bad['source_gate']['g1']['requested_args']['retrieval_query']='Other query'
                with self.assertRaises(HarnessError):runner.cache.lookup(action,bad,lambda case:raw)

    def test_equal_query_single_physical_branch_and_old_policy_cannot_reinterpret_plan(self):
        raw,c,plan=self.plan(equal=True);self.assertEqual(list(plan['items'][0]['branches']),['source'])
        embed=providers.Provider();rank=providers.Provider(True)
        with TemporaryDirectory()as tmp:self.runner(tmp,raw,plan,embed,rank).run()
        self.assertEqual(len(embed.payloads),1)
        raw,c,plan=self.plan();plan['retrieval_policy']=REASON_SOURCE_POLICY
        with TemporaryDirectory()as tmp:
            with self.assertRaises(HarnessError):self.runner(tmp,raw,plan,providers.Provider(),providers.Provider(True)).run()

    def test_capacity_before_rpc_and_same_call_recovery_after_branch_failure(self):
        raw,c,plan=self.plan();plan['runtime']['limits']['embedding']['max_requests']=1
        embed=providers.Provider();rank=providers.Provider(True)
        with TemporaryDirectory()as tmp:
            with self.assertRaises(HelperCapacityError):self.runner(tmp,raw,plan,embed,rank).run()
        self.assertEqual(len(embed.payloads),0)
        raw,c,plan=self.plan();embed=providers.Provider();rank=providers.Provider(True)
        with TemporaryDirectory()as tmp:
            runner=self.runner(tmp,raw,plan,embed,rank);original=runner.session.search_with_attested_query_vector
            once=[True]
            def fail(*args,**kwargs):
                if once[0]:once[0]=False;raise RuntimeError('Scripted branch failure')
                return original(*args,**kwargs)
            runner.session.search_with_attested_query_vector=fail
            with self.assertRaises(RuntimeError):runner.run()
            calls=len(embed.payloads)
            self.runner(tmp,raw,plan,embed,rank).run()
            self.assertEqual(len(embed.payloads),calls)
            self.assertEqual(len(rank.payloads),1)

    def test_new_need_and_action_binding_change_with_query_even_same_source(self):
        raw,c,plan=self.plan();before=plan['items'][0]
        c['source_gate']['g1']['retrieval_query']='A changed model query'
        c['source_gate']['g1']['requested_args']['retrieval_query']='A changed model query'
        with patch('pipeline_v2.experiments.cm4_modal_runtime.compute.core.survey_policy.permit',return_value={}):
            after=freeze(c,'000001.txt',raw,plan['bindings'],token_budget=lambda text:{'accepted':True,'input_tokens':3},
                         retrieval_policy=QUERY_SOURCE_POLICY)['items'][0]
        self.assertNotEqual(before['item_id'],after['item_id'])
        self.assertNotEqual(before['action']['args']['_m6_need']['source_need_id'],after['action']['args']['_m6_need']['source_need_id'])
        self.assertNotEqual(action_binding(before['action']),action_binding(after['action']))


if __name__=='__main__':main()
