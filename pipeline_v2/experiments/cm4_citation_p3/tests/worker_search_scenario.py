"""French real-source regression through approval, survey close, DualSearch and rerank.

Replays the 13 received controller responses only inside a temporary, network-
forbidden native worker. Does not import/recover/mutate the failed live session.
Hybrid responses and reranker RPC are mocked; source/tokenizer/engine/budgets are real.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch


def main():
    p=argparse.ArgumentParser();p.add_argument('--spec',required=True);p.add_argument('--history',required=True)
    p.add_argument('--output',required=True);args=p.parse_args()
    spec=json.loads(Path(args.spec).read_bytes());snapshot=Path(spec['snapshot_root']).resolve()
    path=Path(__file__).resolve().parents[1]/'worker.py'
    definition=importlib.util.spec_from_file_location('p3_isolated_search_worker',path)
    worker=importlib.util.module_from_spec(definition);definition.loader.exec_module(worker);worker._bootstrap(spec)
    from pipeline_v2.agent_harness import ModelReply,modal_qwen
    from pipeline_v2.agent_harness.contracts import fingerprint
    from pipeline_v2.agent_harness.ledger import Ledger
    from pipeline_v2.experiments.context_manager_v2 import live,source_gate,survey_policy,reranker_modal,reranker_protocol
    from pipeline_v2.m6_hybrid import HybridSearch
    from pipeline_v2.retrieval_diagnostics import capture
    historical=Ledger(Path(args.history)).read()
    responses=[e for e in historical if e['kind']=='request_result']
    assert len(responses)==13 and all(e['status']=='success' for e in responses)
    calls=[];hybrid_calls=[];rerank_calls=[];actions=[];diagnostics=[]
    root=Path(spec['data_root']);candidate='008851.txt';candidate_raw=(root/'data/task1_train_files_2026/cases'/candidate).read_bytes()
    candidate_hash=sha256(candidate_raw).hexdigest()
    source_raw=(root/'data/task1_train_files_2026/cases'/spec['query_id']).read_bytes()
    assert b'\xc3\xa9' in source_raw
    def no_network(*a,**k):raise AssertionError('Network forbidden in source/search regression')
    def choose(schema,name):
        branch=next(b for b in schema['anyOf'] if b['properties']['action']['const']==name)
        params=branch['properties']['args'];values={}
        for key in params.get('required',[]):
            field=params['properties'][key]
            if 'enum' in field:values[key]=field['enum'][0]
            elif 'const' in field:values[key]=field['const']
            elif key=='reason':values[key]='Local regression: preserve an approved need and inspect its search route.'
            else:raise AssertionError(('Unhandled required field',name,key,field))
        return {'action':name,'args':values}
    def send(self,body,request_id,schema,prompt_spec):
        index=len(calls)
        action=json.loads(responses[index]['raw_model_reply']) if index<13 else choose(
            schema,'complete_source_survey' if index==13 else 'search_cases_by_issue')
        assert index<15,'Search boundary did not stop before another controller call'
        calls.append({'request_id':request_id,'input_tokens':prompt_spec['input_tokens']});actions.append(action['action'])
        self.receipts.append({'request_id':request_id,'call_id':'scripted-'+request_id,
            'submission_attempted':True,'finish_reason':'stop','latency_ms':10.0})
        return ModelReply(action=json.dumps(action,ensure_ascii=True),input_tokens=prompt_spec['input_tokens'],
                          output_tokens=20,latency_ms=10.0)
    def hybrid(self,query,query_case,limit,action_id):
        measured=source_gate.embedding_query_budget(query)
        assert measured['accepted'] and source_gate._embedding_tokenizer().root==snapshot
        hybrid_calls.append({'query_sha256':sha256(query.encode()).hexdigest(),'query_case':query_case,
                             'input_tokens':measured['input_tokens'],'action_id':action_id})
        lead={'case_id':candidate,'source_hash':candidate_hash,'span_bytes':[0,len(candidate_raw)],
              'rank':1,'score':1.0,'open_ref':{'case_id':candidate,'source_hash':candidate_hash,'passage_ids':[]}}
        result={'hits':[{'case_id':candidate,'rank':1,'score':1.0,'channels':{'passage_bm25':lead}}],
                'query_case':query_case,'request_id':'scripted-hybrid','query_sha256':sha256(query.encode()).hexdigest(),
                'timings':{},'model_requests':0}
        operation=fingerprint([action_id,query,query_case,limit])
        diagnostics.append(capture(self.journal.directory,operation=operation,action_id=action_id,
            query=query,query_case=query_case,limit=limit,result=result))
        return result
    class Method:
        def spawn(self,request,query,documents):
            rerank_calls.append({'request_id':request,'pairs':len(documents),
                                 'documents_sha256':[sha256(d.encode()).hexdigest() for d in documents]})
            tokens=[max(1,min(8192,len(d.split()))) for d in documents]
            result={'request_id':request,'model':reranker_protocol.MODEL,'revision':reranker_protocol.REVISION,
                    'gpu':'L4','scores':[1.0]*len(documents),'pair_tokens':tokens,
                    'padded_input_tokens':sum(tokens),'output_tokens':0}
            return SimpleNamespace(object_id='scripted-rerank-call',value=result)
    original_init=reranker_modal.ModalReranker.__init__
    def rank_init(self,*a,**k):original_init(self,*a,**k);self.method=Method()
    def wait(call,receipt,**kwargs):assert kwargs['component']=='modal_reranker';return call.value
    original_loop=live.run_loop
    def loop(engine,transport,trace,**kwargs):
        return original_loop(engine,transport,trace,**kwargs,
            boundary_complete=lambda current:bool(hybrid_calls and rerank_calls))
    with TemporaryDirectory(prefix='p3t-',dir=root/'cache') as temp:
        fixture_root=Path(temp).resolve();assert fixture_root.is_relative_to((root/'cache').resolve())
        spec=deepcopy(spec);spec['job_dir']=str(fixture_root/'jobs'/Path(args.spec).parent.name/'native');spec['allow_provider_execution']=True
        with patch.object(socket.socket,'connect',no_network),patch.object(socket,'create_connection',no_network),\
             patch.object(modal_qwen.ModalQwenTransport,'send_frozen',send),\
             patch.object(HybridSearch,'search',hybrid),\
             patch.object(reranker_modal.ModalReranker,'__init__',rank_init),\
             patch.object(modal_qwen.ModalQwenTransport,'_wait_for_result',side_effect=wait),\
             patch.object(live,'run_loop',loop):
            result=worker.execute_spec(spec,'run')
        assert result['error'] is None,result['error']
        assert result['status']=='partial' and result['safe_to_resume'] and not result['coverage']['native_final'],result
        assert len(calls)==15 and actions[13:]==['complete_source_survey','search_cases_by_issue'],actions
        assert len(hybrid_calls)==len(rerank_calls)==1
        assert diagnostics[0]['diagnostic_status']=='saved'
        assert result['components']['controller']['actions']==15
        assert result['components']['reranker']['completed']==1 and result['components']['reranker']['unknown_reservations']==0
        assert result['coverage']['source_survey']['phase']=='retrieval'
        assert result['coverage']['native']['queries']==1 and result['coverage']['native']['unique_candidates']==1
        rows=Ledger(Path(spec['job_dir'])/'session').read()
        assert sum(e['kind']=='action_result' for e in rows)==15
        assert all(e['status']=='success' for e in rows if e['kind']=='request_result')
        files=[Path(spec['job_dir'])/diagnostics[0]['diagnostic_path'],
               Path(spec['job_dir'])/'reranker'/rerank_calls[0]['request_id']/'budget_reservation.json']
        assert all(path.is_file() and len(str(path).encode('utf-16-le'))//2<260 for path in files)
        output={'status':'PASS_SCRIPTED_SEARCH_FLOW_NOT_PROVIDER','real_provider_calls':0,'network_forbidden':True,
            'controller_calls_scripted':15,'history_responses_replayed_locally':13,'actions':actions,
            'search_needed_committed':True,'survey_closed':True,'hybrid_calls_mocked':hybrid_calls,
            'reranker_rpc_mocked':rerank_calls,'real_dual_search_and_rerank_reservation':True,
            'actual_longest_layout_io':{'files':[{'path':str(path),'utf16_units':len(str(path).encode('utf-16-le'))//2,
                'sha256':sha256(path.read_bytes()).hexdigest()} for path in files],
                'diagnostic_saved':True,'reranker_reservation_saved':True,'full_sha256_ids_preserved':True},
            'snapshot_embedding_tokenizer_root':str(source_gate._embedding_tokenizer().root),
            'mock_candidate':{'case_id':candidate,'source_sha256':candidate_hash,'span_bytes':[0,len(candidate_raw)]},
            'result':result,'limits':'Source-survey to retrieval/rerank wiring with mocks; not actual embedding, Qdrant, reranker GPU, semantic or quality validation.'}
    Path(args.output).write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    # The real adapter parses this machine footer without decoding human trace lines.
    print('P3_WORKER_RESULT='+json.dumps({'status':'partial','regression_status':output['status'],'real_provider_calls':0},ensure_ascii=True),flush=True)


if __name__=='__main__':main()
