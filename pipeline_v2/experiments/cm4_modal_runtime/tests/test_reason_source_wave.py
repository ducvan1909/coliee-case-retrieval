"""Protocol-only dual-wave tests; deterministic providers, zero network/model calls."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_modal_runtime.compute.core import freeze
from pipeline_v2.experiments.cm4_modal_runtime.cloud_wave import CloudWaveRunner, CheckpointJournal, HelperCapacityError
from pipeline_v2.experiments.cm4_modal_runtime.retrieval_policy import REASON_SOURCE_POLICY, branches, verify_accepted_reasons

class Provider:
    def __init__(self,rank=False):self.calls={};self.rank=rank;self.payloads=[]
    def submit(self,payload):
        self.payloads.append(deepcopy(payload));ident='fc-'+str(len(self.payloads))
        self.calls[ident]={'scores':[.8]*len(payload['documents']),'input_tokens':9,'remote_elapsed_seconds':.1} if self.rank else {'vectors':[[1]],'input_tokens':3,'remote_elapsed_seconds':.1}
        return SimpleNamespace(object_id=ident)
    def resolve(self,ident):return self.calls[ident]
    def validate(self,raw,payload):pass

class ReasonWaveTests(unittest.TestCase):
    def context(self,equal=False):
        raw=b'Canonical legal source.';reason=raw.decode() if equal else 'Existing model reason'
        row={'bound_mode':True,'status':'approved','source_hash':sha256(raw).hexdigest(),'source_ref':'refA',
             'paragraph_handle':'pA','paragraph':{'paragraph_handle':'pA'},
             'proposition':{'span_bytes':[0,len(raw)],'source_ref':'refA','text':raw.decode()},
             'reason':reason,'requested_args':{'reason':reason},'decision_revision':1,'a_supports':[]}
        return raw,{'source_gate':{'gateA':row},'survey':{'completion':'closureA'}}
    def plan(self,context,raw):
        with patch('pipeline_v2.experiments.cm4_modal_runtime.compute.core.survey_policy.permit',return_value={'decision_fingerprint':'x'}):
            plan=freeze(context,'000001.txt',raw,{'embedding':{},'reranker':{}},
                        token_budget=lambda text:{'accepted':True,'input_tokens':3},retrieval_policy=REASON_SOURCE_POLICY)
        plan['runtime']={'limits':{'embedding':{'max_requests':2,'max_input_tokens':100},
            'reranker':{'max_requests':1,'max_reserved_tokens':3000000}},'reranker_function_id':'offline'}
        return plan
    def session(self,raw,embedding):
        class Session:
            def prepare_lexical(this,text,*args):return {'channels':{'case_bm25':[],'passage_bm25':[]}}
            def search_with_attested_query_vector(this,text,*args,**kwargs):
                case='000002.txt' if text=='Existing model reason' else '000003.txt'
                digest=sha256(raw).hexdigest();lead={'case_id':case,'rank':1,'score':1.,'source_hash':digest,
                    'span_bytes':[0,len(raw)],'open_ref':{'case_id':case,'source_hash':digest,'passage_ids':['p'+case]}}
                return {'query_case':'000001.txt','query_sha256':sha256(text.encode()).hexdigest(),'request_id':case,'channels':{'case_bm25':[],
                    'passage_bm25':[lead],'dense_passage':[]}}
        return Session()
    def run_wave(self,temp,plan,raw,embed,rank,journal=None):
        journal=journal or CheckpointJournal(Path(temp)/'journal',plan['runtime']['limits'],lambda why:None)
        runner=CloudWaveRunner(temp,plan,self.session(raw,embed),lambda case:raw,None,embed,rank,
            journal=journal,checkpoint=lambda why:None,wait=lambda call,receipt:call)
        runner.run();return runner
    def test_dual_union_source_rerank_and_repeat_zero_new_calls(self):
        raw,context=self.context();plan=self.plan(context,raw);embed=Provider();rank=Provider(True)
        with TemporaryDirectory() as tmp:
            runner=self.run_wave(tmp,plan,raw,embed,rank)
            from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
            result=storage.read(runner.cache.path(plan['items'][0]['item_id']))
            self.assertEqual(set(result['candidates']),{'000002.txt','000003.txt'})
            self.assertEqual(set(result['observation']['dual_retrieval']['branches']),{'reason','source'})
            self.assertEqual(rank.payloads[0]['query'],raw.decode())
            self.run_wave(tmp,plan,raw,embed,rank)
            self.assertEqual((len(embed.payloads),len(rank.payloads)),(2,1))
    def test_equal_query_one_branch_one_call(self):
        raw,context=self.context(equal=True);plan=self.plan(context,raw)
        self.assertEqual(list(plan['items'][0]['branches']),['source'])
        embed=Provider();rank=Provider(True)
        with TemporaryDirectory() as tmp:self.run_wave(tmp,plan,raw,embed,rank)
        self.assertEqual(len(embed.payloads),1)
    def test_whole_burst_cap_before_any_rpc(self):
        raw,context=self.context();plan=self.plan(context,raw);plan['runtime']['limits']['embedding']['max_requests']=1
        embed=Provider();rank=Provider(True)
        with TemporaryDirectory() as tmp:
            with self.assertRaises(HelperCapacityError):self.run_wave(tmp,plan,raw,embed,rank)
        self.assertFalse(embed.payloads)
    def test_strict_reason_provenance_and_durable_origin(self):
        raw,c=self.context();row=c['source_gate']['gateA']
        events=[{'kind':'action_started','action_id':'a','action':{'action':'assess_source_need','args':{'assessment':deepcopy(row)}}},
                {'kind':'action_result','action_id':'a','status':'success','cm_context':deepcopy(c)}]
        verify_accepted_reasons(c,events)
        c['source_gate']['gateA']['reason']='tampered';c['source_gate']['gateA']['requested_args']['reason']='tampered'
        with self.assertRaises(HarnessError):verify_accepted_reasons(c,events)
        with self.assertRaises(HarnessError):branches({'reason':'x'},raw.decode(),REASON_SOURCE_POLICY)
    def test_resume_after_one_branch_dense_failure_reuses_embeddings(self):
        raw,c=self.context();plan=self.plan(c,raw);embed=Provider();rank=Provider(True)
        with TemporaryDirectory() as tmp:
            journal=CheckpointJournal(Path(tmp)/'journal',plan['runtime']['limits'],lambda why:None)
            runner=CloudWaveRunner(tmp,plan,self.session(raw,embed),lambda case:raw,None,embed,rank,
                journal=journal,checkpoint=lambda why:None,wait=lambda call,receipt:call)
            original=runner.session.search_with_attested_query_vector
            def fail_source(text,*a,**kw):
                if text==raw.decode():raise RuntimeError('fixture partial dense failure')
                return original(text,*a,**kw)
            runner.session.search_with_attested_query_vector=fail_source
            with self.assertRaises(RuntimeError):runner.run()
            self.assertEqual(len(embed.payloads),2)
            self.run_wave(tmp,plan,raw,embed,rank,journal)
            self.assertEqual((len(embed.payloads),len(rank.payloads)),(2,1))

    def test_unknown_second_branch_is_never_resent(self):
        raw,c=self.context();plan=self.plan(c,raw);embed=Provider();rank=Provider(True)
        original=embed.submit
        def uncertain(payload):
            if payload['texts']==[raw.decode()]:raise RuntimeError('fixture unknown spawn')
            return original(payload)
        embed.submit=uncertain
        with TemporaryDirectory() as tmp:
            journal=CheckpointJournal(Path(tmp)/'journal',plan['runtime']['limits'],lambda why:None)
            with self.assertRaises(RuntimeError):self.run_wave(tmp,plan,raw,embed,rank,journal)
            with self.assertRaisesRegex(HarnessError,'unknown admission'):
                self.run_wave(tmp,plan,raw,embed,rank,journal)
            self.assertEqual(len(embed.payloads),1)
            self.assertEqual(len(journal.admissions()),2)

    def test_cached_native_source_action_revalidates_dual_reason(self):
        raw,c=self.context();plan=self.plan(c,raw);embed=Provider();rank=Provider(True)
        item=plan['items'][0]
        with TemporaryDirectory() as tmp:
            runner=self.run_wave(tmp,plan,raw,embed,rank)
            action=deepcopy(item['action'])
            for key in ('retrieval_policy','reason_query','reason_provenance','retrieval_branches'):
                action['args']['_m6_need'].pop(key)
            with patch('pipeline_v2.experiments.cm4_modal_runtime.compute.cache.survey_policy.permit',
                       return_value={'decision_fingerprint':item['decision_fingerprint']}):
                result=runner.cache.lookup(action,c,lambda case:raw,plan['bindings'])
                self.assertEqual(set(result.candidates),{'000002.txt','000003.txt'})
                c['source_gate']['gateA']['reason']='changed'
                c['source_gate']['gateA']['requested_args']['reason']='changed'
                with self.assertRaisesRegex(HarnessError,'reason or branch binding'):
                    runner.cache.lookup(action,c,lambda case:raw,plan['bindings'])

    def test_mutated_branch_query_rejected_before_any_call(self):
        raw,c=self.context();plan=self.plan(c,raw)
        plan['items'][0]['branches']['reason']['query']='tampered'
        embed=Provider();rank=Provider(True)
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(HarnessError,'branch binding'):
                self.run_wave(tmp,plan,raw,embed,rank)
        self.assertFalse(embed.payloads)

    def test_downstream_capacity_checked_before_paid_embeddings(self):
        for field,value in [('max_requests',0),('max_reserved_tokens',1)]:
            with self.subTest(field=field):
                raw,c=self.context();plan=self.plan(c,raw)
                plan['runtime']['limits']['reranker'][field]=value
                embed=Provider();rank=Provider(True)
                with TemporaryDirectory() as tmp:
                    with self.assertRaises(HelperCapacityError):self.run_wave(tmp,plan,raw,embed,rank)
                self.assertFalse(embed.payloads)

if __name__=='__main__':unittest.main()
