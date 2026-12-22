"""Separate synthetic native cite fixtures; never part of the 58 historical visits."""
import argparse,json,sys,tempfile,subprocess,hashlib
from pathlib import Path

def child(request):
 def offline(event,args):
  if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Supplementary fixture blocks network')
 sys.addaudithook(offline)
 if Path(request['runtime_root']).resolve() not in (Path('E:/r3b/ex638').resolve(),Path('E:/r3b/exa25').resolve()):raise ValueError('Only pinned supplementary runtimes')
 expected_asset='E:/r3b/as638' if Path(request['runtime_root']).name=='ex638' else 'E:/r3b/asa25'
 if Path(request['assets_root']).resolve()!=Path(expected_asset).resolve() or Path(request['adapter_root']).resolve()!=Path(__file__).resolve().parents[3]:raise ValueError('Supplementary assets/adapter differs')
 sys.path.insert(0,request['runtime_root']);import pipeline_v2,pipeline_v2.experiments
 pipeline_v2.experiments.__path__.append(str(Path(request['adapter_root'])/'pipeline_v2/experiments'))
 import os,requests
 os.environ['OPENROUTER_API_KEY']='offline-fixture-placeholder'
 from copy import deepcopy
 from unittest.mock import patch
 from pipeline_v2.experiments.context_manager_v2.tests.test_citation_contract import CitationContractTests
 from pipeline_v2.experiments.context_manager_v2 import source_gate,citation_contract
 from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
 from pipeline_v2.experiments.cm4_local_runtime.runner import durable_api_transport
 from pipeline_v2.experiments.cm4_r32_runtime_compat.openrouter_guard import OpenRouterGuard
 from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import native,native_factory
 native_factory.verify_runtime_code(request['assets_root'],request['plan']['manifest']['code'])
 from pipeline_v2.agent_harness.contracts import encode
 from pipeline_v2.passages.tokenizer import PinnedTokenizer
 tok=PinnedTokenizer(request['assets_root'],'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json');rows=[]
 for scenario in ('positive','negative','terminal'):
  bound=scenario=='positive'
  with tempfile.TemporaryDirectory(prefix='r36b1-sup-') as temporary,patch.object(source_gate,'_embedding_tokenizer',return_value=tok):
   directory=Path(temporary);helper=CitationContractTests();engine,_=helper.make(temporary);original_write=engine.harness._write;calls=[]
   def dispatch(action):
    transport=durable_api_transport(request['assets_root'],directory/'transport',request['plan'],lambda *a,**k:None,max_upstream_retries=0)
    engine.input_policy=InputPolicy(transport,catalog_profile='full',instruction_profile='full',decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2')
    class HTTP(requests.adapters.BaseAdapter):
     def close(self):pass
     def send(self,wire,**kwargs):
      calls.append(hashlib.sha256(wire.body).hexdigest());response=requests.Response();response.status_code=200;response._content=json.dumps(dict(id='synthetic-native-cite',provider=transport.api['provider'],model=transport.api['model'],usage=dict(prompt_tokens=100,completion_tokens=10,cost=0),choices=[dict(finish_reason='stop',message=dict(content=json.dumps(action)))])).encode();return response
    engine.harness._write=original_write;guard=OpenRouterGuard(directory/('guard-'+str(len(calls))));guard.install_http_fence(engine,transport,HTTP())
    try:
     prepared=engine.prepare();m=prepared['manifest'];spec=m.get('cm_prompt_spec')
     def send(payload,proof):
      reply=transport.send_frozen(payload,prepared['request_id'],m['schema'],spec)
      return dict(status='success',binding=proof,raw_model_reply=reply.action,input_tokens=reply.input_tokens,output_tokens=reply.output_tokens,provider_latency_ms=reply.latency_ms,native_receipt=deepcopy(transport.receipts[-1]))
     receipt=guard.send(payload_bytes=encode(prepared['payload']),request_id=prepared['request_id'],schema=m['schema'],spec=spec,admission=dict(engine.state().in_flight,payload_sha256=m['payload_sha256']),source_revision=m['source_revision'],canonical=m['excerpts'],aliases=m['wire_aliases'],sources=engine.store.raw_reader,transport=send);guard.authorize_native(receipt,engine,prepared['request_id']);native._commit(engine,dict(request_id=prepared['request_id'],action=receipt['raw_model_reply'],input_tokens=receipt['input_tokens'],output_tokens=receipt['output_tokens'],latency_ms=receipt['provider_latency_ms'],metadata=receipt['native_receipt']))
    finally:transport.session.close();engine.harness._write=original_write
   # Construct roles from a native preview using the same transport-backed policy.
   preview_transport=durable_api_transport(request['assets_root'],directory/'transport',request['plan'],lambda *a,**k:None,max_upstream_retries=0)
   engine.input_policy=InputPolicy(preview_transport,catalog_profile='full',instruction_profile='full',decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2');roles=helper.roles(engine.prepare(admit=False));preview_transport.session.close();roles['b_rule_refs']=[]
   dispatch(dict(action='request_identity_check',args={**roles,'target_status':'bound' if bound else 'unbound'}));preview=engine.prepare(admit=False);roles=preview['payload']['m6']['identity_check']['roles'];action=dict(action='conclude_candidate',args=dict(citation_relation='unresolved' if scenario=='terminal' else 'cites_B',a_refs=roles['a_refs'],identity_refs=roles['b_identity_refs'],b_refs=[],reason='Synthetic protocol fixture, not semantic quality.'))
   error=None
   try:dispatch(action)
   except Exception as exc:error=type(exc).__name__+': '+str(exc)
   terminal=False
   if scenario=='terminal' and error is None:
    from pipeline_v2.experiments.context_manager_v2.cli import choose
    from pipeline_v2.experiments.context_manager_v2 import query_review
    dispatch(choose(engine.prepare(admit=False),'open_candidate_passages'))
    second_roles=helper.roles(engine.prepare(admit=False));second_roles['b_identity_refs']=[];second_roles['b_rule_refs']=[]
    dispatch(dict(action='request_identity_check',args={**second_roles,'target_status':'unbound'}))
    view=engine.prepare(admit=False)['payload']['m6']['identity_check']['roles']
    dispatch(dict(action='conclude_candidate',args=dict(citation_relation='unresolved',a_refs=view['a_refs'],identity_refs=[],b_refs=[],reason='Synthetic insufficient evidence, no semantic finding.')))
    dispatch(choose(engine.prepare(admit=False),'conclude_search_query',reason='All synthetic candidate cases have final unresolved protocol decisions.'))
    queries=list(query_review.queries(engine._events(),engine.context()).values());terminal=bool(queries and all(query_review.workflow_complete(q) for q in queries) and query_review.active(engine._events(),engine.context()) is None)
   selected=citation_contract.reduce(engine.context())['prediction'];ok=('B_A' in selected and error is None and len(calls)==2) if bound else ('B_A' not in selected and error is not None and len(calls)==2)
   if scenario=='terminal':ok=terminal and error is None
   rows.append(dict(scenario=scenario,workflow_terminal=terminal,status='PASS' if ok else 'FAIL',bound=bound,synthetic=True,http_calls=len(calls),prediction=selected,error=error,actions=[e.get('status') for e in engine._events() if e['kind']=='action_result'][-2:]))
 return dict(executed_code_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),profile='SYNTHETIC_SUPPLEMENTARY_CITE_NOT_HISTORICAL58',runtime=request['runtime_root'],status='PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL',rows=rows,new_provider_requests=0)

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--request',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args();value=child(json.loads(args.request.read_text(encoding='utf8')));args.output.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps(dict(status=value['status'])))
if __name__=='__main__':main()
