"""Local contract tests; no Modal, tokenizer, GPU or provider calls."""
import copy
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from .core import *
from .cli import inspect_valid,run
from . import cli

def fixture():
    text='candidate case passage';h='a'*64;span=[0,len(text)]
    passage={'case_id':'000001.txt','case_rank':1,'source_hash':h,'span_bytes':span,
             'open_ref':{'case_id':'000001.txt','source_hash':h},'hit_ref':digest(['000001.txt',h,span]),
             'text_sha256':sha256(text.encode()).hexdigest()}
    query='source search query'
    r={'id':'q1','query':query,'documents':[text],'passages':[passage],'prepared_binding':'b'*64,
       'query_case':'053591.txt','need':{'source_query_text':query,'source_query_sha256':sha256(query.encode()).hexdigest(),
          'a_sources':[{'case_id':'053591.txt'}]},'baseline_scores':[0.5],'baseline_top10':[passage['hit_ref']]}
    r['request_sha256']=request_hash(r)
    p={'version':'cm4-reranker-compare-v1','source_run_id':RUN_ID,'requests':[r]};p['binding']=digest(p)
    return p

def resign(p):
    for r in p['requests']:r['request_sha256']=request_hash(r)
    p['binding']=digest({k:v for k,v in p.items() if k!='binding'})

class Contracts(unittest.TestCase):
    def test_fixture(self):self.assertEqual(len(validate_input(fixture(),expected_counts=False)),1)
    def test_real_counts_required(self):
        with self.assertRaises(ValueError):validate_input(fixture())
    def test_corruption(self):
        p=fixture();p['requests'][0]['documents'][0]='changed'
        with self.assertRaises(ValueError):validate_input(p,expected_counts=False)
    def test_foreign_open_ref(self):
        p=fixture();p['requests'][0]['passages'][0]['open_ref']['case_id']='wrong.txt';resign(p)
        with self.assertRaises(ValueError):validate_input(p,expected_counts=False)
    def test_query_hash(self):
        p=fixture();p['requests'][0]['need']['source_query_sha256']='0'*64;resign(p)
        with self.assertRaises(ValueError):validate_input(p,expected_counts=False)
    def test_nonfinite(self):
        for x in (float('nan'),float('inf'),-0.1,1.1,True):
            with self.assertRaises(ValueError):validate_scores([x],1)
    def test_count(self):
        with self.assertRaises(ValueError):validate_scores([],1)
    def test_tie_break(self):
        r=fixture()['requests'][0];r['documents']*=2;r['passages'].append({**r['passages'][0],'case_rank':2})
        self.assertEqual(ranked(r,[0.5,0.5]),[0,1])
    def test_exclusive_write(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'receipt.json';write(p,{'first':True})
            with self.assertRaises(FileExistsError):write(p,{})
            self.assertEqual(read(p),{'first':True})
    def test_wire_json(self):
        self.assertEqual(json.loads(json.dumps({'scores':[0.5]})),{'scores':[0.5]})
    def test_receipt_contract(self):
        p=fixture();r=p['requests'][0]
        v={'model':MODEL,'revision':REVISION,'batch_size':1,'max_tokens':8192,'dtype':'bfloat16',
           'request_sha256':r['request_sha256'],'input_binding':p['binding'],'operation':'score',
           'status':'success','gpu':'NVIDIA L4','pair_tokens':[10],'scores':[0.5],'worker_pins':worker_pins()}
        validate_receipt(v,r,'4b',p['binding'])
        for k,value in [('revision','wrong'),('request_sha256','wrong'),('batch_size',8),('gpu','T4'),('scores',[])]:
            broken={**v,k:value}
            with self.assertRaises(ValueError):validate_receipt(broken,r,'4b',p['binding'])
    def test_unknown_arm(self):
        with self.assertRaises(ValueError):validate_receipt({},fixture()['requests'][0],'garbage','x')

class Transport(unittest.TestCase):
    def setup_payload(self):
        p=fixture();base=p['requests'][0];p['requests']=[]
        for n in range(22):
            r=copy.deepcopy(base);r['id']=f'q{n:02d}';r['request_sha256']=request_hash(r);p['requests'].append(r)
        resign(p);return p

    def harness(self,payload,fail_at=None):
        calls=[];failed=[False];results={}
        class Call:
            def __init__(self,value):
                self.object_id=f'fc-{len(calls):03d}';self.value=value;results[self.object_id]=self
            def get(self,timeout):
                if fail_at==self.object_id and not failed[0]:
                    failed[0]=True;raise TimeoutError('unknown transport')
                return json.dumps(self.value)
        class Method:
            def __init__(self,name):self.name=name;self.object_id='fu-'+name
            def hydrate(self):return self
            def spawn(self,*args):
                calls.append(self.name)
                if self.name=='TokenInspector':
                    requests,binding=args;lengths={r['id']:[10] for r in requests}
                    order=sorted(requests,key=lambda r:r['id'])
                    v={'status':'success','operation':'inspect','model':MODEL,'revision':REVISION,
                       'input_binding':binding,'pair_tokens':lengths,'smoke_ids':[order[10]['id'],order[21]['id']],
                       'worker_pins':worker_pins()}
                else:
                    r,binding=args;base=self.name=='Parity06B'
                    v={'status':'success','operation':'score','model':BASE_MODEL if base else MODEL,
                       'revision':BASE_REVISION if base else REVISION,'batch_size':8 if base else 1,
                       'max_tokens':8192,'dtype':'bfloat16','request_sha256':r['request_sha256'],
                       'input_binding':binding,'gpu':'NVIDIA L4','pair_tokens':[10],'scores':[0.5],
                       'worker_pins':worker_pins()}
                return Call(v)
        class Remote:
            def __init__(self,name):self.inspect=Method(name);self.score=Method(name)
        def lookup(app,name,environment_name):return lambda:Remote(name)
        return calls,results,lookup

    def test_full_campaign_cap_and_no_resend(self):
        p=self.setup_payload();calls,results,lookup=self.harness(p)
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'out';campaign=Path(t)/'campaign'
            canonical=Path(cli.__file__).resolve().parents[3]/'cache/cm4-reranker-compare-20261206-campaign'
            # Mock resolve only on campaign path, leaving directory operations local.
            original=Path.resolve
            def resolve(path,*args,**kwargs):
                return canonical if path==campaign else original(path,*args,**kwargs)
            with patch.object(cli,'validate_input',return_value=p['requests']),patch.object(cli,'target'),\
                 patch('modal.Cls.from_name',side_effect=lookup),patch.object(Path,'resolve',resolve):
                run(p,out,campaign)
                self.assertEqual(len(calls),25);self.assertEqual(calls.count('Parity06B'),2)
                self.assertEqual(calls.count('Replay4B'),22)
                with self.assertRaises(FileExistsError):run(p,Path(t)/'different-out',campaign)
                self.assertEqual(len(calls),25)

    def test_unknown_call_collect_only(self):
        p=self.setup_payload();calls,results,lookup=self.harness(p,'fc-002')
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'out';campaign=Path(t)/'campaign'
            canonical=Path(cli.__file__).resolve().parents[3]/'cache/cm4-reranker-compare-20261206-campaign'
            original=Path.resolve
            def resolve(path,*args,**kwargs):return canonical if path==campaign else original(path,*args,**kwargs)
            with patch.object(cli,'validate_input',return_value=p['requests']),patch.object(cli,'target'),\
                 patch('modal.Cls.from_name',side_effect=lookup),patch.object(Path,'resolve',resolve):
                with self.assertRaises(TimeoutError):run(p,out,campaign)
                self.assertEqual(len(calls),2)
                self.assertTrue((out/'baseline-01-error.json').exists())
                with patch('modal.FunctionCall.from_id',side_effect=lambda key:results[key]):cli.collect(p,out)
                self.assertEqual(len(calls),2)
                self.assertTrue((out/'baseline-01-receipt.json').exists())

if __name__=='__main__':unittest.main()
