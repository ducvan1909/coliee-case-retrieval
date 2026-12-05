"""Offline four-arm mechanics and same-call generation, with real source bytes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import socket
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from pipeline_v2.agent_harness import modal_qwen as mq
from pipeline_v2.full_search.hybrid import RRF_K
from pipeline_v2.experiments.cm4_modal_runtime import query_attribution_compare as q
from pipeline_v2.experiments.cm4_modal_runtime import evaluation
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,read_json
from pipeline_v2.experiments.cm4_modal_runtime.cloud_wave import CheckpointJournal
from pipeline_v2.deployments.modal_cm4_runtime import query_compare_service as service
from .test_resume_service import MemoryOwners

ROOT=Path(__file__).resolve().parents[4]


class QueryComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=(ROOT/'data/task1_train_files_2026/cases'/q.QUERY).read_bytes()
        trace=ROOT/'pipeline_v2/reviews/cm4_053591_independent_deep_20261203/trace.jsonl'
        if not trace.exists():raise unittest.SkipTest('Saved discovery trace unavailable')
        assert sha256(trace.read_bytes()).hexdigest()=='336fab43e75880c632685d4baf1dbab79cb37bc5c6237d816b9c614797839e22'
        final=None
        with trace.open(encoding='utf-8')as stream:
            for line in stream:
                row=json.loads(line)
                if row.get('event')=='run_finished':final=row['result']
        cls.context=deepcopy(final['context'])
        # Test-only reconstruction of unused permits; never persisted as historical state.
        for row in cls.context['source_gate'].values():
            if row.get('status')=='searched':row['status']='approved'
        cls.items=q.fixed_items(cls.context,cls.raw)
        cls.transport=mq.ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',remote_factory=lambda:None)

    def setUp(self):
        for name in ('connect','connect_ex'):
            p=patch.object(socket.socket,name,side_effect=AssertionError('No network'))
            p.start();self.addCleanup(p.stop)

    def plan(self):
        items=deepcopy(self.items)
        for item in items:
            item['generation_packet'],item['generation_spec']=q.generation_packet(item,self.transport)
        return {'version':q.VERSION,'evaluation_design':'supplemented_variants_not_controlled',
                'items':items,'bindings':{'embedding':{},'reranker':{'function_id':'rank'}},
                'execution_target':{'function_ids':{'controller':'controller'}},'limits':deepcopy(q.LIMITS)}

    def test_real_source_manual_attribution_and_no_effect_control(self):
        self.assertEqual([r['anchor']['span_bytes']for r in self.items],[list(s)for s in q.SPANS])
        self.assertEqual([r['attribution_changes_text']for r in self.items],[True,True,True,False])
        for item in self.items:
            support=item['manual_attribution'];a,b=support['span_bytes']
            self.assertEqual(support['text'],self.raw[a:b].decode())
            self.assertEqual(support['source_hash'],sha256(self.raw).hexdigest())
            self.assertEqual(support['selection_origin'],'manual_experiment_fixture')
            if item['attribution_changes_text']:self.assertIn(support['text'],item['attributed_source'])

    def generator(self,directory,plan,*,text='The specific supplied legal rule, preserving its conditions.'):
        responses={};calls=[]
        def spawn(prompt,schema,cap):
            calls.append((prompt,schema,cap));ident='fc-'+str(len(calls))
            responses[ident]={'text':json.dumps({'retrieval_query':text}),'input_tokens':self.transport._count_prompt(prompt),
                'output_tokens':30,'latency_seconds':.1,'model':mq.MODEL,'revision':mq.MODEL_REVISION,
                'vllm_version':mq.VLLM_VERSION,'gpu':'NVIDIA L40S','finish_reason':'stop'}
            return SimpleNamespace(object_id=ident)
        generator=q.QueryGenerator(ROOT,directory,plan,lambda _:None,
            method=SimpleNamespace(spawn=spawn),resolve=responses.__getitem__,wait=lambda raw,receipt:raw)
        return generator,calls,responses

    def test_generation_receipt_exact_token_parity_and_repeat_no_new_call(self):
        plan=self.plan()
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            generator,calls,_=self.generator(directory,plan)
            first=generator.generate(plan['items'][0]);second=generator.generate(plan['items'][0])
            self.assertEqual(first,second);self.assertEqual(len(calls),1)
            self.assertEqual(first['origin'],'fixed_input_experiment_generation')
            usage=generator.usage();self.assertEqual(usage['physical_requests'],1)
            self.assertGreater(usage['known_input_tokens'],0);self.assertEqual(usage['known_output_tokens'],30)

    def test_unknown_generation_admission_cannot_spawn_again(self):
        plan=self.plan()
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            generator,calls,_=self.generator(directory,plan);first=generator.generate(plan['items'][0])
            folder=Path(directory)/first['request_id'];(folder/'submission.json').unlink()
            with self.assertRaisesRegex(HarnessError,'Unknown generation'):generator.generate(plan['items'][0])
            self.assertEqual(len(calls),1)

    def test_invalid_empty_query_is_accounted_and_not_retried(self):
        plan=self.plan()
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            generator,calls,_=self.generator(directory,plan,text='')
            with self.assertRaisesRegex(HarnessError,'unresolved'):generator.generate(plan['items'][0])
            self.assertEqual(generator.usage()['physical_requests'],1)
            self.assertEqual(generator.usage()['known_output_tokens'],30)
            with self.assertRaises(HarnessError):generator.generate(plan['items'][0])
            self.assertEqual(len(calls),1)

    def test_arm_inputs_are_independent_and_equal_text_has_single_vote(self):
        item=deepcopy(self.items[0]);generation={'retrieval_query':item['source']}
        inputs=q.arm_inputs(item,generation)
        self.assertEqual(inputs['A']['model_text'],inputs['B']['model_text'])
        self.assertEqual(inputs['C']['model_text'],inputs['D']['model_text'])
        candidate='B.txt';body=b'Actual supplied evidence.';h=sha256(body).hexdigest()
        lead={'case_id':candidate,'rank':1,'source_hash':h,'span_bytes':[0,len(body)],
              'open_ref':{'case_id':candidate,'source_hash':h,'passage_ids':['p1']}}
        texts={v for row in inputs.values()for v in(row['model_text'],row['source'])}
        hybrids={text:{'query_case':q.QUERY,'hits':[{'case_id':candidate,'score':1.,'channels':{'passage_bm25':lead}}]}
                 for text in texts}
        arms=q.prepare_arms(item,generation,hybrids,lambda case:self.raw if case==q.QUERY else body,None)
        self.assertEqual(len(arms['C']['branch_records']),1)
        self.assertEqual(arms['A']['query'],item['source']);self.assertEqual(arms['B']['query'],item['attributed_source'])
        self.assertEqual(arms['C']['case_scores'][candidate],1/(RRF_K+1))

    def test_service_new_once_scope_preserves_old_owner_and_numeric_types(self):
        config=service.launch('a'*64);owners=MemoryOwners({'old-grant':{'keep':True}})
        first=service.claim(owners,config,'a'*24)
        self.assertEqual(first['value']['controller_requests'],4)
        self.assertEqual(owners.get('old-grant'),{'keep':True})
        with self.assertRaises(RuntimeError):service.claim(owners,config,'a'*24)
        bad=deepcopy(config);bad['max_new_controller_calls']=4.0
        with self.assertRaises(ValueError):service.validate_config(bad,'a'*64,service.RUN)
        bad=deepcopy(config);bad['runtime_profile']['helper_allowance']['embedding']['max_requests']+=1
        with self.assertRaises(ValueError):service.validate_config(bad,'a'*64,service.RUN)

    def test_full_four_arm_same_call_replay_source_rerank_and_evaluation(self):
        from .test_reason_source_wave import Provider
        plan=self.plan();body=b'Supplied candidate passage for a mechanical fixture.'
        digest_body=sha256(body).hexdigest();seen=[]
        class Session:
            def prepare_lexical(inner,text,case,limit):return {}
            def search_with_attested_query_vector(inner,text,case,attestation,*,limit,prepared):
                seen.append(text);candidate='B.txt'if text.startswith('Court')else'C.txt'
                lead={'case_id':candidate,'rank':1,'score':1.,'source_hash':digest_body,
                      'span_bytes':[0,len(body)],'open_ref':{'case_id':candidate,'source_hash':digest_body,'passage_ids':['p1']}}
                return {'query_case':case,'query_sha256':sha256(text.encode()).hexdigest(),'request_id':fingerprint(text),
                        'channels':{'case_bm25':[],'passage_bm25':[lead],'dense_passage':[]}}
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            root=Path(directory);generator,calls,_=self.generator(root/'generation',plan)
            embed,rank=Provider(),Provider(True)
            journal=CheckpointJournal(root/'rpc',plan['limits'],lambda _:None)
            with patch.object(mq.ModalQwenTransport,'_wait_for_result',side_effect=lambda raw,receipt,**kw:raw):
                result=q.execute_plan(plan,root,Session(),lambda case:self.raw if case==q.QUERY else body,
                    None,embed,rank,journal,generator,lambda _:None)
                again=q.execute_plan(plan,root,Session(),lambda case:self.raw if case==q.QUERY else body,
                    None,embed,rank,journal,generator,lambda _:None)
            self.assertEqual(result,again);self.assertEqual(len(calls),4)
            self.assertEqual(len(seen),len(embed.payloads));self.assertLessEqual(len(embed.payloads),16)
            self.assertEqual(len(rank.payloads),7) # no-effect control shares one exact source query.
            self.assertEqual(result['controller_usage']['physical_requests'],4)
            for row in result['queries']:
                for name,arm in row['arms'].items():
                    self.assertEqual(arm['dual_retrieval']['rerank_pool'][:50],arm['dual_retrieval']['rerank_pool'])
                    self.assertLessEqual(len(arm['hits']),10)
            report=evaluation.evaluate_query_compare(result,{'B.txt'})
            self.assertEqual(report['kind'],'supplemented_variants_diagnostic_not_controlled')
            self.assertFalse(report['causal_attribution_allowed'])
            self.assertIsNone(report['final_selected_count'])
            self.assertTrue(report['manual_supports_are_not_historical_model_selections'])
            bad=deepcopy(result);bad['queries'][0]['arm_inputs']['C']['model_text']='transplanted'
            with self.assertRaises(ValueError):evaluation.evaluate_query_compare(bad,{'B.txt'})

    def test_recomputed_plan_items_reject_non_source_text_even_with_new_seal(self):
        plan=self.plan();survey={'context':self.context,'accepted_prefix_sha256':'a'*64}
        plan.update(code={},generation_limits=deepcopy(q.GENERATION),pool_limit=50,review_limit=10,
            source_hash=sha256(self.raw).hexdigest(),source_prefix_sha256='a'*64,survey_sha256=fingerprint(survey))
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            root=Path(directory);q.storage.write(root/'survey.json',survey);q.storage.write(root/'plan.json',plan)
            q.storage.write(root/'plan-seal.json',{'sha256':q.digest(root/'plan.json')})
            with patch.object(q.matched,'_validate_execution_target',return_value={}):
                self.assertEqual(q._load_plan(ROOT,root,{'code':{}}),plan)
                forged=deepcopy(plan);forged['items'][0]['source']='non-source injected query'
                for name in ('plan.json','plan.json.sha256','plan-seal.json','plan-seal.json.sha256'):
                    (root/name).unlink()
                q.storage.write(root/'plan.json',forged)
                q.storage.write(root/'plan-seal.json',{'sha256':q.digest(root/'plan.json')})
                with self.assertRaisesRegex(HarnessError,'Fixed source'):q._load_plan(ROOT,root,{'code':{}})

    def test_cached_terminal_result_must_keep_its_seal(self):
        plan=self.plan()
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            root=Path(directory);result={'plan_sha256':fingerprint(plan),'status':'complete'}
            q.storage.write(root/'result.json',result)
            changed={**result,'status':'tampered'}
            (root/'result.json').write_text(json.dumps(changed),encoding='utf-8')
            with self.assertRaisesRegex(HarnessError,'seal'):
                q.execute_plan(plan,root,None,None,None,None,None,None,None,None)

    def test_long_query_uses_source_embedding_token_cap_not_240_characters(self):
        plan=self.plan();query='word '*415
        self.assertGreater(len(query),240)
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            generator,calls,_=self.generator(directory,plan,text=query)
            generated=generator.generate(plan['items'][0])
            self.assertEqual(generated['retrieval_query'],query)
            self.assertEqual(q.source_gate.embedding_query_budget(query)['input_tokens'],448)
            self.assertEqual(len(calls),1)
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            generator,calls,_=self.generator(directory,plan,text='word '*416)
            with self.assertRaisesRegex(HarnessError,'embedding input cap'):generator.generate(plan['items'][0])
            self.assertEqual(len(calls),1)
            self.assertEqual(generator.usage()['invalid_calls'],1)


if __name__=='__main__':unittest.main()
