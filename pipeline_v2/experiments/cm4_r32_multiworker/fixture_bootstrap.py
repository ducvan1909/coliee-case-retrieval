"""Synthetic data services for the real LIVE factory; HTTP is a fixture leaf."""
from contextlib import contextmanager, ExitStack
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import os
import sys


def dump(path, value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes((json.dumps(value,ensure_ascii=False,sort_keys=True)+'\n').encode())


@contextmanager
def build(root, directory, plan, session, observation):
    from unittest.mock import patch
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import native_factory
    from pipeline_v2.agent_harness.contracts import ToolResult, fingerprint
    from pipeline_v2.tests.test_m6_adaptive import Tools, source
    import requests
    root=Path(root);directory=Path(directory)
    info=json.loads((root/'FIXTURE_ASSETS.json').read_bytes())
    profile=json.loads((root/'pipeline_v2/configs/m3_full.json').read_bytes())
    class Lexical:
        def __init__(self, root):
            self.binding={'manifest.json':info['snapshot']['full_manifest_sha256']}
            self.index_binding={'manifest.json':info['snapshot']['sparse_manifest_sha256']}
            self.manifest={'profile':profile,'embedding_fingerprint':info['snapshot']['embedding_fingerprint'],'collection':info['snapshot']['collection']}
        def close(self): pass
    class Sources:
        def __init__(self,*args,**kwargs): pass
        def close(self): pass
    class QueryTools(Tools):
        def __init__(self,_sources,_lexical,case,**kwargs):
            self.root=root;self.case=case;self.reads=[]
            raw=(root/'data/task1_train_files_2026/cases'/case).read_text(encoding='utf-8')
            self.a=source(case,raw)
            self.b=source(info['candidates'][case][0],(root/'data/task1_train_files_2026/cases'/info['candidates'][case][0]).read_text())
            self.rows={name:source(name,(root/'data/task1_train_files_2026/cases'/name).read_text()) for name in [case,*info['candidates'][case]]}
            self.query_paragraphs=({'handle':'p000001','span_bytes':list(self.a.span_bytes)},)
            self.fingerprint=fingerprint(['r32b3b-fixture-tools',case,{k:v.source_hash for k,v in self.rows.items()}])
        def verify_source(self,case,digest): return case in self.rows and self.rows[case].source_hash==digest
        def open_source(self,args):
            row=self.rows[args['case_id']];return ToolResult({'case_id':row.case_id},(row,),(row.case_id,))
    class Hybrid:
        def __init__(self,*args,**kwargs): self.fingerprint='fixture-no-retrieval'
        def close(self): pass
        def usage(self): return {'model_requests':0}
        def remaining(self): return {'requests':100,'input_tokens':10**9}
        def search(self,*args,**kwargs): raise AssertionError('Fixture forbids retrieval')
    original=native_factory.durable_api_transport
    def transport_factory(*args,**kwargs):
        transport=original(*args,**kwargs)
        class HTTP(requests.adapters.BaseAdapter):
            def close(self): pass
            def send(self,request,**kwargs):
                body=json.loads(request.body)
                from pipeline_v2.agent_harness.modal_qwen import PAYLOAD_HEADER
                payload=json.loads(body['messages'][0]['content'].rsplit(PAYLOAD_HEADER,1)[-1])
                from pipeline_v2.experiments.context_manager_v2.cli import choose
                schema=body['response_format']['json_schema']['schema']
                names={b['properties']['action']['const'] for b in schema['anyOf']}
                name='open_candidate_passages' if 'open_candidate_passages' in names else 'return_to_candidates'
                action=choose({'payload':payload,'manifest':{'schema':schema}},name,reason='Synthetic Review fixture.')
                record={'request_id':transport.receipts[-1]['request_id'],'raw_http_sha256':sha256(request.body).hexdigest(),'pid':os.getpid()}
                log=directory/'HTTP_FIXTURE.jsonl';log.parent.mkdir(parents=True,exist_ok=True)
                with log.open('a',encoding='utf-8') as f:
                    f.write(json.dumps(record)+'\n');f.flush();os.fsync(f.fileno())
                fault=json.loads((directory/'HTTP_FAULT.json').read_bytes()) if (directory/'HTTP_FAULT.json').exists() else {}
                if fault.get('mode')=='timeout': raise requests.Timeout('fixture timeout after HTTP')
                response=requests.Response();response.status_code=200
                response._content=json.dumps({'id':'fixture-'+record['request_id'],'model':transport.api['model'],'provider':transport.api['provider'],'usage':{'prompt_tokens':100,'completion_tokens':10,'cost':0.00001},'choices':[{'finish_reason':'stop','message':{'content':json.dumps(action)}}]}).encode()
                return response
        transport._fixture_http_adapter=HTTP()
        return transport
    def offline(event,args):
        if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):
            raise RuntimeError('Fixture network forbidden: '+event)
    sys.addaudithook(offline)
    with ExitStack() as stack:
        for name,value in (('SparseSession',Lexical),('SourceToolsSession',Sources),('MapFirstQueryTools',QueryTools),('HybridSearch',Hybrid)):
            stack.enter_context(patch.object(native_factory.live,name,value))
        stack.enter_context(patch.object(native_factory,'durable_api_transport',transport_factory))
        stack.enter_context(patch.dict(os.environ,{'OPENROUTER_API_KEY':'offline-fixture-placeholder'}))
        with native_factory.build(root,directory,plan,session,observation) as result:
            yield result


def seed(request):
    root=Path(request['runtime_root']);adapter=Path(request['adapter_root'])
    for name,digest in request['code'].items():
        if sha256((root/name).read_bytes()).hexdigest()!=digest: raise ValueError('Fixture source drift')
    sys.path.insert(0,str(root))
    import pipeline_v2.experiments
    pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import core
    from pipeline_v2.experiments.context_manager_v2.cli import choose
    from pipeline_v2.experiments.context_manager_v2.tests.test_retrieval_query_contract import RetrievalQueryContractTests
    from pipeline_v2.agent_harness.ledger import Ledger,RunState
    from pipeline_v2.agent_harness.contracts import fingerprint
    directory=Path(request['directory']);directory.mkdir(parents=True)
    plan=request['plan'];case=plan['query_id']
    dump(directory/'PLAN.json',plan);dump(directory/'mapping.json',{'ledger_run_id':'fixture-'+case})
    dump(directory/'prefix.jsonl',{'seq':1,'kind':'run_created','config':{'cm23':{'run_binding':{'fixture':case}}}})
    helper=RetrievalQueryContractTests()
    def scripted(engine, maker):
        from pipeline_v2.agent_harness.contracts import ModelReply
        prepared=engine.prepare();action=maker(prepared) if callable(maker) else maker
        engine.reply(prepared['request_id'],action,telemetry=ModelReply(action,prepared['input_tokens'],0,0),transport_metadata={'backend':'synthetic-prefix','submission_attempted':False})
        engine.execute_pending()
    with build(root,directory,plan,{}, {"hits":[]}) as (engine,transport):
        p=engine.prepare(admit=False)
        action=helper.action(p,'assess_source_need',decision='search_needed',retrieval_query='Notice fairness source decision')
        scripted(engine,action)
        scripted(engine,lambda p: helper.action(p,'complete_source_survey',reason='Synthetic survey fixture complete.'))
        prefix=list(engine._events());raw=''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in prefix).encode()
        p=engine.prepare()
        action=helper.action(p,'search_cases_by_issue')
        engine.reply(p['request_id'],action,telemetry=__import__('pipeline_v2.agent_harness.contracts',fromlist=['ModelReply']).ModelReply(action,p['input_tokens'],0,0),transport_metadata={'backend':'synthetic-prefix','submission_attempted':False})
        need=deepcopy(engine.state().pending_action['action']['args']['_m6_need'])
    info=json.loads((root/'FIXTURE_ASSETS.json').read_bytes())
    hits=[]
    for rank,candidate in enumerate(info['candidates'][case],1):
        source=(root/'data/task1_train_files_2026/cases'/candidate).read_bytes();span=[2500,2700]
        hits.append({'case_id':candidate,'source_hash':sha256(source).hexdigest(),'span_bytes':span,'hit_ref':fingerprint([candidate,sha256(source).hexdigest(),span]),'score':float(3-rank),'case_rank':rank,'rank':rank,'open_ref':{'case_id':candidate,'source_hash':sha256(source).hexdigest(),'hit_spans':[span]},'preview':{'text':source[2500:2580].decode(),'span_bytes':[2500,2580],'text_sha256':sha256(source[2500:2580]).hexdigest()}})
    observation={'cm4_passage_review':True,'m6_source_need':need,'query_case':case,'hits':hits,'dual_retrieval':{'scored_passages':deepcopy(hits),'branches':{}}}
    out=directory/'seed-result';out.mkdir()
    (out/'prefix.jsonl').write_bytes(raw)
    dump(out/'observation.json',observation)
    dump(out/'scope.json',dict(run_id=request['run_id'],query_case_id=case,search_query_id=request['search_query_id'],need_id=need['source_need_id']))
    for variant in ('BASELINE','CONTEXT'):
        target=Path(request['pilot_root'])/'sessions'/fingerprint(['cm4-r32-pilot',json.loads((out/'scope.json').read_bytes()),variant]);target.mkdir(parents=True)
        (target/'prefix.jsonl').write_bytes(raw)
        obs=deepcopy(observation)
        if variant=='CONTEXT':obs['hits']=obs['hits'][:1]
        dump(target/'observation.json',obs);dump(target/'PLAN.json',plan);dump(target/'mapping.json',{'ledger_run_id':'fixture-'+case})
        with Ledger(target/'native').writer() as db:
            for event in prefix: db.execute('INSERT INTO events(seq,record) VALUES (?,?)',(event['seq'],json.dumps({k:v for k,v in event.items() if k!='seq'},ensure_ascii=False)))
            db.commit()
    print(json.dumps({'scope':json.loads((out/'scope.json').read_bytes()),'prefix_events':len(prefix),'prefix_sha256':sha256(raw).hexdigest(),'usage':RunState(prefix).usage()}))

if __name__=='__main__':
    seed(json.load(sys.stdin))
