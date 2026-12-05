"""Fixed actual source needs, scripted receipts and zero provider/network."""
from copy import deepcopy
import json,socket
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,SkipTest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.agent_harness.modal_qwen import MODEL,MODEL_REVISION,VLLM_VERSION,PAYLOAD_HEADER
from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core,query_replay_generation as generation
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json

ROOT=Path(__file__).resolve().parents[4]
SOURCE=ROOT/'pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204'
SOURCE_MANIFEST=ROOT/'cache/cm4-prepared/aaaa19f21739d97f77e3511c-0e894fff2ea9/bundle/manifest.json'


class FakeProvider:
    """Clearly synthetic telemetry, never model output or legal decisions."""
    object_id='fu-1QPlhn7RNgezFIPcsmp2Mh'
    def __init__(self,plan,root=ROOT):self.plan=plan;self.tx=generation.transport(root);self.calls={};self.invalid=False
    def spawn(self,prompt,schema,max_tokens):
        body=json.loads(prompt.split(PAYLOAD_HEADER,1)[1]);key='fc-fixture-'+str(len(self.calls)+1)
        raw={'text':json.dumps({'retrieval_query':''if self.invalid else 'Notice and a fair opportunity to answer adverse evidence.'}),
            'input_tokens':self.tx._count_prompt(prompt),'output_tokens':21,'latency_seconds':0.1,
            'model':MODEL,'revision':MODEL_REVISION,'vllm_version':VLLM_VERSION,'gpu':'L40S',
            'finish_reason':'stop','structured_outputs_policy':self.plan['expected_structured_outputs_policy']}
        call=SimpleNamespace(object_id=key,raw=raw);self.calls[key]=call;return call
    def resolve(self,key):return self.calls[key]
    @staticmethod
    def wait(call,telemetry):return call.raw


def part():
    return {'contract':read_json(SOURCE/'source-contract.json'),'source_work':str(SOURCE/'restored/work'),
        'source_manifest_path':str(SOURCE_MANIFEST)}


class QueryReplayGenerationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        if not(SOURCE/'restored/work/native/session/events.sqlite3').is_file():raise SkipTest('Exact paid survey export required')
    def setUp(self):
        for name in ('connect','connect_ex'):
            p=patch.object(socket.socket,name,side_effect=AssertionError('No network/provider'));p.start();self.addCleanup(p.stop)
    def plan(self,work):return core.prepare(ROOT,{'code':{'fixture':'0'*64}},work,part())

    def test_all21_fixed_queries_and_replay_never_spawn_again_and_tamper_fails(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            plan=self.plan(d);provider=FakeProvider(plan)
            result=generation.run(ROOT,d,plan,lambda _:None,method=provider,resolve=provider.resolve,wait=provider.wait)
            self.assertEqual(len(result['generations']),21);self.assertEqual(len(provider.calls),21)
            self.assertEqual(result['usage']['physical_requests'],21)
            with patch.object(provider,'spawn',side_effect=AssertionError('Never resend complete calls')):
                again=generation.run(ROOT,d,plan,lambda _:None,method=provider,resolve=provider.resolve,wait=provider.wait)
            self.assertEqual(again,result)
            for kind in ('query','runtime','usage','latency','prompt','request'):
                changed=deepcopy(result['generations']);row=next(iter(changed.values()))
                if kind=='query':row['retrieval_query']='Changed query'
                elif kind=='runtime':row['raw']['model']='wrong'
                elif kind=='usage':row['raw']['input_tokens']+=1
                elif kind=='latency':row['raw']['latency_seconds']=None
                elif kind=='prompt':row['admission']['payload']['prompt']+='changed'
                else:row['admission']['request_id']='0'*64
                with self.subTest(kind=kind),self.assertRaises(Exception):generation.validate_complete(plan,changed)
            for kind in ('source','context','review_cap','baseline','duplicate_call','duplicate_request'):
                changed=deepcopy(plan);results=deepcopy(result['generations'])
                if kind=='source':changed['source_raw_text']+='tamper'
                elif kind=='context':changed['items'][0]['raw_context']['text']='Forged but plausible authority text.'
                elif kind=='review_cap':changed['review_cap']+=1
                elif kind=='baseline':changed['source_baseline']+=1
                else:
                    first,second=list(results.values())[:2]
                    second['call_id'if kind=='duplicate_call'else'request_id']=first['call_id'if kind=='duplicate_call'else'request_id']
                with self.subTest(kind=kind),self.assertRaises(Exception):generation.validate_complete(changed,results)

    def test_admission_without_saved_call_blocks_and_invalid_generation_is_charged_without_retry(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            plan=self.plan(d);provider=FakeProvider(plan)
            def crash(label):
                if label=='query_replay_generation_admitted':raise RuntimeError('fixture crash before call ID')
            with self.assertRaises(RuntimeError):generation.run(ROOT,d,plan,crash,method=provider,resolve=provider.resolve,wait=provider.wait)
            self.assertEqual(len(provider.calls),0)
            with self.assertRaises(HarnessError):generation.run(ROOT,d,plan,lambda _:None,method=provider,resolve=provider.resolve,wait=provider.wait)
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            plan=self.plan(d);provider=FakeProvider(plan);provider.invalid=True
            with self.assertRaises(HarnessError):generation.run(ROOT,d,plan,lambda _:None,method=provider,resolve=provider.resolve,wait=provider.wait)
            self.assertEqual(generation.usage(Path(d)/'query-generation')['physical_requests'],1)
            self.assertEqual(generation.usage(Path(d)/'query-generation')['invalid_calls'],1)
            with self.assertRaises(HarnessError):generation.run(ROOT,d,plan,lambda _:None,method=provider,resolve=provider.resolve,wait=provider.wait)
            self.assertEqual(len(provider.calls),1)

    def test_saved_submission_after_interruption_resolves_same_call(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            plan=self.plan(d);provider=FakeProvider(plan)
            def crash(label):
                if label=='query_replay_generation_submitted':raise RuntimeError('fixture after saved call')
            with self.assertRaises(RuntimeError):generation.run(ROOT,d,plan,crash,method=provider,resolve=provider.resolve,wait=provider.wait)
            first=next(iter(provider.calls))
            result=generation.run(ROOT,d,plan,lambda _:None,method=provider,resolve=provider.resolve,wait=provider.wait)
            self.assertEqual(len(provider.calls),21)
            self.assertIn(first,[r['call_id']for r in result['generations'].values()])
