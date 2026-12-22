"""Continue committed fixture after orchestration interruption, never replay old requests."""
import json,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.core import Registry,approved_sessions,session_key
out=Path(__file__).parent/'native_lifecycle'; root=Path('C:/Users/ducva/AppData/Local/Temp/r36b1-8961700f')
m=json.loads((out/'LIFECYCLE_MATRIX.json').read_text()); frozen=m['code_pins']; start=time.perf_counter()
s=Registry(root/'registry').status()
assert all(a['state']=='COMMITTED' for a in s['attempts']) and len(s['attempts'])==6
m['interruption_reconciliation']={'prior_driver_alive':False,'committed_attempts':6,'pending_attempts':0,'original_max_rounds':m['max_rounds'],'reason':'Orchestration process ended between commands; no new request admitted; continue through public CLI without resetting state'}
m['commands'][-1]['status']='INTERRUPTED_BEFORE_ADMISSION'
m['max_rounds']=3;m['bounded_validation_note']='Three rounds total; report native pending/blocked honestly; no complete inferred from bound'
def save():
 m['continuation_wall_seconds']=time.perf_counter()-start;life.write(out/'CONTINUED_MATRIX.json',m)
def call(cmd,sid=None):
 assert life.code_pins()==frozen
 args=[sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',cmd,'--root',str(root)]
 if sid:args+=['--session',sid]
 n=len(m['commands']);name=f'{n:03d}-continued-{cmd}.json';e=dict(index=n,command=cmd,session_id=sid,status='STARTED',output=name);m['commands'].append(e);save();t=time.perf_counter();p=subprocess.run(args,capture_output=True,text=True,encoding='utf8');v=json.loads(p.stdout);life.write(out/name,v);e.update(status=v.get('status'),exit_code=p.returncode,wall_seconds=time.perf_counter()-t);save();assert p.returncode==0 or cmd=='execute' and p.returncode==2 and v.get('status')=='BLOCKED',v;return v
save();blocked=set();complete=set()
for r in (2,3):
 for d in reversed(approved_sessions()):
  sid=session_key(d)
  if sid in blocked|complete:continue
  v=call('execute',sid)
  assert v.get('executed_worker_sha256')==frozen['native_worker.py']
  if v.get('status')=='BLOCKED':blocked.add(sid)
  if v.get('native_terminal_proof',{}).get('query_concluded'):complete.add(sid)
 snap=call('status');m['rounds_executed']=r;save()
rows=snap['candidate_rows'];assert len(rows)==len({(x['session_id'],x['candidate_case_id']) for x in rows})==58
assert snap['accounting']['inherited_deduplicated']==dict(requests=421,retries=3,charged_input_tokens=1787459,charged_output_tokens=45129)
m.update(status='BOUNDED_LIFECYCLE_VERIFIED',candidate_rows=rows,accounting=snap['accounting'],session_summary=[dict(session_id=s['session_id'],variant=s['variant'],scope=s['scope'],native_status=s['state'].get('status'),native_terminal_proof=s['state'].get('native_terminal_proof'),blocker=s['state'].get('policy_blocker') or s['state'].get('error')) for s in snap['sessions']],registry=snap['registry'],all_sessions_complete=all(s['state']=='COMPLETE' for s in snap['registry']['sessions']),retained=True,cleanup='NOT_ATTEMPTED_EVIDENCE_RETAINED');save()
print(json.dumps({'status':m['status'],'candidate_rows':58,'all_sessions_complete':m['all_sessions_complete']}))
