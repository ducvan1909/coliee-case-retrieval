"""Local contract tests; no Modal, tokenizer, GPU or provider calls."""
import copy
import tempfile
import subprocess
import sys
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
        validate_receipt(v,r,p['binding'])
        for k,value in [('revision','wrong'),('request_sha256','wrong'),('batch_size',8),('gpu','T4'),('scores',[])]:
            broken={**v,k:value}
            with self.assertRaises(ValueError):validate_receipt(broken,r,p['binding'])
    def test_wire_no_labels_or_scores(self):
        wire=wire_request(fixture()['requests'][0])
        validate_wire(wire)
        self.assertEqual(set(wire),{'id','query','documents','request_sha256','wire_sha256'})
        self.assertNotIn('baseline_scores',wire)
    def test_conflicting_labels(self):
        from .evaluation import comparison
        p=fixture()
        with patch('pipeline_v2.experiments.cm4_reranker_compare_8b.evaluation.validate_input',return_value=p['requests']):
            key=digest(['q1',p['requests'][0]['passages'][0]['hit_ref']])
            with self.assertRaises(ValueError):comparison(p,{'q1':[.5]},{'q1':[.5]},[],{key:True},{key:False})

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
                if fail_at==self.object_id and not failed[0]:failed[0]=True;raise TimeoutError('unknown transport')
                return json.dumps(self.value)
        class Method:
            def __init__(self,name):self.name=name;self.object_id='fu-'+name
            def hydrate(self):return self
            def spawn(self,*args):
                calls.append(self.name)
                if self.name=='TokenInspector':
                    requests,binding=args
                    for r in requests:validate_wire(r)
                    order=sorted(requests,key=lambda r:r['id'])
                    v={'status':'success','operation':'inspect','model':MODEL,'revision':REVISION,'input_binding':binding,'pair_tokens':{r['id']:[10] for r in requests},'smoke_ids':[order[10]['id'],order[21]['id']],'worker_pins':worker_pins()}
                else:
                    r,binding=args;validate_wire(r)
                    v={'status':'success','operation':'score','model':MODEL,'revision':REVISION,'batch_size':1,'max_tokens':8192,'dtype':'bfloat16','request_sha256':r['request_sha256'],'input_binding':binding,'gpu':'NVIDIA L4','pair_tokens':[10],'scores':[.5],'worker_pins':worker_pins()}
                return Call(v)
        class Remote:
            def __init__(self,name):self.inspect=Method(name);self.score=Method(name)
        return calls,results,lambda app,name,environment_name:lambda:Remote(name)
    def test_full23_campaign_and_no_resend(self):
        p=self.setup_payload();calls,results,lookup=self.harness(p)
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'out';campaign=Path(t)/'campaign';bm=Path(t)/'baseline.json';write(bm,{'binding':'old'})
            with patch.object(cli,'validate_input',return_value=p['requests']),patch.object(cli,'target'),patch.object(cli,'canonical_campaign',return_value=campaign),patch('modal.Cls.from_name',side_effect=lookup),patch('pipeline_v2.experiments.cm4_reranker_compare_8b.baseline.load_baseline',return_value=({}, {}, {'binding':'old'})):
                run(p,out,campaign,Path(t),Path(t),bm)
                self.assertEqual(len(calls),23);self.assertEqual(calls.count('Replay8B'),22)
                with self.assertRaises(FileExistsError):run(p,Path(t)/'different',campaign,Path(t),Path(t),bm)
                self.assertEqual(len(calls),23)
    def test_unknown_collect_samecall_no_spawn(self):
        p=self.setup_payload();calls,results,lookup=self.harness(p,'fc-002')
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'out';campaign=Path(t)/'campaign';bm=Path(t)/'baseline.json';write(bm,{'binding':'old'})
            with patch.object(cli,'validate_input',return_value=p['requests']),patch.object(cli,'target'),patch.object(cli,'canonical_campaign',return_value=campaign),patch('modal.Cls.from_name',side_effect=lookup),patch('pipeline_v2.experiments.cm4_reranker_compare_8b.baseline.load_baseline',return_value=({}, {}, {'binding':'old'})):
                with self.assertRaises(TimeoutError):run(p,out,campaign,Path(t),Path(t),bm)
                self.assertEqual(len(calls),2)
                with patch('modal.FunctionCall.from_id',side_effect=lambda key:results[key]):cli.collect(p,out,bm)
                self.assertEqual(len(calls),2);self.assertTrue((out/'8b-01-receipt.json').exists())

class Deployment(unittest.TestCase):
    def test_narrow_image_layout(self):
        with tempfile.TemporaryDirectory() as directory:
            package=Path(directory)/'pipeline_v2/experiments/cm4_reranker_compare_8b';package.mkdir(parents=True)
            for name in ('core.py','modal_app.py'):(package/name).write_bytes(Path(__file__).with_name(name).read_bytes())
            script="import sys,importlib;sys.path.insert(0,sys.argv[1]);m=importlib.import_module('pipeline_v2.experiments.cm4_reranker_compare_8b.modal_app');assert m.APP_NAME=='coliee-cm4-reranker-compare-8b-20261206'"
            result=subprocess.run([sys.executable,'-I','-B','-c',script,directory],cwd=directory,capture_output=True,text=True,timeout=30)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_module_metadata(self):
        from modal.cli.import_refs import parse_import_ref,import_app_from_ref
        module='pipeline_v2.experiments.cm4_reranker_compare_8b.modal_app'
        app=import_app_from_ref(parse_import_ref(module,use_module_mode=True))
        self.assertEqual(len(app.registered_functions),2)
        self.assertEqual({f.info.module_name for f in app.registered_functions.values()},{module})

if __name__=='__main__':unittest.main()
