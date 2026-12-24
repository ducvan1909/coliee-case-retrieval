"""Path-scoped timestamp normalization with verified derived-hash recomputation.
No Engine, inference, native actions or mutable source writes. New outputs only.
"""
import argparse,copy,hashlib,json,sqlite3,subprocess,sys,contextlib,ast,datetime,math,re,csv,os
from pathlib import Path
sys.dont_write_bytecode=True # No historical __pycache__ writes, even without -B.
SUPPORTED_COLLECTOR_SHA256='7f16778c7db0e54516b76e67bd2de3076a795e1bf8cb410c832b834a6d9c2b10'
CATALOG_SHA256='f63e3c56b7b5d3f23da47579f25e6d662b4fa21e1b6c6f2b2445801485451623'
TIME_EVENT={'at_utc'}
EVENT_KINDS={'action_started','action_result','request_admitted','request_result','request_reconciled','transport_error'}
TIME_TRANSPORT={'http_elapsed_ms','latency_ms','provider_latency_ms'}
def encode(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def fp(v):return hashlib.sha256(encode(v)).hexdigest()
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def require(ok,why):
 if not ok:raise ValueError(why)
def git(repo,commit,path):return subprocess.check_output(['git','-C',str(repo),'show',commit+':'+path],stderr=subprocess.DEVNULL)
def timestamp_event(event):
 result=copy.deepcopy(event)
 for k in TIME_EVENT:
  if event.get('kind') in EVENT_KINDS and k in result:
   value=result[k];require(type(value) is str,'Invalid timestamp type');parsed=datetime.datetime.fromisoformat(value.replace('Z','+00:00'));require(parsed.tzinfo is not None,'Timestamp lacks timezone');result[k]='NORMALIZED_EVENT_TIME'
 for k in TIME_TRANSPORT:
  if event.get('kind') in ('request_result','request_reconciled','transport_error') and k in result:
   value=result[k];require(value is None or type(value) in (int,float) and math.isfinite(value) and value>=0,'Invalid latency type/value');result[k]=None
 metadata=result.get('transport_metadata')
 if event.get('kind') in ('request_result','request_reconciled','transport_error') and isinstance(metadata,dict):
  for k in TIME_TRANSPORT:
   if k in metadata:
    value=metadata[k];require(value is None or type(value) in (int,float) and math.isfinite(value) and value>=0,'Invalid metadata latency');metadata[k]=None
 return result
def normalize_chain(events,targets,prefix_count):
 """Targets map admission seq to separately verified manifest+payload."""
 require([e['seq'] for e in events]==list(range(1,len(events)+1)),'Event sequence discontinuous');expected={e['seq'] for e in events if e['seq']>prefix_count and e.get('kind')=='request_admitted'};require(set(targets)==expected,'Target admission coverage differs');normalized=[];trace=[]
 for event in events:
  current=copy.deepcopy(event) if event['seq']<=prefix_count else timestamp_event(event)
  if event['seq'] in targets:
   manifest,payload=targets[event['seq']];before=events[:event['seq']-1]
   require(event['seq']>prefix_count and manifest['source_revision']==fp(before),'Source revision is not actual request prefix')
   require(manifest['request_id']==event['request_id'] and fp(manifest)==event['cm_manifest_sha256'],'Raw admission manifest proof differs')
   require(manifest['payload_sha256']==fp(payload)==hashlib.sha256(event['payload'].encode('utf8')).hexdigest() and json.loads(event['payload'])==payload,'Raw payload proof differs')
   rewritten=copy.deepcopy(manifest);rewritten['source_revision']=fp(normalized)
   current['cm_manifest_sha256']=fp(rewritten)
   trace.append(dict(seq=event['seq'],request_id=event['request_id'],raw_prefix_sha256=fp(before),normalized_prefix_sha256=rewritten['source_revision'],normalized_source_revision=rewritten['source_revision'],raw_manifest_sha256=fp(manifest),normalized_manifest_sha256=fp(rewritten),raw_source_revision=manifest['source_revision']))
  normalized.append(current)
 return normalized,trace
@contextlib.contextmanager
def locked(root):
 connections=[]
 try:
  for name in ('coordinator','worker_operation','worker_owner'):
   db=sqlite3.connect((root/(name+'.sqlite3')).as_uri()+'?mode=rw',uri=True,timeout=0);connections.append(db);db.execute('BEGIN EXCLUSIVE')
  yield
 finally:
  for db in reversed(connections):db.rollback();db.close()
def physical(path,base):
 path=Path(path);require(path.resolve().is_relative_to(Path(base).resolve()),'Artifact path escapes source root')
 for item in [path,*list(path.parents)[:len(path.parts)-len(Path(base).parts)]]:require(not item.is_symlink() and not (hasattr(item,'is_junction') and item.is_junction()),'Source link forbidden')
 return path

def registry_view(root):
 db=sqlite3.connect((root/'registry/registry.sqlite3').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
 try:return {table:[dict(row) for row in db.execute('SELECT * FROM '+table+' ORDER BY rowid')] for table in ('metadata','sessions','attempts')}
 finally:db.close()

def verify_step(step,index,attempt,events,directory,assets,plan,sid,allowed_cases=None):
 rid=attempt['native_id'];require(attempt['id']==fp([sid,rid]),'Registry attempt identity differs')
 require(step['step']==index and step['native_request_id']==rid and step['registry_attempt_id']==attempt['id'],'Witness step identity differs')
 folder=physical(directory/'attempts'/attempt['id'],directory);prepared=read(folder/'prepared.json');m=prepared['manifest'];payload=prepared['payload'];receipt=json.loads(attempt['receipt']);reserve=json.loads(attempt['reservation'])
 require(receipt.get('_registry_validated') is True and receipt['session_id']==sid and receipt['native_request_id']==rid and receipt['attempt_id']==attempt['id'],'Registry receipt identity differs')
 require(receipt['status']=='success' and receipt['received_response'] is True and receipt['unknown'] is False,'Registry receipt outcome differs')
 require(receipt['payload_binding']==attempt['payload_binding']==fp([sid,rid,payload,m]),'Registry payload binding differs')
 require(read(folder/'receipt.json')=={k:v for k,v in receipt.items() if k!='_registry_validated'},'Saved receipt differs')
 require(step['reservation']==reserve and step['input_tokens']==receipt['input_tokens'] and step['output_tokens']==receipt['output_tokens'],'Usage/reservation differs')
 require(all(type(receipt[k]) is int and 0<=receipt[k]<=reserve[k] for k in ('input_tokens','output_tokens')),'Receipt exceeds reservation')
 admissions=[e for e in events if e['kind']=='request_admitted' and e.get('request_id')==rid];require(len(admissions)==1,'Native admission not unique');admission=admissions[0]
 require(reserve['input_tokens']==prepared['input_tokens']==admission['admitted_input_tokens'] and reserve['output_tokens']==admission['output_token_cap'],'Reservation differs from native admitted budget')
 next_admission=next((e['seq'] for e in events if e['seq']>admission['seq'] and e['kind']=='request_admitted'),len(events)+1)
 window=[e for e in events if admission['seq']<e['seq']<next_admission];aid=fp([rid,'action'])
 starts=[e for e in window if e['kind']=='action_started' and e.get('request_id')==rid and e.get('action_id')==aid];require(len(starts)==1,'Native action start differs')
 ends=[e for e in window if e['kind']=='action_result' and e.get('action_id')==aid and e['seq']>starts[0]['seq']];require(len(ends)==1 and ends[0]['status']=='success' and ends[0]['seq']==step['event_count'],'Native action endpoint differs')
 results=[e for e in window if e['kind'] in ('request_result','request_reconciled') and e.get('request_id')==rid];require(len(results)==1,'Native receipt differs');result=results[0]
 require(result['status']=='success' and result['received_response'] is True and all(result[k]==receipt[k] for k in ('input_tokens','output_tokens')),'Native receipt outcome/accounting differs')
 require(result['raw_model_reply']==receipt['action'] and result['transport_metadata']==receipt['metadata'] and starts[0]['action']==result['action'] and step['canonical_action_sha256']==fp(result['action']) and step['raw_action_sha256']==hashlib.sha256(receipt['action'].encode()).hexdigest() and step['action']==result['action']['action'],'Action proof differs')
 require(read(physical(directory/'native'/admission['cm_manifest_path'],directory/'native'))==m and m['request_id']==rid and fp(m)==admission['cm_manifest_sha256'],'Saved manifest differs')
 require(m['payload_sha256']==fp(payload)==hashlib.sha256(admission['payload'].encode('utf8')).hexdigest() and json.loads(admission['payload'])==payload and m['schema_sha256']==fp(m['schema']) and m['excerpts_sha256']==fp(m['excerpts']),'Manifest derived hash differs')
 require(all(step[k]==v for k,v in dict(payload_sha256=fp(payload),schema_sha256=fp(m['schema']),canonical_evidence_sha256=fp(m['excerpts']),aliases_sha256=fp(m['wire_aliases'])).items()),'Witness payload/evidence/grant hash differs')
 guard=read(folder/'guard.success')['binding'];sdk=read(physical(directory/'transport/openrouter_requests'/rid/'attempt.json',directory))
 require(sdk['request_id']==rid and sdk['body_sha256']==fp(sdk['body'])==step['sdk_body_sha256'] and sdk['payload_sha256']==guard['payload_sha256']==fp(payload),'SDK payload proof differs')
 expected_guard=dict(request_id=rid,spec_sha256=fp(m.get('cm_prompt_spec')),admission_sha256=fp(dict(admission,payload_sha256=m['payload_sha256'])),source_revision=m['source_revision'],schema_sha256=fp(m['schema']),canonical_sha256=fp(m['excerpts']),aliases_sha256=fp(m['wire_aliases']))
 require(all(guard.get(k)==v for k,v in expected_guard.items()),'Guard admission/evidence/grant proof differs')
 http=[json.loads(line) for line in (directory/'HTTP_MOCK.jsonl').read_bytes().splitlines() if line.strip()];require(len(http)==len({row['native_id'] for row in http}),'Duplicate HTTP request proof');matches=[r for r in http if r['native_id']==rid];require(len(matches)==1 and matches[0]['attempt_id']==attempt['id'] and matches[0]['wire_sha256']==step['wire_sha256'],'HTTP proof differs')
 canonical={e['ref']:e for e in m['excerpts']};require(len(canonical)==len(m['excerpts'])==len(payload['excerpts']),'Evidence inventory differs');seen=set()
 for wire in payload['excerpts']:
  ref=m['wire_aliases'].get(wire['ref'],wire['ref']);require(ref not in seen and ref in canonical,'Duplicate or unknown evidence');seen.add(ref);record=canonical[ref];case=record['case_id'];require(Path(case).name==case and (allowed_cases is None or case in allowed_cases),'Invalid or out-of-scope source case')
  source=physical(assets/'data/task1_train_files_2026/cases'/case,assets);raw=source.read_bytes();start,end=record['span_bytes'];require(type(start) is int and type(end) is int and 0<=start<end<=len(raw),'Invalid byte span')
  require(hashlib.sha256(raw).hexdigest()==record['source_hash']==plan['manifest']['files'][source.relative_to(assets).as_posix()]['sha256'] and raw[start:end].decode('utf8')==record['text'] and all(wire[k]==record[k] for k in ('case_id','span_bytes','text')),'Literal evidence/span differs')
 require(seen==set(canonical),'Missing canonical evidence')
 return admission

def collect(args):
 def deny(event,_):
  if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Offline verification network denied')
 sys.addaudithook(deny);require(args.output.resolve().parent==Path(__file__).resolve().parent or args.output.resolve().is_relative_to(Path(__file__).resolve().parent),'Output must stay in new correction directory');root=args.root.resolve();repo=args.source_repo.resolve();witness_bytes=args.witness.read_bytes();freeze_bytes=args.freeze.read_bytes();witness=json.loads(witness_bytes);freeze=json.loads(freeze_bytes);tool_hash=sha(__file__);source=freeze['source_commit'];sid=witness['session_id'];directory=root/'sessions'/sid
 require(not args.output.exists(),'New output required');require(bool(re.fullmatch(r'[0-9a-f]{40}',source)),'Full source commit required');require(subprocess.check_output(['git','-C',str(repo),'rev-parse',source+'^{commit}'],text=True).strip()==source,'Git commit differs')
 tracked=subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','--name-only',source,'pipeline_v2/experiments/cm4_r36_runner']).decode().splitlines()
 base_paths=('pipeline_v2/experiments/cm4_r32_multiworker/vendor/cm4_r32_pilot/native.py','pipeline_v2/experiments/cm4_r32_multiworker/vendor/cm4_r32_pilot/native_factory.py','pipeline_v2/experiments/cm4_r32_multiworker/vendor/cm4_r32_pilot/core.py','pipeline_v2/experiments/cm4_r32_runtime_compat/delivery_guard.py','pipeline_v2/experiments/cm4_r32_runtime_compat/openrouter_guard.py','pipeline_v2/experiments/cm4_r36_replay/engine_probe.py','pipeline_v2/experiments/cm4_r36_replay/observations.py','pipeline_v2/experiments/cm4_r36_replay/preflight.py','pipeline_v2/experiments/cm4_r36_replay/checks.py')
 expected_keys={Path(n).name for n in tracked if n.endswith('.py') or n.endswith('/approved.json')}|{'base_adapter/'+n for n in base_paths};require(set(freeze['code'])==expected_keys,'Incomplete or extra frozen code inventory')
 for name,expected in freeze['code'].items():
  path=name.removeprefix('base_adapter/') if name.startswith('base_adapter/') else 'pipeline_v2/experiments/cm4_r36_runner/'+name
  require(hashlib.sha256(git(repo,source,path)).hexdigest()==expected,'Git source pin differs')
 provenance=witness['provenance'];collector='pipeline_v2/reviews/cm4_r36b_2_runner/collect_native_session.py'
 collector_bytes=git(repo,source,collector);require(provenance['collector_sha256']==hashlib.sha256(collector_bytes).hexdigest()==SUPPORTED_COLLECTOR_SHA256,'Untrusted old collector provenance')
 tree=ast.parse(collector_bytes);functions=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.Assign)) and (isinstance(n,ast.FunctionDef) and n.name in ('norm','semantic_hash','event_head') or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='TIME_FIELDS' for t in n.targets))];legacy=dict(hashlib=hashlib,json=json,encode=encode);exec(compile(ast.Module(body=functions,type_ignores=[]),'frozen_collector_functions','exec'),legacy)
 require(provenance['code_pins']==freeze['code'] and provenance['code_freeze_sha256']==sha(args.freeze) and provenance.get('stability')=='COORDINATOR_OPERATION_OWNER_LEASES_HELD_AND_END_DB_REGISTRY_RECHECK','Witness freeze/stability differs')
 catalog_bytes=git(repo,source,'pipeline_v2/experiments/cm4_r36_runner/approved.json');require(hashlib.sha256(catalog_bytes).hexdigest()==CATALOG_SHA256,'Unsupported catalog');catalog=json.loads(catalog_bytes);desc=next(d for d in catalog if fp(d)==sid);request=read(directory/'request.json');runtime=Path(request['runtime_root']).resolve();assets=Path(request['assets_root']).resolve();views={Path('E:/r3b/ex638').resolve():Path('E:/r3b/as638').resolve(),Path('E:/r3b/exa25').resolve():Path('E:/r3b/asa25').resolve()}
 require(runtime in views and assets==views[runtime] and request['runner_descriptor']==desc and request['runtime_commit']==desc['runtime'],'Runtime/request descriptor differs')
 require(subprocess.check_output(['git','-C',str(runtime),'rev-parse','HEAD'],text=True).strip()==desc['runtime'],'Historical runtime HEAD differs')
 with locked(root):
  physical(root,root);
  for item in root.rglob('*'):physical(item,root)
  stable={str(item):sha(item) for item in (root/'FIXTURE.json',root/'FIXTURE_MANIFEST.json',root/'FIXTURE_SEAL.json',root/'FIXTURE_PREFLIGHT.json',root/'registry/REGISTRY_IDENTITY.json')};fixture_manifest=read(root/'FIXTURE_MANIFEST.json');marker=read(root/'FIXTURE.json');owner=next(csv.reader(subprocess.check_output(['whoami','/user','/fo','csv','/nh'],text=True,encoding='utf8').splitlines()))[-1] if os.name=='nt' else str(os.getuid());require(marker==dict(profile='CM4_R36B1_OFFLINE_FIXTURE',root=str(root),owner=owner,operational_ready=False),'Fixture ownership binding differs');require(fixture_manifest['root']==str(root) and fixture_manifest['owner']==owner and fixture_manifest['sessions']==catalog and fixture_manifest['operational_ready'] is False,'Fixture manifest binding differs');require(read(root/'FIXTURE_SEAL.json')==dict(profile='CM4_R36B1_OFFLINE_FIXTURE',manifest_sha256=sha(root/'FIXTURE_MANIFEST.json'),preflight_sha256=sha(root/'FIXTURE_PREFLIGHT.json'),operational_ready=False),'Fixture seal binding differs');registry_before=registry_view(root);require(all(a['state']=='COMMITTED' for a in registry_before['attempts']),'Other session unresolved');require(next(row for row in registry_before['sessions'] if row['id']==sid)['head']==witness['steps'][-1]['native_head'],'Registry session head differs');manifest=read(root/'FIXTURE_MANIFEST.json');require(manifest['code']==freeze['code'] and sha(root/'FIXTURE_MANIFEST.json')==provenance['root_manifest_sha256'] and sha(root/'FIXTURE_SEAL.json')==provenance['root_seal_sha256'],'Root provenance drift')
  for relative,expected in manifest['inputs'].items():
   path=physical(root/relative,root);require(sha(path)==expected,'Immutable input drift')
  prefix_raw=physical(directory/'prefix.jsonl',root).read_bytes();prefix=[json.loads(line) for line in prefix_raw.splitlines() if line.strip()];require(hashlib.sha256(prefix_raw).hexdigest()==desc['prefix_sha256'] and len(prefix)==desc['prefix_last_seq'],'Untrusted historical prefix before import')
  plan=read(directory/'PLAN.json');require(plan==prefix[0]['config']['cm23']['run_binding']['local_plan'],'PLAN not bound to trusted prefix')
  runtime_pins={}
  for relative,expected in plan['manifest']['code'].items():
   code_path=physical(runtime/relative,runtime);require(sha(code_path)==expected,'Historical runtime code drift');runtime_pins[str(code_path)]=expected
  sys.path.insert(0,str(runtime));from pipeline_v2.agent_harness.ledger import RunState
  require(Path(sys.modules[RunState.__module__].__file__).resolve().is_relative_to(runtime),'Reducer imported from wrong checkout')
  from pipeline_v2.experiments.context_manager_v2 import query_review,passage_review
  database=directory/'native/events.sqlite3';require(not Path(str(database)+'-wal').exists() and not Path(str(database)+'-journal').exists(),'Native uncheckpointed journal is unsupported');before=sha(database);require(before==witness['native_db_sha256'],'Witness database drift');db=sqlite3.connect(database.as_uri()+'?mode=ro',uri=True)
  try:events=[dict(seq=n,**json.loads(body)) for n,body in db.execute('SELECT seq,record FROM events ORDER BY seq')]
  finally:db.close()
  require(events[:len(prefix)]==prefix and sha(directory/'prefix.jsonl')==desc['prefix_sha256'],'Historical prefix drift')
  require(len(events)==witness['steps'][-1]['event_count'] and fp(events)==witness['steps'][-1]['native_head'],'Unbound ledger tail or whole native head differs')
  require([e['seq'] for e in events]==list(range(1,len(events)+1)),'Native sequence discontinuous');observation=read(directory/'observation.json');require(events[len(prefix)]['pilot_publication'] is True and events[len(prefix)]['action_id']==desc['scope']['search_query_id'] and events[len(prefix)+1]['result']['observation']==observation,'Publication observation differs');require(hashlib.sha256(json.dumps(observation,sort_keys=True).encode()).hexdigest()==desc['observation_sha256'],'Observation digest differs');allowed_cases={desc['scope']['query_case_id']}|{h['case_id'] for h in observation['hits']}
  reg=sqlite3.connect((root/'registry/registry.sqlite3').as_uri()+'?mode=ro',uri=True);reg.row_factory=sqlite3.Row
  try:attempts=[dict(r) for r in reg.execute('SELECT * FROM attempts WHERE session_id=? ORDER BY rowid',(sid,))]
  finally:reg.close()
  require([step['step'] for step in witness['steps']]==list(range(1,len(attempts)+1)),'Old step order differs');require(len(attempts)==len(witness['steps']) and all(a['state']=='COMMITTED' for a in attempts),'Attempt inventory differs');targets={}
  for index,(step,attempt) in enumerate(zip(witness['steps'],attempts),1):
   verify_step(step,index,attempt,events,directory,assets,plan,sid,allowed_cases)
   rid=attempt['native_id'];folder=directory/'attempts'/attempt['id'];prepared=read(folder/'prepared.json');m=prepared['manifest'];payload=prepared['payload'];receipt=json.loads(attempt['receipt']);admissions=[e for e in events[len(prefix)+2:] if e.get('kind')=='request_admitted' and e.get('request_id')==rid];require(len(admissions)==1,'Target admission not unique');admission=admissions[0]
   require(read(directory/'native'/admission['cm_manifest_path'])==m and m['request_id']==rid and fp(m['schema'])==m['schema_sha256'] and fp(m['excerpts'])==m['excerpts_sha256'],'Manifest source proof differs')
   require(receipt['_registry_validated'] and receipt['session_id']==sid and receipt['native_request_id']==rid and fp([sid,rid,payload,m])==attempt['payload_binding']==receipt['payload_binding'],'Receipt payload binding differs')
   require(step['payload_sha256']==fp(payload) and step['canonical_evidence_sha256']==fp(m['excerpts']) and step['aliases_sha256']==fp(m['wire_aliases']) and step['schema_sha256']==fp(m['schema']),'Old witness payload/evidence/grants differs')
   guard=read(folder/'guard.success')['binding'];require(guard['source_revision']==m['source_revision'] and guard['payload_sha256']==fp(payload) and guard['schema_sha256']==fp(m['schema']) and guard['canonical_sha256']==fp(m['excerpts']) and guard['aliases_sha256']==fp(m['wire_aliases']),'Guard proof differs')
   require(admission.get('cm_search_query_id')==desc['scope']['search_query_id'],'Admission search query differs');prior=read(folder/'prior.json');require(prior['event_count']==admission['seq']-1 and prior['head']==fp(events[:admission['seq']-1]),'Prior prefix proof differs');targets[admission['seq']]=(m,payload)
  normalized,trace=normalize_chain(events,targets,len(prefix));steps=[]
  for step in witness['steps']:
   end=step['event_count'];raw=events[:end];norm=normalized[:end];require(fp(raw)==step['native_head'],'Old checkpoint native head differs');raw_state=RunState(copy.deepcopy(raw));require(legacy['semantic_hash'](raw)==step['normalized_events_sha256'] and legacy['semantic_hash'](vars(raw_state))==step['full_state_semantic_sha256'],'Old witness semantic hashes differ from raw source');context=next((e['cm_context'] for e in reversed(raw) if 'cm_context' in e),{});observed=dict(context_semantic_sha256=legacy['semantic_hash'](context),current_records_semantic_sha256=legacy['semantic_hash'](raw_state.current_records),delivered=sorted(raw_state.delivered),current=list(raw_state.current),candidate_conclusions_semantic_sha256=legacy['semantic_hash'](context.get('candidate_conclusions',{})),usage_semantic_sha256=legacy['semantic_hash'](raw_state.usage()),native_action_status=raw[-1]['status'],all_literal_spans_verified=True,guard_binding_verified=True);require(all(k in step and step[k]==v for k,v in observed.items()),'Old witness state/grant/verdict/accounting fields differ');state=RunState(copy.deepcopy(norm));steps.append(dict(step=step['step'],native_request_id=step['native_request_id'],registry_attempt_id=step['registry_attempt_id'],event_count=end,raw_events_sha256=fp(raw),raw_full_state_v2_sha256=state_hash(vars(raw_state)),normalized_events_v2_sha256=fp(norm),full_state_v2_sha256=state_hash(vars(state)),legacy_full_state_sha256=step['full_state_semantic_sha256'],legacy_events_sha256=step['normalized_events_sha256']))
  context=next((e['cm_context'] for e in reversed(events) if 'cm_context' in e),{});query=query_review.queries(events,context).get(desc['scope']['search_query_id']);require(query and query['need_id']==desc['scope']['need_id'] and query['candidate_ids']==list(dict.fromkeys(h['case_id'] for h in observation['hits'])),'Final query scope/candidate order differs');finals=passage_review.conclusions(context,query);rows=[dict(session_id=sid,query_case_id=desc['scope']['query_case_id'],search_query_id=desc['scope']['search_query_id'],need_id=desc['scope']['need_id'],variant=desc['variant'],candidate_case_id=case,status='CONCLUDED' if case in finals else 'PENDING',citation_relation=finals.get(case,{}).get('citation_relation')) for case in query['candidate_ids']];require(rows==witness['candidate_rows'] and len(rows)==desc['candidate_visits'] and len({r['candidate_case_id'] for r in rows})==len(rows) and bool(query_review.workflow_complete(query))==witness['workflow_terminal'],'Final candidate/verdict inventory differs')
  require(registry_view(root)==registry_before and all(sha(Path(name))==value for name,value in stable.items()) and sha(database)==before,'Source changed during collection')
  for relative,expected in manifest['inputs'].items():require(sha(physical(root/relative,root))==expected,'Input changed during collection')
  require(all(sha(physical(Path(name),runtime))==value for name,value in runtime_pins.items()),'Historical runtime code changed during verification');require(subprocess.check_output(['git','-C',str(runtime),'rev-parse','HEAD'],text=True).strip()==desc['runtime'],'Runtime HEAD changed during verification')
 require(args.witness.read_bytes()==witness_bytes and args.freeze.read_bytes()==freeze_bytes and sha(__file__)==tool_hash,'Input witness/freeze/tool changed during verification')
 result=dict(profile='DERIVED_HASH_PARITY_V2_WITNESS',status='PASS',session_id=sid,scope=desc['scope'],variant=desc['variant'],runtime=desc['runtime'],prefix_sha256=desc['prefix_sha256'],prefix_last_seq=desc['prefix_last_seq'],steps=steps,trace=trace,old_witness_sha256=hashlib.sha256(witness_bytes).hexdigest(),old_witness_object_sha256=fp(witness),freeze_sha256=hashlib.sha256(freeze_bytes).hexdigest(),source_commit=source,tool_sha256=tool_hash,candidate_rows=witness['candidate_rows'],normalization='EVENT_TOPLEVEL_at_utc_AND_KNOWN_TRANSPORT_LATENCY_ONLY; derived source_revision/manifest hashes recomputed; historical manifest hashes unchanged',operational_ready=False)
 with args.output.open('x',encoding='utf8') as stream:json.dump(result,stream,ensure_ascii=False,indent=2)
def state_hash(value):
 if isinstance(value,dict):return fp(['map',sorted([[state_hash(k),state_hash(v)] for k,v in value.items()])])
 if isinstance(value,(list,tuple)):return fp([type(value).__name__,[state_hash(v) for v in value]])
 if isinstance(value,set):return fp(['set',sorted(state_hash(v) for v in value)])
 if value is None or type(value) in (str,int,bool,float):return fp([type(value).__name__,value])
 if hasattr(value,'__dict__'):return fp([type(value).__module__,type(value).__qualname__,state_hash(vars(value))])
 raise ValueError('Unsupported reducer state value')
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,required=True);parser.add_argument('--witness',type=Path,required=True);parser.add_argument('--freeze',type=Path,required=True);parser.add_argument('--source-repo',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);collect(parser.parse_args())
if __name__=='__main__':main()
