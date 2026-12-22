"""Attempt full pinned Engine reconstruction in an isolated, network-denied fixture.
This worker never invokes a pilot controller, admission, inference or retrieval.
"""
import argparse,hashlib,json,os,sys,tempfile,time,traceback
from pathlib import Path

def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--request',type=Path,required=True);args=ap.parse_args();request=json.loads(args.request.read_text(encoding='utf8'))
 runtime=Path(request['runtime_root']).resolve();assets=Path(request['assets_root']).resolve();adapter=Path(request['adapter_root']).resolve();directory=Path(request['directory']).resolve()
 if not request.get('fixture') or Path(tempfile.gettempdir()).resolve() not in directory.parents or directory==Path('E:/r3b/p').resolve() or Path('E:/r3b/p').resolve() in directory.parents:raise ValueError('Only explicit isolated fixture is accepted')
 def deny_network(event,arguments):
  if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('R36 offline network forbidden: '+event)
 sys.addaudithook(deny_network)
 os.environ['OPENROUTER_API_KEY']='offline-fixture-placeholder';os.environ['PYTHONDONTWRITEBYTECODE']='1'
 sys.path.insert(0,str(runtime))
 import pipeline_v2,pipeline_v2.experiments
 if Path(pipeline_v2.__file__).resolve().parent.parent!=runtime:raise ValueError('Wrong executing runtime')
 pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
 from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import native_factory,native
 from pipeline_v2.agent_harness.ledger import Ledger,RunState
 from pipeline_v2.agent_harness.contracts import fingerprint
 from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool.state import initial_state_binding
 from pipeline_v2.experiments.context_manager_v2 import query_review
 from unittest.mock import patch
 import requests
 plan=json.loads((directory/'PLAN.json').read_text(encoding='utf8'));observation=json.loads((directory/'observation.json').read_text(encoding='utf8'));prefix=(directory/'prefix.jsonl').read_bytes();events=[json.loads(s) for s in prefix.splitlines() if s.strip()]
 if hashlib.sha256(prefix).hexdigest()!=request['prefix_sha256']:raise ValueError('Fixture prefix differs')
 for name,h in plan['manifest']['code'].items():
  for root in (runtime,assets):
   if digest(root/name)!=h:raise ValueError('Pinned code differs: '+str(root/name))
 scope=request['scope']
 if observation.get('query_case')!=scope['query_case_id'] or observation.get('m6_source_need',{}).get('source_need_id')!=scope['need_id']:raise ValueError('Observation query case/need differs from selected scope')
 if plan.get('query_id')!=scope['query_case_id']:raise ValueError('PLAN query case differs')
 if request.get('selected_action'):
  selected=request['selected_action']
  if selected.get('action_id')!=scope['search_query_id'] or selected.get('action',{}).get('args',{}).get('_m6_need')!=observation['m6_source_need']:raise ValueError('Selected search action proof differs')
 session=dict(session_id=fingerprint(['r36a-isolated-engine',scope,request['variant']]),scope=scope,prefix_event_count=len(events),variant=request['variant'])
 if (directory/'native').exists():raise ValueError('Fresh fixture native directory required')
 with Ledger(directory/'native').writer() as db:
  for event in events:db.execute('INSERT INTO events(seq,record) VALUES (?,?)',(event['seq'],json.dumps({k:v for k,v in event.items() if k!='seq'},ensure_ascii=False)))
  db.commit()
 before=RunState(events);before_usage=before.usage();result=dict(profile='PINNED_NATIVE_ENGINE_FACTORY',scope=scope,variant=request['variant'],engine_module=None,network_denied=True,http_mock_calls=0,new_provider_requests=0,source_prefix_sha256=hashlib.sha256(prefix).hexdigest())
 def fake_http(*a,**kw):raise AssertionError('No HTTP request is expected for reconstruction/local B2 publication')
 started=time.perf_counter();cpu=time.process_time()
 try:
  with patch.object(requests.sessions.Session,'request',fake_http):
   with native_factory.build(assets,directory,plan,session,observation) as (engine,transport):
    import pipeline_v2.experiments.context_manager_v2.engine as module
    result['engine_module']=module.__file__;state=engine.state();result['prefix_events_exact']=engine._events()==events;result['prefix_usage_equal']=state.usage()==before_usage
    initial_context=engine.context();result['initial_context_sha256']=fingerprint(initial_context);result['initial_state_sha256']=initial_state_binding(engine._state());result['expected_runstate_sha256']=initial_state_binding(before);result['native_state_equal']=result['initial_state_sha256']==result['expected_runstate_sha256'];result['source_gate_sha256']=fingerprint(initial_context.get('source_gate'));result['inherited_conclusions_sha256']=fingerprint(initial_context.get('candidate_conclusions'));result['budget']=vars(engine.harness.budget);result['usage']=before_usage;result['initial_pending']={'request':state.in_flight is not None,'action':state.pending_action is not None,'active_action':state.active_action is not None}
    result['initial_catalog_count']=len(state.catalog);result['initial_delivered_count']=len(state.delivered)
    # Reference native publication verifies the active source permit, normalizes the
    # locked observation and commits through the real native harness action result.
    from copy import deepcopy
    need=observation['m6_source_need'];gate_action={'action':'search_corpus','args':{'text':need['source_query_text'],'channel':'hybrid','limit':50,'_m6_need':deepcopy(need)}}
    engine._verify_search_permit(gate_action,initial_context)
    negative={}
    for label in ('missing_gate','expired_gate','wrong_source_hash','wrong_action'):
     bad_context=deepcopy(initial_context);bad_action=deepcopy(gate_action);ref=need['source_gate_ref']
     if label=='missing_gate':bad_context['source_gate'].pop(ref,None)
     if label=='expired_gate':bad_context['source_gate'][ref]['status']='expired'
     if label=='wrong_source_hash':bad_context['source_gate'][ref]['source_hash']='0'*64
     if label=='wrong_action':bad_action['action']='search_identity'
     try:engine._verify_search_permit(bad_action,bad_context);negative[label]='FAIL_ACCEPTED'
     except Exception:negative[label]='PASS_REJECTED'
    result['native_source_gate_negative_tests']=negative
    native.publish(engine,session,observation)
    current=engine.state();context=engine.context();query=query_review.active(engine._events(),context)
    result['observation_applied']=bool(query and query['query_id']==scope['search_query_id'] and query['need_id']==scope['need_id'])
    result['candidate_ids']=query['candidate_ids'] if query else [];result['after_context_sha256']=fingerprint(context);result['historical_usage_preserved']=current.usage()['requests']==before_usage['requests'];result['source_gate_native_publication_verified']=True;result['inherited_conclusions_preserved']=context.get('candidate_conclusions')==initial_context.get('candidate_conclusions')
    prepared=engine.prepare(admit=False);result['native_prepared_request_id']=prepared['manifest']['request_id'];result['native_input_tokens']=prepared['input_tokens'];result['native_offered_actions']=sorted(b['properties']['action']['const'] for b in prepared['manifest']['schema'].get('anyOf',[]));result['native_prepare_without_admission']=len(engine._events())==len(events)+2;result['native_excerpts_count']=len(prepared['manifest'].get('excerpts',[]));result['delivery_before_admission_preserved']=engine._state().delivered==current.delivered
    delivered_before=set(engine._state().delivered);admitted=engine.prepare();delivered_after=set(engine._state().delivered)
    canonical_refs={e['ref'] for e in admitted['manifest'].get('excerpts',[]) if 'ref' in e}
    result['fixture_request_admissions']=1;result['fixture_admitted_input_tokens']=admitted['input_tokens'];result['delivery_only_from_admitted_excerpts']=(delivered_after-delivered_before)<=canonical_refs;result['native_post_admission_in_flight']=engine._state().in_flight is not None;result['fixture_in_flight_not_sent']=True;result['mock_http_policy']='HTTP raises on invocation; zero model calls expected and observed'
    result['native_new_suffix_kinds']=[e['kind'] for e in engine._events()[len(events):]]
    result['status']='PASS' if result['prefix_events_exact'] and result['prefix_usage_equal'] and result['observation_applied'] and result['native_state_equal'] and result['inherited_conclusions_preserved'] and result['native_prepare_without_admission'] else 'FAIL'
 except Exception as exc:
  result.update(status='UNKNOWN',blocker=type(exc).__name__+': '+str(exc),traceback=traceback.format_exc(limit=8))
 result.update(cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-started)
 print(json.dumps(result,default=repr))
if __name__=='__main__':main()
