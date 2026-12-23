"""Pinned native Review with durable shared registry and owned HTTP mock only.
No campaign/controller/provider is opened. All writable state is OS-temp fixture state.
"""
import argparse,hashlib,json,os,sys,time,tempfile,traceback,sqlite3,contextlib
from pathlib import Path
from copy import deepcopy
ENTRY_WALL=time.perf_counter();ENTRY_CPU=time.process_time()

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
EXECUTED_WORKER_SHA256=digest(__file__)
def load(path):return json.loads(Path(path).read_text(encoding='utf8'))
PROFILE=None
SESSION_CACHE=None
OUTPUT_PATH=None
OUTPUT_NATIVE_DB=None
PROTOCOL_META={}
RESULT_CONTEXT={}
ASSETS_VERIFIED_AT=None
def phase(label):return PROFILE.measure(label) if PROFILE is not None else contextlib.nullcontext()
def save(path,value):
 if PROFILE is not None and isinstance(value,dict) and Path(path).name==PROFILE_OUTPUT:value=dict(value,component_profile=PROFILE.snapshot())
 if OUTPUT_PATH is not None and Path(path).resolve()==OUTPUT_PATH and isinstance(value,dict):
  value=dict(value);value.update(RESULT_CONTEXT);value.update(PROTOCOL_META);value['assets_verified_at_utc']=ASSETS_VERIFIED_AT
  if OUTPUT_NATIVE_DB is not None and OUTPUT_NATIVE_DB.exists():
   db=sqlite3.connect(OUTPUT_NATIVE_DB.resolve().as_uri()+'?mode=ro',uri=True)
   try:count=db.execute('SELECT COUNT(*) FROM events').fetchone()[0]
   finally:db.close()
   value.update(native_db_sha256=digest(OUTPUT_NATIVE_DB),native_event_count=count)
 Path(path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
def require(value,reason):
 if not value:raise ValueError(reason)

class NativeActionRejected(ValueError):pass
def verify_native_action(outcome):
 require(outcome.get('kind')=='action_result','Native action result missing')
 if outcome.get('status') not in ('success','duplicate'):raise NativeActionRejected('Native action rejected: '+str(outcome.get('reason')))

def fixture_action(prepared,history):
 from pipeline_v2.experiments.cm4_r36_runner.action_policy import legacy_choose
 return legacy_choose(prepared,history)

def native_snapshot(native_events,descriptor,session_id,observation,blocker=None):
 from pipeline_v2.agent_harness.ledger import RunState
 from pipeline_v2.agent_harness.contracts import fingerprint
 from pipeline_v2.experiments.context_manager_v2 import query_review,passage_review
 context=next((e['cm_context'] for e in reversed(native_events) if 'cm_context' in e),{})
 query=query_review.queries(native_events,context).get(descriptor['scope']['search_query_id'])
 if query:require(query['need_id']==descriptor['scope']['need_id'],'Native snapshot need differs')
 cases=list(dict.fromkeys(h['case_id'] for h in observation['hits']))
 if query:require(query['candidate_ids']==cases,'Native snapshot candidate order differs')
 finals=passage_review.conclusions(context,query) if query else {};state=RunState(native_events);head=fingerprint(native_events);rows=[]
 active=context.get('candidate_id')
 if blocker is None and active:
  unresolved=bool(state.in_flight or state.pending_action or state.active_action)
  latest=native_events[-1] if native_events else {}
  if unresolved:blocker=dict(candidate_case_id=active,reason='Native request/action unresolved; session dispatch blocked')
  elif latest.get('kind')=='action_result' and latest.get('status')=='error' and latest.get('seq',0)>descriptor['prefix_last_seq']:blocker=dict(candidate_case_id=active,reason='Native action rejected: '+str(latest.get('reason')))
 blocked_case=(blocker or {}).get('candidate_case_id')
 for case in cases:
  final=finals.get(case)
  if final:require(final.get('need_id')==descriptor['scope']['need_id'] and final.get('query_id')==descriptor['scope']['search_query_id'],'Snapshot conclusion scope differs')
  blocked=not final and case==blocked_case
  rows.append(dict(session_id=session_id,query_case_id=descriptor['scope']['query_case_id'],search_query_id=descriptor['scope']['search_query_id'],need_id=descriptor['scope']['need_id'],candidate_case_id=case,variant=descriptor.get('variant','SYNTHETIC'),status='CONCLUDED' if final else 'BLOCKED' if blocked else 'PENDING',reason='Native accepted final conclusion' if final else blocker['reason'] if blocked else 'Native initialization incomplete' if not query else 'Read but no accepted conclusion' if case in query.get('raw_exposed',[]) else 'Not yet reviewed',citation_relation=final.get('citation_relation') if final else None,native_case_done=passage_review.case_done(context,query,case) if query else False,proof=dict(native_head=head,action_id=final.get('action_id') if final else None)))
 pending=bool(state.in_flight or state.pending_action or state.active_action);complete=bool(query and query_review.workflow_complete(query))
 proof=dict(session_id=session_id,search_query_id=descriptor['scope']['search_query_id'],native_head=head,query_concluded=complete,native_pending=pending,next_search_admitted=False)
 return dict(candidate_rows=rows,native_initialized=bool(query),query_concluded=complete,native_pending=pending,final_head=head,final_usage=state.usage(),native_terminal_proof=proof,active_candidate_case_id=active,operational_ready=False)

def _main():
 ap=argparse.ArgumentParser();ap.add_argument('--profile',action='store_true');ap.add_argument('--request',type=Path,required=True);ap.add_argument('--registry',type=Path,required=True);ap.add_argument('--session-id',required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--steps',type=int,default=None);ap.add_argument('--fault',choices=['after_intent','after_admission','before_http','after_send','timeout','after_receipt','after_native_commit','after_registry_commit']);ap.add_argument('--reconcile-received',action='store_true');ap.add_argument('--mock-unready',action='store_true');ap.add_argument('--mode',choices=('init','status','execute','reconcile'));args=ap.parse_args()
 global PROFILE,PROFILE_OUTPUT,OUTPUT_PATH,OUTPUT_NATIVE_DB,ASSETS_VERIFIED_AT,RESULT_CONTEXT
 OUTPUT_PATH=args.output.resolve();ASSETS_VERIFIED_AT=None;RESULT_CONTEXT={}
 if args.profile:
  import runpy
  profiling=runpy.run_path(str(Path(__file__).with_name('profiling.py')));PROFILE=profiling['Profiler']();PROFILE_OUTPUT=args.output.name
 if args.steps is None:args.steps=1 if args.mode else 4
 if args.mode:require(args.steps==1,'Lifecycle execute permits at most one request')
 if args.mode=='reconcile':args.reconcile_received=True
 if args.mode=='execute':require(PROTOCOL_META.get('command_id') and PROTOCOL_META.get('worker_generation') and PROTOCOL_META.get('worker_pid')==os.getpid(),'Lifecycle execute requires owned durable command protocol')
 require(1<=args.steps<=200,'Bounded fixture step allowance must be1..200')
 request=load(args.request);directory=Path(request['directory']).resolve();runtime=Path(request['runtime_root']).resolve();assets=Path(request['assets_root']).resolve();adapter=Path(request['adapter_root']).resolve();temp=Path(tempfile.gettempdir()).resolve()
 OUTPUT_NATIVE_DB=directory/'native/events.sqlite3'
 require(request.get('fixture') is True and directory.is_relative_to(temp) and args.registry.resolve().is_relative_to(temp),'OS-temp fixture roots required')
 def denied(event,arguments):
  if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('R36b offline network forbidden: '+event)
 sys.addaudithook(denied);os.environ['OPENROUTER_API_KEY']='offline-fixture-placeholder';os.environ['PYTHONDONTWRITEBYTECODE']='1'
 if args.mode:
  import csv,subprocess
  package_root=directory.parent.parent
  require(directory.parent.name=='sessions' and package_root.parent==temp and package_root.name.startswith('r36b1-'),'Lifecycle only accepts fresh named fixture packages')
  require(not package_root.is_symlink() and not (hasattr(package_root,'is_junction') and package_root.is_junction()),'Lifecycle root link forbidden')
  actual_owner=next(csv.reader(subprocess.check_output(['whoami','/user','/fo','csv','/nh'],text=True,encoding='utf8').splitlines()))[-1] if os.name=='nt' else str(os.getuid())
  require(load(package_root/'FIXTURE.json')==dict(profile='CM4_R36B1_OFFLINE_FIXTURE',root=str(package_root),owner=actual_owner,operational_ready=False),'Lifecycle owner/profile mismatch')
  views={Path('E:/r3b/ex638').resolve():Path('E:/r3b/as638').resolve(),Path('E:/r3b/exa25').resolve():Path('E:/r3b/asa25').resolve()}
  require(runtime in views and assets==views[runtime],'Lifecycle runtime/asset view not approved')
  require(subprocess.check_output(['git','-C',str(runtime),'rev-parse','HEAD'],text=True,encoding='utf8').strip()==request['runtime_commit'],'Lifecycle executing runtime HEAD differs')

 sys.path.insert(0,str(runtime));import pipeline_v2,pipeline_v2.experiments
 require(Path(pipeline_v2.__file__).resolve().parent.parent==runtime,'Executing runtime differs')
 require(adapter==Path(__file__).resolve().parents[3],'Runner adapter checkout differs')
 pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
 if args.mode:
  from pipeline_v2.experiments.cm4_r36_runner.lifecycle import package
  package_root=directory.parent.parent
  with phase('worker.package_checks'):
   checked_root,checked_manifest,checked_registry=package(package_root)
  if args.mode in ('execute','reconcile'):
   from pipeline_v2.experiments.cm4_r36_runner.lifecycle import verify
   with phase('worker.seal_verify'):
    require((checked_root/'FIXTURE_SEAL.json').is_file(),'Fixture seal required for direct execute/reconcile');verify(checked_root)
  require(directory==checked_root/'sessions'/args.session_id and args.registry.resolve()==checked_root/'registry' and args.request.resolve()==directory/'request.json','Lifecycle package/session path differs')
 from pipeline_v2.experiments.cm4_r36_runner.core import Registry,approved_sessions,session_key,binding
 from pipeline_v2.experiments.cm4_r36_replay.preflight import validate_fixture
 from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import native_factory,native
 from pipeline_v2.experiments.cm4_r32_runtime_compat.openrouter_guard import OpenRouterGuard
 from pipeline_v2.agent_harness.ledger import Ledger,RunState
 from pipeline_v2.agent_harness.contracts import fingerprint,encode
 from pipeline_v2.experiments.context_manager_v2 import query_review,passage_review
 import requests
 if PROFILE is not None:
  profiling['install_native'](PROFILE,native_factory,native,Ledger,RunState)
  PROFILE.wrap(sys.modules[__name__],'digest','worker.digest');PROFILE.wrap(sys.modules[__name__],'load','worker.load')
 registry=Registry(args.registry);descriptor=next((r for r in approved_sessions() if session_key(r)==args.session_id),None);require(descriptor is not None,'Unapproved session');require(request.get('runner_descriptor')==descriptor,'Request descriptor differs')
 RESULT_CONTEXT=dict(session_id=args.session_id,scope=deepcopy(descriptor['scope']),variant=descriptor['variant'])
 with phase('worker.input_read_parse'):
  plan=load(directory/'PLAN.json');observation=load(directory/'observation.json');raw=(directory/'prefix.jsonl').read_bytes();events=[json.loads(s) for s in raw.splitlines() if s.strip()]
 require(request['scope']==descriptor['scope'] and request['variant']==descriptor['variant'] and digest(directory/'prefix.jsonl')==descriptor['prefix_sha256'],'Scope/variant/prefix differs')
 require(plan==events[0]['config']['cm23']['run_binding']['local_plan'],'Original prefix PLAN differs');require(request['runtime_commit']==descriptor['runtime'] and plan['source_sha256']==descriptor['source_sha256'] and hashlib.sha256(json.dumps(plan['manifest']['code'],sort_keys=True).encode()).hexdigest()==descriptor['runtime_code_binding'],'Runtime/PLAN/source binding differs')
 require(hashlib.sha256(json.dumps(observation,sort_keys=True).encode()).hexdigest()==descriptor['observation_sha256'],'Observation binding differs')
 with phase('worker.source_pins'):
  pins={str(Path(root)/name):digest(Path(root)/name)==h for root in (runtime,assets) for name,h in plan['manifest']['code'].items()}
 with phase('worker.fixture_proof'):
  validate_fixture(request,plan,observation,raw,request['selected_action_proof'],pins)
 state=RunState(events);require(state.usage()==descriptor['inherited_usage'],'Inherited usage differs');require(vars(__import__('types').SimpleNamespace(**plan['settings']['budget']))==descriptor['native_budget'],'Budget differs')
 fresh=not (directory/'native').exists()
 if args.mode=='status' and fresh:
  rows=[dict(session_id=args.session_id,query_case_id=descriptor['scope']['query_case_id'],search_query_id=descriptor['scope']['search_query_id'],need_id=descriptor['scope']['need_id'],candidate_case_id=case,variant=descriptor['variant'],status='PENDING',reason='Native fixture not initialized',proof={}) for case in dict.fromkeys(h['case_id'] for h in observation['hits'])]
  save(args.output,dict(status='PASS',mode='status',native_initialized=False,operational_ready=False,candidate_rows=rows,executed_worker_sha256=EXECUTED_WORKER_SHA256,worker_pid=os.getpid(),new_provider_requests=0,http_mock_calls=0));return
 no_own_unresolved=not any(r['session_id']==args.session_id and r['state']!='COMMITTED' for r in registry.status()['attempts'])
 if args.mode=='status' or (args.mode=='reconcile' and no_own_unresolved and not fresh):
  db=sqlite3.connect((directory/'native/events.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
  try:native_events=[dict(seq=n,**json.loads(body)) for n,body in db.execute('SELECT seq,record FROM events ORDER BY seq')]
  finally:db.close()
  require(native_events[:len(events)]==events,'Status prefix differs');snapshot=native_snapshot(native_events,descriptor,args.session_id,observation)
  session_state=next(r for r in registry.status()['sessions'] if r['id']==args.session_id)
  if all(r['state']=='COMMITTED' for r in registry.status()['attempts'] if r['session_id']==args.session_id) and session_state['head'] is not None:require(session_state['head']==snapshot['final_head'],'Status native/registry head differs')
  if args.mode=='reconcile' and snapshot['query_concluded']:
   require(not snapshot['native_pending'] and session_state['head']==snapshot['final_head'],'Terminal reconciliation proof differs');registry.finish(args.session_id,descriptor['scope']['search_query_id'],snapshot['native_terminal_proof'])
  save(args.output,dict(snapshot,status='PASS',mode=args.mode,executed_worker_sha256=EXECUTED_WORKER_SHA256,worker_pid=os.getpid(),http_mock_calls=0,new_provider_requests=0,reconciled_without_http=args.mode=='reconcile'));return
 require(not(fresh and args.mode in ('execute','reconcile')),'Lifecycle requires native preflight initialization')
 if fresh:
  with Ledger(directory/'native').writer() as db:
   for e in events:db.execute('INSERT INTO events(seq,record) VALUES (?,?)',(e['seq'],json.dumps({k:v for k,v in e.items() if k!='seq'},ensure_ascii=False)))
   db.commit()
 session=dict(session_id=args.session_id,scope=request['scope'],prefix_event_count=len(events),variant=request['variant']);started=time.perf_counter();cpu=time.process_time();result=dict(profile='R36B1_PERSISTENT_NATIVE_HTTP_MOCK' if args.mode else 'R36B_PINNED_NATIVE_HTTP_MOCK',session_id=args.session_id,scope=request['scope'],variant=request['variant'],new_provider_requests=0,new_retrieval_calls=0,network_denied=True,executed_worker_sha256=EXECUTED_WORKER_SHA256,worker_pid=os.getpid(),status='RUNNING',rows=[],executed_policy_sha256=digest(Path(__file__).with_name('action_policy.py')));aid=None;history=[];http_calls=0;open_started=time.perf_counter()
 def fault(phase):
  if args.fault==phase:os._exit(86)
 try:
  with (SESSION_CACHE.open(native_factory,assets,directory,plan,session,observation) if SESSION_CACHE is not None else native_factory.build(assets,directory,plan,session,observation)) as (engine,transport):
   ASSETS_VERIFIED_AT=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat()
   if PROFILE is not None:
    PROFILE.wrap(type(transport),'count_tokens','transport.count_tokens')
   result['startup_seconds']=time.perf_counter()-open_started
   require(engine._events()[:len(events)]==events,'Native prefix differs')
   require(vars(engine.harness.budget)==descriptor['native_budget'],'Native inherited budget differs')
   inherited=deepcopy(engine.context().get('candidate_conclusions'));native.publish(engine,session,observation)
   require(engine.context().get('candidate_conclusions')==inherited,'Historical verdicts changed at publication')
   q=query_review.queries(engine._events(),engine.context()).get(descriptor['scope']['search_query_id']);require(q and q['need_id']==descriptor['scope']['need_id'],'Active scope differs')
   require(q['candidate_ids']==list(dict.fromkeys(h['case_id'] for h in observation['hits'])),'Native candidate order differs')
   if fresh:require(engine.state().usage()['requests']==descriptor['inherited_usage']['requests'],'Publication added requests')
   elif not args.reconcile_received and args.mode not in ('init','status'):

    registered=registry.status();registered_session=next(r for r in registered['sessions'] if r['id']==args.session_id)
    unadmitted_publication=registered_session['head'] is None and not any(r['session_id']==args.session_id for r in registered['attempts']) and len(engine._events())==len(events)+2 and engine.state().usage()['requests']==descriptor['inherited_usage']['requests']
    require(registered_session['state']=='ACTIVE' and (registered_session['head']==fingerprint(engine._events()) or unadmitted_publication),'Existing fixture native head/state differs')
    require(not any(r['state']!='COMMITTED' for r in registered['attempts']),'Existing unresolved outcome blocks fixture continuation')
   initial_head=fingerprint(engine._events());result['initial_head']=initial_head;result['initial_context_sha256']=fingerprint(engine.context());result['historical_verdicts_preserved_at_publication']=True
   class MockHTTP(requests.adapters.BaseAdapter):
    def close(self):pass
    def send(self,wire,**kw):
     nonlocal http_calls
     require(registry.status()['attempts'][-1]['id']==aid and registry.status()['attempts'][-1]['state']=='SENDING','HTTP without durable reservation')
     require(not registry.stopped(),'STOP before HTTP mock');fault('before_http');http_calls+=1
     with (directory/'HTTP_MOCK.jsonl').open('a',encoding='utf8') as f:f.write(json.dumps(dict(attempt_id=aid,native_id=current['request_id'],wire_sha256=hashlib.sha256(wire.body).hexdigest()))+'\n');f.flush();os.fsync(f.fileno())
     if args.fault=='timeout':raise requests.Timeout('Synthetic unknown HTTP outcome')
     response=requests.Response();response.status_code=200;response._content=json.dumps(dict(id='fixture-'+current['request_id'],model=transport.api['model'],provider=transport.api['provider'],usage=dict(prompt_tokens=current['input_tokens'],completion_tokens=10,cost=0),choices=[dict(finish_reason='stop',message=dict(content=json.dumps(action)))] )).encode();return response
   base_native_write=engine.harness._write;base_transport=transport
   def boundary(journal):
    require(engine.harness._write==base_native_write,'Previous attempt frame not durably closed')
    fresh_transport=native_factory.durable_api_transport(assets,directory/'transport',plan,lambda *a,**k:None,max_upstream_retries=0)
    require(fresh_transport.api==base_transport.api and fresh_transport.tokenizer_fingerprint==base_transport.tokenizer_fingerprint and fresh_transport.prompt_fingerprint==base_transport.prompt_fingerprint,'Fresh transport binding differs')
    frame=OpenRouterGuard(journal);frame.install_http_fence(engine,fresh_transport,MockHTTP());return frame,fresh_transport
   if args.mode in ('init','status'):
    if args.mode=='init':registry.bind_initial_head(args.session_id,fingerprint(engine._events()))
   elif args.reconcile_received:
    pending=[r for r in registry.status()['attempts'] if r['session_id']==args.session_id and r['state']!='COMMITTED'];require(len(pending)==1 and pending[0]['state'] in ('RECEIVED','SENDING'),'Only known durable response may reconcile without HTTP');row=pending[0];aid=row['id'];folder=directory/'attempts'/aid;guard,transport=boundary(folder/'guard');stored=load(folder/'receipt.json') if (folder/'receipt.json').is_file() else None
    if row['state']=='RECEIVED':
     require(stored is not None,'Validated durable receipt file missing');registered=json.loads(row['receipt']);require(registered.pop('_registry_validated',False) is True and registered==stored,'Durable receipt differs')
    guard.journal=folder/'guard'
    prior_saved=load(folder/'prior.json');prepared_saved=load(folder/'prepared.json');actual_events=engine._events()
    count=prior_saved.get('event_count')
    if 'events' in prior_saved:base=prior_saved['events']
    else:
     require(type(count) is int and len(events)+2<=count<len(actual_events),'Recovery prior event boundary differs');base=actual_events[:count]
    registered_session=next(r for r in registry.status()['sessions'] if r['id']==args.session_id)
    if args.mode or registered_session['head'] is not None:require(registered_session['head']==prior_saved['head'],'Recovery prior registry head differs')
    suffix=actual_events[len(base):]
    require(fingerprint(base)==prior_saved['head'] and actual_events[:len(base)]==base,'Recovery prior prefix differs')
    require([e['kind'] for e in suffix] in (['request_admitted'],['request_admitted','request_result'],['request_admitted','request_result','action_started'],['request_admitted','request_result','action_started','action_result']),'Recovery suffix differs')
    require(suffix[0]['request_id']==row['native_id'] and suffix[0]['payload']==encode(prepared_saved['payload']).decode('utf8') and engine._manifest(suffix[0])==prepared_saved['manifest'],'Recovery admission differs')
    if engine.state().in_flight:
     guarded=guard.recover_native(row['native_id'])
     if stored is not None:
      if stored.get('metadata',{}).get('recovered_without_post') is True:
       require(guarded['native_receipt']==stored['metadata'] and guarded['raw_model_reply']==stored['action'] and guarded['input_tokens']==stored['input_tokens'] and guarded['output_tokens']==stored['output_tokens'],'Previously recovered durable receipt differs')
      else:
       from pipeline_v2.experiments.cm4_r36_runner.recovery import verify_recovered_receipt
       verify_recovered_receipt(guarded,stored,suffix[0],load(transport.directory/row['native_id']/'attempt.json'),transport.api,engine.harness.budget.max_output_tokens)
     else:
      require(row['state']=='SENDING','Missing original received proof');stored=dict(attempt_id=aid,session_id=args.session_id,native_request_id=row['native_id'],payload_binding=row['payload_binding'],status='success',received_response=True,unknown=False,request_id=row['native_id'],action=guarded['raw_model_reply'],input_tokens=guarded['input_tokens'],output_tokens=guarded['output_tokens'],latency_ms=guarded['provider_latency_ms'],metadata=deepcopy(guarded['native_receipt']));save(folder/'receipt.json',stored)
     if row['state']=='SENDING':registry.receive(aid,stored)
     guard.authorize_native(guarded,engine,row['native_id'])
    else:
     require(row['state']=='RECEIVED' and stored is not None,'Committed native state lacks validated received registry proof')
     success=load(Path(str(guard.journal)+'.success'));guarded=guard.restore_success(success['binding'])
     require(guarded['binding']['request_id']==row['native_id'] and guarded['raw_model_reply']==stored['action'] and guarded['native_receipt']==stored['metadata'],'Committed guard receipt differs')
     require(len(suffix)>=2 and suffix[1].get('request_id')==row['native_id'] and suffix[1].get('raw_model_reply')==stored['action'] and suffix[1].get('input_tokens')==stored['input_tokens'] and suffix[1].get('output_tokens')==stored['output_tokens'] and suffix[1].get('transport_metadata')==stored['metadata'],'Committed native receipt differs')
     if len(suffix)>=3:require(suffix[2].get('action')==suffix[1].get('action') and suffix[2].get('action_id')==fingerprint([row['native_id'],'action']),'Committed action differs')
     if len(suffix)==4:require(suffix[3].get('action_id')==suffix[2]['action_id'] and suffix[3].get('status') in ('success','duplicate'),'Committed outcome differs')
    commit_receipt=deepcopy(stored);commit_receipt['metadata']=deepcopy(guarded['native_receipt']);commit_receipt['latency_ms']=guarded['provider_latency_ms'];native._commit(engine,commit_receipt)
    registry.commit(aid,fingerprint(engine._events()));engine.harness._write=base_native_write;transport.session.close();verify_native_action(engine._events()[-1]);result['reconciled_without_http']=True
   else:
    require(not query_review.workflow_complete(q),'Native terminal session rejects new action')
    for index in range(args.steps):
     guard,transport=boundary(directory/('guard-step-'+str(index)))
     q=query_review.active(engine._events(),engine.context());require(q and q['query_id']==descriptor['scope']['search_query_id'] and q['need_id']==descriptor['scope']['need_id'],'Next search query fence')
     state=engine.state();require(not state.in_flight and not state.pending_action and not state.active_action,'Unresolved native state')
     delivered_before=set(state.delivered);prior=fingerprint(engine._events());preview=engine.prepare(admit=False)
     if preview.get('status')!='ready':result['bounded_stop']=preview.get('status');break
     names={b['properties']['action']['const'] for b in preview['manifest']['schema'].get('anyOf',[])};require(names and names<=native.ACTIONS,'Non-Review action offered')
     require(preview['manifest']['dispatch_m6']['query_review']['query_id']==descriptor['scope']['search_query_id'],'Prepared scope differs')
     require(set(engine._state().delivered)==delivered_before,'Preview delivered evidence')
     selected_action=None
     if args.mode=='execute':
      from pipeline_v2.experiments.cm4_r36_runner.action_policy import choose,PolicyBlocked
      committed_history=[e['action'] for e in engine._events()[len(events)+2:] if e['kind']=='action_started']
      try:selected_action=choose(preview,committed_history)
      except PolicyBlocked as exc:
       result['policy_blocker']=dict(candidate_case_id=preview['payload'].get('m6',{}).get('cm_context',{}).get('candidate_id'),reason=str(exc));result['status']='BLOCKED';break
      import jsonschema
      jsonschema.validate(selected_action,preview['manifest']['schema'])
     payload_binding=fingerprint([args.session_id,preview['manifest']['request_id'],preview['payload'],preview['manifest']]);aid=registry.reserve(args.session_id,preview['manifest']['request_id'],payload_binding,search_query_id=q['query_id'],prior_head=prior,input_tokens=preview['input_tokens'],output_tokens=engine.harness.budget.max_output_tokens);folder=directory/'attempts'/aid;folder.mkdir(parents=True,exist_ok=False);save(folder/'prepared.json',preview);save(folder/'prior.json',dict(head=prior,event_count=len(engine._events())) if args.mode else dict(head=prior,events=engine._events()));fault('after_intent')
     current=engine.prepare();require(fingerprint([args.session_id,current['request_id'],current['payload'],current['manifest']])==payload_binding,'Admitted request differs');fault('after_admission')
     require((set(engine._state().delivered)-delivered_before)<={e['ref'] for e in current['manifest']['excerpts']},'Delivery outside admitted excerpts')
     require(base_transport.verify_frozen_request(encode(current['payload']),current['manifest']['schema'],current['manifest']['cm_prompt_spec'])==transport.verify_frozen_request(encode(current['payload']),current['manifest']['schema'],current['manifest']['cm_prompt_spec']),'Fresh transport frozen request differs')
     action=selected_action if selected_action is not None else fixture_action(current,history)
     if args.mock_unready and 'ready' in action['args']:action['args']['ready']=False
     history.append(action['action'])
     import jsonschema
     jsonschema.validate(action,current['manifest']['schema']);cite_negative=None
     for key in ('a_refs','b_refs','identity_refs'):
      if key in action['args']:
       bad=deepcopy(action);bad['args'][key]=['ungranted-offline-fixture-ref']
       try:jsonschema.validate(bad,current['manifest']['schema']);cite_negative=False
       except jsonschema.ValidationError:cite_negative=True
       require(cite_negative,'Ungrantable cite ref was offered');break
     guard.journal=folder/'guard';registry.sending(aid);spec=current['manifest'].get('cm_prompt_spec')
     def send_native(payload,proof):
      reply=transport.send_frozen(payload,current['request_id'],current['manifest']['schema'],spec) if spec is not None else transport.send_structured(payload,current['request_id'],current['manifest']['schema'])
      return dict(status='success',binding=proof,raw_model_reply=reply.action,input_tokens=reply.input_tokens,output_tokens=reply.output_tokens,provider_latency_ms=reply.latency_ms,native_receipt=deepcopy(transport.receipts[-1]))
     m=current['manifest'];guarded=guard.send(payload_bytes=encode(current['payload']),request_id=current['request_id'],schema=m['schema'],spec=spec,admission=dict(engine.state().in_flight,payload_sha256=m['payload_sha256']),source_revision=m['source_revision'],canonical=m['excerpts'],aliases=m['wire_aliases'],sources=engine.store.raw_reader,transport=send_native)
     fault('after_send');guard.authorize_native(guarded,engine,current['request_id']);receipt=dict(attempt_id=aid,session_id=args.session_id,native_request_id=current['request_id'],payload_binding=payload_binding,status='success',received_response=True,unknown=False,request_id=current['request_id'],action=guarded['raw_model_reply'],input_tokens=guarded['input_tokens'],output_tokens=guarded['output_tokens'],latency_ms=guarded['provider_latency_ms'],metadata=deepcopy(guarded['native_receipt']))
     save(folder/'receipt.json',receipt);registry.receive(aid,receipt);fault('after_receipt');native._commit(engine,receipt);fault('after_native_commit');head=fingerprint(engine._events());native_outcome=engine._events()[-1];require(native_outcome.get('kind')=='action_result','Native action result missing');registry.commit(aid,head);fault('after_registry_commit');engine.harness._write=base_native_write;transport.session.close()
     result['rows'].append(dict(attempt_id=aid,native_request_id=current['request_id'],action=action['action'],input_tokens=receipt['input_tokens'],output_tokens=receipt['output_tokens'],excerpts=len(m['excerpts']),native_head=head,native_action_status=native_outcome.get('status'),native_action_reason=native_outcome.get('reason'),delivery_guard_proof=True,ungranted_cite_ref_schema_rejected=cite_negative,offered_actions=sorted(names),delivery_added_refs=len(set(engine._state().delivered)-delivered_before),committed=True))
     save(args.output,result)
     verify_native_action(native_outcome)
     if action['action']=='conclude_search_query':break
   current_state=engine.state();qs=query_review.queries(engine._events(),engine.context()).get(descriptor['scope']['search_query_id']);head=fingerprint(engine._events());concluded=bool(qs and query_review.workflow_complete(qs));pending=bool(current_state.in_flight or current_state.pending_action or current_state.active_action)
   if concluded:registry.finish(args.session_id,descriptor['scope']['search_query_id'],dict(session_id=args.session_id,search_query_id=descriptor['scope']['search_query_id'],native_head=head,query_concluded=True,next_search_admitted=False,native_pending=pending))
   result.update(native_snapshot(engine._events(),descriptor,args.session_id,observation,result.get('policy_blocker')));result['mode']=args.mode or 'legacy'
   result.update(status='BLOCKED' if result.get('status')=='BLOCKED' else 'PASS',query_concluded=concluded,native_pending=pending,stopped_before_next_search=True,final_head=head,active_state='COMPLETE' if concluded else 'ACTIVE_BOUNDED_FIXTURE',final_usage=current_state.usage(),fixture_semantic_labels='Scripted readiness assertion and unresolved citation label exercise protocol only; not model findings or gold')
 except Exception as exc:
  # Any uncertain admitted outcome remains reserved and blocks all dispatch.
  if aid:
   row=next((r for r in registry.status()['attempts'] if r['id']==aid),None)
   if row and row['state'] in ('INTENT','SENDING'):registry.unknown(aid,type(exc).__name__+': '+str(exc),raw_receipt=(deepcopy(transport.receipts[-1]) if 'transport' in locals() and getattr(transport,'receipts',None) else None))
  result.update(status='FAIL' if isinstance(exc,NativeActionRejected) else 'UNKNOWN',error=type(exc).__name__+': '+str(exc),traceback=traceback.format_exc(limit=7))
  if 'engine' in locals():
   try:
    failed_events=engine._events();failed_context=next((e['cm_context'] for e in reversed(failed_events) if 'cm_context' in e),{})
    result.update(native_snapshot(failed_events,descriptor,args.session_id,observation,dict(candidate_case_id=failed_context.get('candidate_id'),reason=result['error'])))
   except Exception as snapshot_error:result['snapshot_error']=str(snapshot_error)
 if 'transport' in locals():transport.session.close()
 result.update(http_mock_calls=http_calls,cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-started,total_worker_cpu_seconds=time.process_time()-ENTRY_CPU,total_worker_wall_seconds=time.perf_counter()-ENTRY_WALL)
 try:
  import ctypes
  class Counters(ctypes.Structure):_fields_=[('cb',ctypes.c_ulong),('PageFaultCount',ctypes.c_ulong),('PeakWorkingSetSize',ctypes.c_size_t),('WorkingSetSize',ctypes.c_size_t),('QuotaPeakPagedPoolUsage',ctypes.c_size_t),('QuotaPagedPoolUsage',ctypes.c_size_t),('QuotaPeakNonPagedPoolUsage',ctypes.c_size_t),('QuotaNonPagedPoolUsage',ctypes.c_size_t),('PagefileUsage',ctypes.c_size_t),('PeakPagefileUsage',ctypes.c_size_t)]
  c=Counters();c.cb=ctypes.sizeof(c);ctypes.windll.kernel32.GetCurrentProcess.restype=ctypes.c_void_p;fn=ctypes.windll.psapi.GetProcessMemoryInfo;fn.argtypes=[ctypes.c_void_p,ctypes.POINTER(Counters),ctypes.c_ulong];require(fn(ctypes.windll.kernel32.GetCurrentProcess(),ctypes.byref(c),c.cb)!=0,'Memory counter unavailable');result['peak_working_set_bytes']=c.PeakWorkingSetSize;result['retained_working_set_bytes']=c.WorkingSetSize
 except Exception:result['peak_working_set_bytes']=None
 save(args.output,result);print(json.dumps(dict(status=result['status'],session_id=args.session_id,http_mock_calls=http_calls)),flush=True)
def main():
 global PROFILE
 try:return _main()
 finally:
  if PROFILE is not None:
   try:PROFILE.close()
   finally:PROFILE=None
if __name__=='__main__':main()
