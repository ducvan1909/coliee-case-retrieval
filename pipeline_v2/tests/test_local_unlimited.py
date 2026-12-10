"""Explicit local budgets do not change finite cloud defaults or recovery fences."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import Budget, UnlimitedBudget, HarnessError, TransportError, fingerprint
from pipeline_v2.m6_hybrid import EmbeddingBudget, UnlimitedEmbeddingBudget, EmbeddingJournal
from pipeline_v2.m6 import AdaptiveConfig, UnlimitedAdaptiveConfig
from pipeline_v2.configuration.controller_api import validate_api
from pipeline_v2.experiments.cm4_modal_runtime.cloud_wave import CheckpointJournal
from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport

ROOT=Path(__file__).resolve().parents[2]

class LocalUnlimitedTests(unittest.TestCase):
    def test_unlimited_boundary_keeps_unknown_and_per_request_guards(self):
        from pipeline_v2.experiments.cm4_modal_runtime.controller_budget import _usage_reason
        usage={'requests':10000,'actions':10000,'charged_input_tokens':100000000,
               'charged_output_tokens':1000000}
        state=SimpleNamespace(in_flight=None,active_action=None,receipts={},requests={},usage=lambda:usage)
        budget=UnlimitedBudget(None,None,None,8500,1024)
        self.assertIsNone(_usage_reason(state,budget,next_input=8500,next_output=1024,provider_usage=True))
        self.assertEqual(_usage_reason(state,budget,next_input=8501,next_output=1024,provider_usage=True),'controller_payload_cap')
        usage['unknown_receipts']=1
        self.assertEqual(_usage_reason(state,budget,next_input=1,next_output=1,provider_usage=True),'controller_usage_unknown')

    def test_finite_types_stay_strict(self):
        with self.assertRaises(HarnessError): Budget(None,None,None,8500,1024)
        with self.assertRaises(HarnessError): EmbeddingBudget(None,None)
        with self.assertRaises(HarnessError): AdaptiveConfig(no_progress_actions=None)
        self.assertIsNone(UnlimitedBudget(None,None,None,8500,1024).max_requests)
        self.assertIsNone(UnlimitedAdaptiveConfig(no_progress_actions=None).no_progress_actions)
        with self.assertRaises(HarnessError): UnlimitedBudget(None,None,None,None,1024)

    def test_helpers_unlimited_preserve_usage_and_no_resend(self):
        limits={'embedding':{'max_requests':None,'max_input_tokens':None,'max_logical_items':None}}
        with TemporaryDirectory(dir=ROOT/'cache') as tmp:
            with self.assertRaises(HarnessError): RPCJournal(tmp,limits)
            journal=CheckpointJournal(tmp,limits,lambda reason:None,allow_unlimited=True)
            requests=[]
            for i in range(4):
                key=fingerprint(['helper',i])
                requests.append((key,{'text':str(i)},{'input_tokens':448,'logical_items':1}))
            journal.preflight('embedding',requests)
            for key,payload,reservation in requests:
                journal.submit(key,'embedding',payload,reservation,lambda body:SimpleNamespace(object_id='fc-fake'))
            self.assertEqual(len(journal.admissions()),4)
            self.assertEqual(sum(r['reservation']['input_tokens'] for r in journal.admissions()),1792)
            # A crash after admission but before call ID remains unknown even without caps.
            key='f'*64
            with self.assertRaises(RuntimeError):
                journal.submit(key,'embedding',{},requests[0][2],lambda body:(_ for _ in ()).throw(RuntimeError()))
            with self.assertRaises(HarnessError):
                journal.submit(key,'embedding',{},requests[0][2],lambda body:self.fail('resend'))

    def test_embedding_remaining_unlimited_keeps_reservations(self):
        with TemporaryDirectory(dir=ROOT/'cache') as tmp:
            journal=EmbeddingJournal(tmp,ROOT,UnlimitedEmbeddingBudget(None,None))
            for i in range(3):
                journal.start_operation(f'{i:064x}',str(i),'024310.txt',50)
                journal.reserve(f'{i+1:064x}',448)
            self.assertEqual(journal.remaining(),{'requests':None,'input_tokens':None})
            self.assertEqual(sum(r['reserved_input_tokens'] for r in journal.events() if r['kind']=='embedding_admitted'),1344)

    def test_api_no_usd_limit_is_explicit_and_still_no_duplicate(self):
        profile=json.loads((ROOT/'pipeline_v2/configs/models/controller-qwen38-openrouter.json').read_text())
        profile['transport']['max_cost_usd']=None
        with self.assertRaises(ValueError):validate_api(profile['transport'])
        payload=b'{"max_output_tokens":1024,"evidence":"query case"}'
        schema={'type':'object','properties':{'action':{'type':'string'}},'required':['action'],'additionalProperties':False}
        with TemporaryDirectory(dir=ROOT/'cache') as tmp, patch.dict(os.environ,{'OPENROUTER_API_KEY':'offline-only'}):
            t=OpenRouterQwenTransport(ROOT/profile['tokenizer_dir'],model_profile=profile,directory=tmp,allow_unlimited=True)
            spec=t.freeze_request(payload,schema)
            calls=[]
            def post(*args,**kwargs):
                calls.append(kwargs['json'])
                return SimpleNamespace(status_code=200,text=json.dumps({'id':'gen-offline','model':'qwen/qwen3.8-27b','provider':'Chutes',
                    'usage':{'prompt_tokens':spec['input_tokens'],'completion_tokens':4,'cost':50},
                    'choices':[{'finish_reason':'stop','message':{'content':'{"action":"finish"}'}}]}))
            t.session=SimpleNamespace(post=post)
            for i in range(2):t.send_frozen(payload,f'{i:064x}',schema,spec)
            self.assertNotIn('max_price',calls[0]['provider'])
            self.assertEqual(t.cost_summary()['known_cost_usd'],'100')
            self.assertEqual(len(calls),2)
            with self.assertRaises(TransportError):t.send_frozen(payload,'0'*64,schema,spec)
            self.assertEqual(len(calls),2)

if __name__=='__main__':unittest.main()
