"""Independent read-only native-prefix/58-row/receipt reconciliation."""
import argparse,csv,hashlib,json,sqlite3,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key,Registry
from pipeline_v2.agent_harness.contracts import fingerprint,encode

def read(p):return json.loads(p.read_text(encoding='utf8'))
def check(ok,why):
 if not ok:raise ValueError(why)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4194304),b''):h.update(b)
 return h.hexdigest()
def audit(root,matrix):
 root=root.resolve();check(Path(matrix['fixture_root']).resolve()==root and matrix['status']=='BOUNDED_LIFECYCLE_VERIFIED','Matrix root/status differs');check(matrix['code_pins']==read(Path(__file__).with_name('CODE_FREEZE.json'))['code'],'Matrix code differs');check(root.parent==Path(tempfile.gettempdir()).resolve() and root.name.startswith('r36b1-'),'Fixture root required');registry=Registry(root/'registry').status();rows={(r['session_id'],r['candidate_case_id']):r for r in matrix['candidate_rows']};check(len(rows)==len(matrix['candidate_rows'])==58,'58 unique rows');out=[];summaries=[]
 for desc in approved_sessions():
  sid=session_key(desc);d=root/'sessions'/sid;obs=read(d/'observation.json');cases=list(dict.fromkeys(h['case_id'] for h in obs['hits']));check(len(cases)==desc['candidate_visits'] and sha(d/'prefix.jsonl')==desc['prefix_sha256'],'Inventory/prefix differs');path=d/'native/events.sqlite3';before=sha(path);db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True);old={};head_hash=hashlib.sha256(b'[');event_count=0
  try:
   cursor=db.execute('SELECT seq,record FROM events ORDER BY seq')
   with (d/'prefix.jsonl').open('rb') as source:
    for line in source:
     if not line.strip():continue
     expected=json.loads(line);pair=next(cursor,None);check(pair is not None,'Truncated prefix');n,body=pair;actual=dict(seq=n,**json.loads(body));check(actual==expected,'Prefix objects differ');head_hash.update((b',' if event_count else b'')+encode(actual));event_count+=1
     if 'cm_context' in actual:old=actual['cm_context']
   tail=[dict(seq=n,**json.loads(body)) for n,body in cursor]
   for event in tail:head_hash.update((b',' if event_count else b'')+encode(event));event_count+=1
   head_hash.update(b']');native_head=head_hash.hexdigest()
  finally:db.close()
  check(before==sha(path),'Audit changed DB');check([e['kind'] for e in tail[:2]]==['action_started','action_result'] and tail[0]['action_id']==desc['scope']['search_query_id'] and tail[1]['result']['observation']==obs,'Publication differs');ctx=next((e['cm_context'] for e in reversed(tail) if 'cm_context' in e),old);finals=ctx.get('candidate_conclusions',{}).get(desc['scope']['search_query_id'],{});starts={e['action_id']:e for e in tail if e['kind']=='action_started'};ends={e['action_id']:e for e in tail if e['kind']=='action_result'};admitted={e['request_id']:e for e in tail if e['kind']=='request_admitted'};replies={e['request_id']:e for e in tail if e['kind'] in ('request_result','request_reconciled')}
  for query,values in old.get('candidate_conclusions',{}).items():
   for case,value in values.items():check(ctx.get('candidate_conclusions',{}).get(query,{}).get(case)==value,'Historical verdict changed')
  for query,value in old.get('query_conclusions',{}).items():check(ctx.get('query_conclusions',{}).get(query)==value,'Historical query conclusion changed')
  check(obs.get('cm4_passage_review') is True,'Unsupported terminal formula domain')
  session=next(s for s in registry['sessions'] if s['id']==sid);check(session['head']==native_head,'Registry/native head differs')
  summary=next(s for s in matrix['session_summary'] if s['session_id']==sid);check(summary['native_terminal_proof']['native_head']==native_head,'Matrix terminal head differs')
  attempts=[a for a in registry['attempts'] if a['session_id']==sid];check({a['native_id'] for a in attempts}==set(admitted),'Admission set differs')
  for a in attempts:
   rid=a['native_id'];reply=replies.get(rid);receipt=json.loads(a['receipt']);reserve=json.loads(a['reservation']);check(a['state']=='COMMITTED' and reply and reply['status']=='success' and reply.get('received_response') is True,'Uncommitted receipt');check(receipt['_registry_validated'] is True and receipt['session_id']==sid and receipt['native_request_id']==rid,'Receipt scope differs');check(reply['input_tokens']==receipt['input_tokens']<=reserve['input_tokens'] and reply['output_tokens']==receipt['output_tokens']<=reserve['output_tokens'],'Usage differs');check(reply.get('raw_model_reply')==receipt['action'] and reply.get('transport_metadata')==receipt['metadata'],'Receipt content differs');aid=fingerprint([rid,'action']);check(aid in starts and ends[aid]['status']=='success','Native action failed');check(starts[aid]['action']==reply['action'] and starts[aid]['request_id']==rid,'Native action binding differs');check(admitted[rid].get('cm_search_query_id')==desc['scope']['search_query_id'],'Request beyond scope')
  h=d/'HTTP_MOCK.jsonl';check((len(h.read_text(encoding='utf8').splitlines()) if h.exists() else 0)==len(attempts),'HTTP count differs')
  for case in cases:
   row=rows[(sid,case)];check(all(row[k]==desc['scope'][k] for k in ('query_case_id','search_query_id','need_id')) and row['variant']==desc['variant'],'Row binding differs');final=finals.get(case);check(row['proof']['native_head']==native_head,'Row proof head differs');check(row['native_case_done']==bool(final),'Row native done differs')
   if final:
    check(row['status']=='CONCLUDED' and final['need_id']==desc['scope']['need_id'] and final['query_id']==desc['scope']['search_query_id'],'Wrong conclusion scope');check(final['action_id'] in starts and ends[final['action_id']]['status']=='success','Conclusion lacks new successful action');check(row['proof']['action_id']==final['action_id'] and row['citation_relation']==final.get('citation_relation'),'Row final proof/label differs');check(starts[final['action_id']]['action']['action']=='conclude_candidate','Final action differs')
   else:
    check(row['status'] in ('PENDING','BLOCKED'),'Unproved final/skip')
    if row['status']=='BLOCKED':check(bool(row.get('reason')) and bool(row.get('proof',{}).get('native_head')),'Unproved blocker')
   out.append(dict(row,runtime=desc['runtime'],prefix_last_seq=desc['prefix_last_seq'],native_final_action_id=final.get('action_id') if final else None,independent_status='PASS'))
  session=next(s for s in registry['sessions'] if s['id']==sid);qfinal=ctx.get('query_conclusions',{}).get(desc['scope']['search_query_id']);complete=bool(qfinal and set(cases)<=set(finals) and not qfinal.get('remaining_source_need','').strip());check((session['state']=='COMPLETE')==complete,'Terminal state differs');summaries.append(dict(session_id=sid,scope=desc['scope'],variant=desc['variant'],native_complete=complete,candidates=len(cases),concluded=len(finals),requests=len(attempts),native_db_sha256=before,status='PASS'))
 return dict(status='PASS',profile='INDEPENDENT_NATIVE_LIFECYCLE_AND_58_ROW_WITNESS',sessions=summaries,candidate_rows=out,source_prefix_objects_exact=True,historical_conclusions_preserved=True,read_only=True)
if __name__=='__main__':
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--matrix',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();v=audit(a.root,read(a.matrix));a.output.write_text(json.dumps(v,indent=2)+'\n',encoding='utf8',newline='\n')
 with a.output.with_suffix('.csv').open('w',encoding='utf8',newline='') as f:
  rows=[dict(r,proof=json.dumps(r['proof'],sort_keys=True)) for r in v['candidate_rows']];w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
 print(json.dumps(dict(status=v['status'],sessions=len(v['sessions']),candidate_rows=len(v['candidate_rows']))))
