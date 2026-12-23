"""Read-only native parity witness, one historical namespace per process.
No full payload, raw ledger or credential is written to the report.
"""
import argparse,copy,hashlib,json,os,sqlite3,subprocess,sys,tempfile,time,contextlib
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--session',required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--freeze',type=Path,default=Path(__file__).with_name('BENCH_CODE_FREEZE.json'));args=ap.parse_args();adapter=Path(__file__).resolve().parents[3];root=args.root.resolve();assert root.parent==Path(tempfile.gettempdir()).resolve() and root.name.startswith('r36b1-')
def deny(event,detail):
 if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Parity collector network denied')
sys.addaudithook(deny)
def read(p):return json.loads(Path(p).read_text(encoding='utf8'))
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for chunk in iter(lambda:f.read(4194304),b''):h.update(chunk)
 return h.hexdigest()
catalog=adapter/'pipeline_v2/experiments/cm4_r36_runner/approved.json';assert sha(catalog)=='f63e3c56b7b5d3f23da47579f25e6d662b4fa21e1b6c6f2b2445801485451623';desc=next(d for d in read(catalog) if hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest()==args.session);directory=root/'sessions'/args.session;request=read(directory/'request.json');assert request['runner_descriptor']==desc
runtime=Path(request['runtime_root']).resolve();views={Path('E:/r3b/ex638').resolve():Path('E:/r3b/as638').resolve(),Path('E:/r3b/exa25').resolve():Path('E:/r3b/asa25').resolve()};assert runtime in views and Path(request['assets_root']).resolve()==views[runtime];assert subprocess.check_output(['git','-C',str(runtime),'rev-parse','HEAD'],text=True).strip()==desc['runtime'];sys.path.insert(0,str(runtime));import pipeline_v2,pipeline_v2.experiments
assert Path(pipeline_v2.__file__).resolve().parent.parent==runtime;pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
from pipeline_v2.agent_harness.contracts import encode,fingerprint
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.experiments.context_manager_v2 import query_review,passage_review
from pipeline_v2.experiments.cm4_r36_runner.core import Registry,accounting
TIME_FIELDS={'at_utc','http_elapsed_ms','latency_ms','provider_latency_ms','observed_transport_elapsed_ms','observed_tool_elapsed_ms'}
def norm(v):
 if isinstance(v,dict):return ['mapping',sorted([[norm(k),['VARIABLE_TIMING'] if isinstance(k,str) and k in TIME_FIELDS else norm(w)] for k,w in v.items()],key=lambda pair:json.dumps(pair[0],sort_keys=True,separators=(',',':')))]
 if isinstance(v,list):return ['list',[norm(w) for w in v]]
 if isinstance(v,tuple):return ['tuple',[norm(w) for w in v]]
 if isinstance(v,set):return ['set',sorted([norm(w) for w in v],key=lambda w:json.dumps(w,sort_keys=True,separators=(',',':')))]
 if v is None or type(v) in (str,bool,int,float):return [type(v).__name__,v]
 if hasattr(v,'hexdigest') and hasattr(v,'copy'):return ['opaque_hash',v.name,v.copy().hexdigest()]
 if hasattr(v,'__dict__'):return ['record',type(v).__module__,type(v).__qualname__,norm(vars(v))]
 raise ValueError('Unsupported oracle value '+type(v).__name__)
def semantic_hash(v):
 h=hashlib.sha256();encoder=json.JSONEncoder(sort_keys=True,separators=(',',':'),allow_nan=False)
 for chunk in encoder.iterencode(norm(v)):h.update(chunk.encode())
 return h.hexdigest()
def event_head(rows):
 h=hashlib.sha256(b'[')
 for i,event in enumerate(rows):h.update((b',' if i else b'')+encode(event))
 h.update(b']');return h.hexdigest()
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.status_cache import quiescent
freeze_path=args.freeze.resolve();freeze=read(freeze_path);manifest=read(root/'FIXTURE_MANIFEST.json');assert manifest['code']==freeze['code']==life.code_pins()
assert manifest['sessions']==read(catalog)
assert read(root/'FIXTURE.json')==dict(profile=life.PROFILE,root=str(root),owner=life.owner(),operational_ready=False)
@contextlib.contextmanager
def retired_worker():
 db=sqlite3.connect((root/'worker_owner.sqlite3').as_uri()+'?mode=rw',uri=True,timeout=0)
 try:db.execute('BEGIN EXCLUSIVE');yield
 finally:db.rollback();db.close()
with life.lease(root),quiescent(root),retired_worker():
 started=time.perf_counter();dbfile=directory/'native/events.sqlite3';before=sha(dbfile);db=sqlite3.connect(dbfile.resolve().as_uri()+'?mode=ro',uri=True)
 try:events=[dict(seq=seq,**json.loads(body)) for seq,body in db.execute('SELECT seq,record FROM events ORDER BY seq')]
 finally:db.close()
 assert before==sha(dbfile);assert [e['seq'] for e in events]==list(range(1,len(events)+1));assert sha(directory/'prefix.jsonl')==desc['prefix_sha256']
 with (directory/'prefix.jsonl').open('rb') as stream:
  count=0
  for line in stream:
   if line.strip():assert json.loads(line)==events[count];count+=1
 assert count==desc['prefix_last_seq'];observation=read(directory/'observation.json');assert events[count]['pilot_publication'] is True and events[count]['action_id']==desc['scope']['search_query_id'] and events[count+1]['result']['observation']==observation
 assert hashlib.sha256(json.dumps(observation,sort_keys=True).encode()).hexdigest()==desc['observation_sha256']
 allowed_cases={desc['scope']['query_case_id']}|{h['case_id'] for h in observation['hits']}
 registry=Registry(root/'registry');status=registry.status();attempts=[a for a in status['attempts'] if a['session_id']==args.session];assert all(a['state']=='COMMITTED' for a in attempts);session=next(s for s in status['sessions'] if s['id']==args.session);assert session['head']==event_head(events)
 http_file=directory/'HTTP_MOCK.jsonl';http_rows=[json.loads(line) for line in http_file.read_text().splitlines()] if http_file.exists() else [];http_by_request={v['native_id']:v for v in http_rows};assert len(http_rows)==len(http_by_request)==len(attempts)
 tail=events[count+2:];admissions={e['request_id']:e for e in tail if e['kind']=='request_admitted'};receipts={e['request_id']:e for e in tail if e['kind'] in ('request_result','request_reconciled')};starts={e['action_id']:e for e in tail if e['kind']=='action_started'};ends={e['action_id']:e for e in tail if e['kind']=='action_result'};assert set(admissions)=={a['native_id'] for a in attempts};steps=[];assets=views[runtime];plan=read(directory/'PLAN.json');source_cache={}
 for index,attempt in enumerate(attempts,1):
  rid=attempt['native_id'];admission=admissions[rid];reply=receipts[rid];aid=fingerprint([rid,'action']);end=ends[aid];receipt=json.loads(attempt['receipt']);reserve=json.loads(attempt['reservation']);prepared=read(directory/'attempts'/attempt['id']/'prepared.json');manifest=prepared['manifest'];payload=prepared['payload'];success=read(directory/'attempts'/attempt['id']/'guard.success');guard=success['binding'];sdk=read(directory/'transport/openrouter_requests'/rid/'attempt.json');assert sdk['request_id']==rid and sdk['payload_sha256']==guard['payload_sha256'] and sdk['body_sha256']==fingerprint(sdk['body']);assert http_by_request[rid]['attempt_id']==attempt['id']
  assert admission.get('cm_search_query_id')==desc['scope']['search_query_id'];assert reply['status']=='success' and reply['received_response'] is True;assert starts[aid]['request_id']==rid and starts[aid]['action']==reply['action'] and end['status']=='success';assert receipt['_registry_validated'] is True and receipt['session_id']==args.session and receipt['native_request_id']==rid and receipt['action']==reply['raw_model_reply'] and receipt['metadata']==reply['transport_metadata'];assert receipt['input_tokens']==reply['input_tokens']<=reserve['input_tokens'] and receipt['output_tokens']==reply['output_tokens']<=reserve['output_tokens']
  assert guard['request_id']==rid and guard['payload_sha256']==hashlib.sha256(encode(payload)).hexdigest() and guard['schema_sha256']==fingerprint(manifest['schema']) and guard['canonical_sha256']==fingerprint(manifest['excerpts']) and guard['aliases_sha256']==fingerprint(manifest['wire_aliases']) and guard['spec_sha256']==fingerprint(manifest.get('cm_prompt_spec')) and guard['source_revision']==manifest['source_revision'];assert guard['admission_sha256']==fingerprint(dict(admission,payload_sha256=manifest['payload_sha256']))
  canonical={e['ref']:e for e in manifest['excerpts']};assert len(canonical)==len(manifest['excerpts'])==len(payload['excerpts']);seen=set()
  for wire in payload['excerpts']:
   ref=manifest['wire_aliases'].get(wire['ref'],wire['ref']);record=canonical[ref];assert ref not in seen;seen.add(ref);case=record['case_id'];assert case in allowed_cases and Path(case).name==case;path=(assets/'data/task1_train_files_2026/cases'/case).resolve();assert path.is_relative_to(assets);relative=path.relative_to(assets).as_posix();assert relative in plan['manifest']['files'] and plan['manifest']['files'][relative]['sha256']==record['source_hash']
   if case not in source_cache:source_cache[case]=path.read_bytes()
   raw=source_cache[case];start,finish=record['span_bytes'];assert hashlib.sha256(raw).hexdigest()==record['source_hash'] and raw[start:finish].decode('utf8')==record['text'];assert all(wire[k]==record[k] for k in ('case_id','span_bytes','text'))
  assert seen==set(canonical)
  checkpoint=events[:end['seq']];assert event_head(checkpoint)==attempt['native_head'];state=RunState(copy.deepcopy(checkpoint));context=next((e['cm_context'] for e in reversed(checkpoint) if 'cm_context' in e),{});query=query_review.queries(checkpoint,context).get(desc['scope']['search_query_id']);assert query and query['need_id']==desc['scope']['need_id'];usage=state.usage();steps.append(dict(step=index,native_request_id=rid,registry_attempt_id=attempt['id'],action=reply['action']['action'],wire_sha256=http_by_request[rid]['wire_sha256'],sdk_body_sha256=sdk['body_sha256'],payload_sha256=hashlib.sha256(encode(payload)).hexdigest(),schema_sha256=fingerprint(manifest['schema']),canonical_evidence_sha256=fingerprint(manifest['excerpts']),aliases_sha256=fingerprint(manifest['wire_aliases']),raw_action_sha256=hashlib.sha256(receipt['action'].encode()).hexdigest(),canonical_action_sha256=fingerprint(reply['action']),input_tokens=receipt['input_tokens'],output_tokens=receipt['output_tokens'],reservation=reserve,full_state_semantic_sha256=semantic_hash(vars(state)),context_semantic_sha256=semantic_hash(context),normalized_events_sha256=semantic_hash(checkpoint),current_records_semantic_sha256=semantic_hash(state.current_records),delivered=sorted(state.delivered),current=list(state.current),candidate_conclusions_semantic_sha256=semantic_hash(context.get('candidate_conclusions',{})),usage_semantic_sha256=semantic_hash(usage),native_head=attempt['native_head'],native_action_status=end['status'],all_literal_spans_verified=True,guard_binding_verified=True,event_count=end['seq']))
 http=directory/'HTTP_MOCK.jsonl';assert (len(http.read_text().splitlines()) if http.exists() else 0)==len(attempts);context=next((e['cm_context'] for e in reversed(events) if 'cm_context' in e),{});query=query_review.queries(events,context).get(desc['scope']['search_query_id']);finals=passage_review.conclusions(context,query);old_context=next((e['cm_context'] for e in reversed(events[:count]) if 'cm_context' in e),{})
 for old_query,values in old_context.get('candidate_conclusions',{}).items():
  for case,final in values.items():assert context.get('candidate_conclusions',{}).get(old_query,{}).get(case)==final
 for old_query,final in old_context.get('query_conclusions',{}).items():assert context.get('query_conclusions',{}).get(old_query)==final
 assert query['candidate_ids']==list(dict.fromkeys(h['case_id'] for h in observation['hits']))
 rows=[dict(session_id=args.session,query_case_id=desc['scope']['query_case_id'],search_query_id=desc['scope']['search_query_id'],need_id=desc['scope']['need_id'],variant=desc['variant'],candidate_case_id=case,status='CONCLUDED' if case in finals else 'PENDING',citation_relation=finals.get(case,{}).get('citation_relation')) for case in query['candidate_ids']];assert len(rows)==desc['candidate_visits'];value=dict(profile='R36B2_READ_ONLY_NATIVE_PARITY_WITNESS',status='PASS',session_id=args.session,scope=desc['scope'],variant=desc['variant'],runtime=desc['runtime'],prefix_sha256=desc['prefix_sha256'],prefix_last_seq=count,native_db_sha256=before,steps=steps,candidate_rows=rows,workflow_terminal=bool(query_review.workflow_complete(query)),historical_usage=desc['inherited_usage'],normalization=dict(fields=sorted(TIME_FIELDS),reason='Recorded timestamps and latency-only fields; request/action IDs, source refs, spans, grants, verdict and tokens remain exact'),wall_seconds=time.perf_counter()-started,read_only=True)
 assert before==sha(dbfile) and status==registry.status(), 'Source changed during collection'
 value['provenance']=dict(collector_sha256=sha(Path(__file__)),code_freeze_sha256=sha(freeze_path),code_pins=freeze['code'],root_manifest_sha256=sha(root/'FIXTURE_MANIFEST.json'),root_seal_sha256=sha(root/'FIXTURE_SEAL.json'),stability='COORDINATOR_OPERATION_OWNER_LEASES_HELD_AND_END_DB_REGISTRY_RECHECK')
 args.output.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8');print(json.dumps(dict(status='PASS',session_id=args.session,steps=len(steps),rows=len(rows))))
