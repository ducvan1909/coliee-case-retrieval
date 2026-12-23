"""Bounded public-CLI lifecycle validation; fixture roots are retained as evidence."""
import argparse,json,subprocess,sys,tempfile,time,uuid
from pathlib import Path
from . import lifecycle as life
from .core import approved_sessions,session_key,report_path

MODULE='pipeline_v2.experiments.cm4_r36_runner'

def run(output,root,assets_root,rounds=1,reverse=False):
 life.require(type(rounds) is int and 1<=rounds<=30,'Fixture rounds must be 1..30')
 sys.addaudithook(life.deny_network)
 output=report_path(output);output.mkdir(parents=True,exist_ok=False)
 root=life.safe_root(root);life.require(not root.exists(),'Probe requires a fresh fixture root')
 frozen=life.code_pins();started=time.perf_counter()
 report=dict(profile='R36B1_PUBLIC_CLI_NATIVE_HTTP_MOCK',operational_ready=False,fixture_root=str(root),code_pins=frozen,commands=[],max_rounds=rounds,reverse=reverse,status='STARTED',semantic_quality_proven=False)
 def save():
  report['wall_seconds']=time.perf_counter()-started;life.write(output/'LIFECYCLE_MATRIX.json',report)
 def call(command,session=None):
  life.require(life.code_pins()==frozen,'Code changed after probe freeze; dispatch blocked')
  args=[sys.executable,'-B','-m',MODULE,command,'--root',str(root)]
  if command=='prepare':args+=['--assets-root',str(assets_root)]
  if session:args+=['--session',session]
  index=len(report['commands']);destination=output/f'{index:03d}-{command}.json'
  entry=dict(index=index,command=command,session_id=session,status='STARTED',output=destination.name);report['commands'].append(entry);save();begin=time.perf_counter()
  try:
   child=subprocess.run(args,capture_output=True,text=True,encoding='utf8',timeout=3900 if command=='preflight' else 720,cwd=Path(__file__).resolve().parents[3])
  except subprocess.TimeoutExpired as exc:
   entry.update(status='UNKNOWN',error='Public CLI timeout; fixture retained, no retry',wall_seconds=time.perf_counter()-begin);save();raise RuntimeError(entry['error']) from exc
  try:value=json.loads(child.stdout)
  except (ValueError,TypeError):value=dict(status='FAIL',error=child.stderr[-4000:],stdout_tail=child.stdout[-1000:])
  life.write(destination,value);entry.update(status=value.get('status','UNKNOWN'),exit_code=child.returncode,wall_seconds=time.perf_counter()-begin);save()
  life.require((child.returncode==0 or command=='execute' and child.returncode==2 and value.get('status')=='BLOCKED') and value.get('status') not in ('FAIL','UNKNOWN','BLOCKED_UNKNOWN'),'Public CLI failed; evidence retained at '+str(destination))
  return value
 save()
 try:
  call('prepare');call('preflight');call('verify');call('seal')
  descriptors=approved_sessions();descriptors=list(reversed(descriptors)) if reverse else descriptors
  blocked=set();complete=set()
  for round_index in range(rounds):
   for desc in descriptors:
    sid=session_key(desc)
    if sid in blocked|complete:continue
    value=call('execute',sid)
    life.require(value.get('executed_worker_sha256')==frozen['native_worker.py'],'Final worker proof differs')
    if value.get('status')=='BLOCKED':blocked.add(sid)
    if value.get('native_terminal_proof',{}).get('query_concluded') is True:complete.add(sid)
   snapshot=call('status');report['rounds_executed']=round_index+1
   sessions=snapshot['registry']['sessions'];complete.update(s['id'] for s in sessions if s['state']=='COMPLETE')
   if len(blocked|complete)==6:break
  rows=snapshot['candidate_rows'];life.require(len(rows)==58,'Native status must reconcile exactly 58 candidate-session rows')
  keys=[(row['session_id'],row['candidate_case_id']) for row in rows];life.require(len(set(keys))==58,'Duplicate candidate-session reconciliation row')
  for session in snapshot['sessions']:
   life.require(session['state'].get('executed_worker_sha256')==frozen['native_worker.py'],'Status worker proof differs')
  expected=dict(requests=421,retries=3,charged_input_tokens=1787459,charged_output_tokens=45129)
  life.require(snapshot['accounting']['inherited_deduplicated']==expected,'Historical accounting differs')
  report.update(status='BOUNDED_LIFECYCLE_VERIFIED',candidate_rows=rows,accounting=snapshot['accounting'],session_summary=[dict(session_id=s['session_id'],variant=s['variant'],scope=s['scope'],native_status=s['state'].get('status'),native_terminal_proof=s['state'].get('native_terminal_proof'),blocker=s['state'].get('policy_blocker') or s['state'].get('error')) for s in snapshot['sessions']],registry=snapshot['registry'],all_sessions_complete=all(s['state']=='COMPLETE' for s in sessions),retained=True,cleanup='NOT_ATTEMPTED_EVIDENCE_RETAINED')
  save();return report
 except BaseException as exc:
  report.update(status='FAILED_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),retained=True);save();raise

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--root',type=Path);ap.add_argument('--assets-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'));ap.add_argument('--rounds',type=int,default=1);ap.add_argument('--reverse',action='store_true');args=ap.parse_args()
 root=args.root or Path(tempfile.gettempdir())/('r36b1-'+uuid.uuid4().hex[:8])
 report=run(args.output,root,args.assets_root,args.rounds,args.reverse)
 print(json.dumps(dict(status=report['status'],fixture_root=str(root),all_sessions_complete=report['all_sessions_complete'],candidate_rows=len(report['candidate_rows']),operational_ready=False),indent=2))
if __name__=='__main__':main()
