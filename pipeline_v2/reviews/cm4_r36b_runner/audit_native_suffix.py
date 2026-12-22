"""Independent read-only SQLite/prefix/registry witness for retained R3.6b fixtures."""
import argparse,hashlib,json,sqlite3,sys,tempfile,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key,Registry

def load(p):return json.loads(p.read_text(encoding='utf8'))
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4194304),b''):h.update(b)
 return h.hexdigest()
def require(ok,why):
 if not ok:raise ValueError(why)
def audit(root,require_six=True):
 root=Path(root).resolve();require(root.is_relative_to(Path(tempfile.gettempdir()).resolve()) and root.name.startswith('r36b-native-'),'Only retained fixture roots')
 registry=Registry(root/'registry').status();attempts={r['id']:r for r in registry['attempts']};approved={session_key(s):s for s in approved_sessions()};rows=[];inodes=[]
 for directory in sorted(p for p in root.iterdir() if p.is_dir() and p.name.isdigit()):
  request=load(directory/'request.json');result=load(directory/'RUNNER_RESULT.json');sid=result['session_id'];desc=approved[sid];require(request['runner_descriptor']==desc,'Descriptor changed');before=digest(directory/'native/events.sqlite3');require(digest(directory/'prefix.jsonl')==desc['prefix_sha256'],'Original byte prefix differs');last=desc['prefix_last_seq'];observation=load(directory/'observation.json');initial_context={}
  db=sqlite3.connect((directory/'native/events.sqlite3').as_uri()+'?mode=ro',uri=True)
  try:
   cursor=db.execute('SELECT seq,record FROM events ORDER BY seq')
   with (directory/'prefix.jsonl').open('rb') as source:
    for raw in source:
     if not raw.strip():continue
     original=json.loads(raw);record=next(cursor,None);require(record is not None,'Native prefix truncated');seq,body=record;actual=dict(seq=seq,**json.loads(body));require(actual==original,'Prefix objects differ')
     if 'cm_context' in actual:initial_context=actual['cm_context']
   tail=[dict(seq=seq,**json.loads(body)) for seq,body in cursor]
  finally:db.close()
  require([r['kind'] for r in tail[:2]]==['action_started','action_result'] and tail[0]['action_id']==desc['scope']['search_query_id'] and tail[1]['result']['observation']==observation,'Locked publication binding differs')
  require(len(tail)==2+4*len(result['rows']),'Unexpected native suffix length');witnesses=[]
  for index,step in enumerate(result['rows']):
   admission,reply,started,finished=tail[2+index*4:6+index*4];require([e['kind'] for e in (admission,reply,started,finished)]==['request_admitted','request_result','action_started','action_result'],'Request lifecycle differs')
   native=step['native_request_id'];reg=attempts[step['attempt_id']];receipt=json.loads(reg['receipt']);require(reg['session_id']==sid and reg['native_id']==native and reg['state']=='COMMITTED','Registry attempt differs');require(admission['request_id']==reply['request_id']==started['request_id']==native and started['action_id']==finished['action_id'],'Native IDs differ');require(admission.get('retry_of') is None,'Unexpected native retry');require(reply.get('received_response') is True and reply['status']=='success','Native receipt missing');require(reply['input_tokens']==receipt['input_tokens']==step['input_tokens'] and reply['output_tokens']==receipt['output_tokens']==step['output_tokens'],'Usage binding differs');require(finished['status'] in ('success','duplicate') and step['native_action_status']==finished['status'],'Native action not successful')
   require(started['action']['action']==step['action'],'Action name differs');context=finished.get('cm_context',{})
   for old_query,old_values in initial_context.get('candidate_conclusions',{}).items():require(context.get('candidate_conclusions',{}).get(old_query)==old_values,'Historical conclusions changed')
   witnesses.append(dict(attempt_id=step['attempt_id'],native_request_id=native,seqs=[e['seq'] for e in (admission,reply,started,finished)],action=step['action'],action_status=finished['status'],input_tokens=reply['input_tokens'],output_tokens=reply['output_tokens'],scope=desc['scope'],received_response=True))
  require(before==digest(directory/'native/events.sqlite3'),'Read-only audit changed DB');inodes.append((directory/'native/events.sqlite3').stat().st_ino);rows.append(dict(session_id=sid,scope=desc['scope'],variant=desc['variant'],status='PASS',source_prefix_exact=True,native_db_sha256=before,actions=witnesses))
 if require_six:require(len(rows)==6 and {r['session_id'] for r in rows}==set(approved),'Six exact native sessions required')
 require(len(set(inodes))==len(inodes),'Native fixture DB physical identities collide')
 return dict(profile='INDEPENDENT_READONLY_NATIVE_SUFFIX_WITNESS',status='PASS',sessions=rows,read_only=True,separate_native_database_files=True,no_provider_calls=True)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--allow-partial',action='store_true');args=ap.parse_args();value=audit(args.root,not args.allow_partial);args.output.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps(dict(status=value['status'],sessions=len(value['sessions']))))
if __name__=='__main__':main()
