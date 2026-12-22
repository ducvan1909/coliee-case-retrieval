"""Review-only native public-CLI failpoints on one fresh isolated fixture group."""
import json,os,subprocess,sys,tempfile,time,uuid,datetime
from pathlib import Path
REPO=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.core import session_key,approved_sessions,accounting
from pipeline_v2.experiments.cm4_r36_runner.crash_probe import native_counts,http_count

def main():
 sys.addaudithook(life.deny_network)
 out=Path(__file__).with_name('fault_lifecycle')
 frozen=life.read(Path(__file__).with_name('CODE_FREEZE.json'));life.require(life.code_pins()==frozen['code'],'Frozen code differs')
 report=life.read(out/'FAULT_MATRIX.json');root=Path(report['root']);sid=report['session_id'];directory=root/'sessions'/sid
 started=time.perf_counter()-report['wall_seconds'];report['continuation_parent_pid']=os.getpid();report['interrupted_driver_pid']=report['parent_pid'];report['continuation_note']='Original processes absent; resume only current durable receipt, no resend.'
 def save():report['wall_seconds']=time.perf_counter()-started;life.write(out/'FAULT_MATRIX.json',report)
 def call(command,*extra):
  life.require(life.code_pins()==frozen['code'],'Frozen code changed; no dispatch')
  args=[sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',command,'--root',str(root),*extra];index=len(report['commands']);entry=dict(index=index,command=args,start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status='STARTING');report['commands'].append(entry);save();begin=time.perf_counter()
  child=subprocess.Popen(args,cwd=REPO,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf8');entry.update(pid=child.pid,status='RUNNING');save()
  try:stdout,stderr=child.communicate(timeout=3900 if command=='preflight' else 720)
  except subprocess.TimeoutExpired:
   child.kill();stdout,stderr=child.communicate();entry.update(status='UNKNOWN',error='CLI timed out; child workers may remain; root isolated',exit_code=child.returncode,wall_seconds=time.perf_counter()-begin);save();raise RuntimeError(entry['error'])
  try:value=json.loads(stdout)
  except ValueError:value=dict(status='NO_JSON',stderr_tail=stderr[-4000:],stdout_tail=stdout[-1000:])
  dest=out/f'{index:03d}-{command}.json';life.write(dest,value);entry.update(status=value.get('status','UNKNOWN'),exit_code=child.returncode,wall_seconds=time.perf_counter()-begin,output=dest.name);save();return child.returncode,value
 def normal(command,*extra):
  code,value=call(command,*extra);life.require(code==0,'Lifecycle preparation failed: '+command);return value
 save()
 try:
  _,manifest,reg=life.package(root)
  row=report['phases'][-1];life.require(row['phase']=='after_receipt','Unexpected interrupted phase')
  before=row['http_before'];life.require(http_count(directory)==before+1,'Interrupted phase HTTP changed')
  row['registry_before_continuation']=reg.status()
  for repeat in range(2):
   code,value=call('resume');life.require(code==0 and value.get('status')=='RECONCILED','Interrupted known receipt not reconciled');life.require(http_count(directory)==before+1,'Resume resent HTTP')
  life.require(all(a['state']=='COMMITTED' for a in reg.status()['attempts']),'Uncommitted interrupted phase')
  row.update(status='PASS',resume_status='RECONCILED',http_after_resume=http_count(directory),registry_after_resume=reg.status(),native_after_resume=native_counts(directory),repeated_resume_no_http=True,accounting=accounting(reg),interrupted_driver_recovered=True);save()
  for phase in ('after_native_commit','after_registry_commit'):
   life.require(all(a['state']=='COMMITTED' for a in reg.status()['attempts']),'Prior attempt not committed')
   prior=reg.status();before=http_count(directory);row=dict(phase=phase,http_before=before,registry_before=prior,status='STARTED');report['phases'].append(row);save()
   code,value=call('execute','--session',sid,'--fault',phase);row.update(execute_exit=code,execute_status=value.get('status'),http_after_fault=http_count(directory),native_after_fault=native_counts(directory),registry_after_fault=reg.status());save()
   life.require(code==2 and value.get('status')=='UNKNOWN','Expected hard-exit UNKNOWN evidence')
   life.require(row['http_after_fault']==before+1,'Failpoint did not dispatch exactly one mock HTTP')
   attempts=row['registry_after_fault']['attempts'];life.require(len(attempts)==len(prior['attempts'])+1,'Expected one new reserved attempt')
   life.require(attempts[-1]['state']=={'after_send':'SENDING','after_receipt':'RECEIVED','after_native_commit':'RECEIVED','after_registry_commit':'COMMITTED'}[phase],'Fault durable state differs')
   code,value=call('resume');row.update(resume_exit=code,resume_status=value.get('status'),registry_after_resume=reg.status(),native_after_resume=native_counts(directory),http_after_resume=http_count(directory));save()
   life.require(code==0 and value.get('status')=='RECONCILED','Known response not reconciled')
   life.require(row['http_after_resume']==before+1 and all(a['state']=='COMMITTED' for a in row['registry_after_resume']['attempts']),'Recovery resent or left unresolved outcome')
   a=row['native_after_fault'];b=row['native_after_resume']
   if phase in ('after_native_commit','after_registry_commit'):life.require(a==b,'Native commit duplicated')
   else:life.require(all(b[k]==a[k]+1 for k in ('request_results','action_started','action_results')) and a['action_errors']==b['action_errors'],'Native action/result recovery count differs')
   code,value=call('resume');life.require(code==0 and value.get('status')=='RECONCILED' and http_count(directory)==before+1,'Repeated resume sent HTTP or failed')
   row.update(status='PASS',repeated_resume_no_http=True,accounting=accounting(reg));save()
  before=http_count(directory);prior=reg.status();row=dict(phase='timeout',status='STARTED',http_before=before);report['phases'].append(row);save()
  code,value=call('execute','--session',sid,'--fault','timeout');row.update(execute_exit=code,execute_status=value.get('status'),registry_after_fault=reg.status(),http_after_fault=http_count(directory));save()
  life.require(code==2 and value.get('status')=='UNKNOWN' and http_count(directory)==before+1,'Timeout evidence differs')
  life.require(len(reg.status()['attempts'])==len(prior['attempts'])+1 and reg.status()['attempts'][-1]['state']=='UNKNOWN','Timeout did not retain uncertain reservation')
  for repeat in range(2):
   code,value=call('resume');life.require(code==2 and value.get('status')=='BLOCKED_UNKNOWN' and http_count(directory)==before+1,'UNKNOWN resume sent HTTP or lost block')
  code,value=call('execute','--session',sid);life.require(code!=0 and http_count(directory)==before+1 and len(reg.status()['attempts'])==len(prior['attempts'])+1,'UNKNOWN root dispatched/reserved new request')
  row.update(status='PASS',repeat_resume_no_http=True,new_execute_blocked=True,registry_after_checks=reg.status(),accounting=accounting(reg));report.update(status='PASS',quarantined=True,root_reuse_forbidden=True,accounting=accounting(reg),new_provider_requests=0,new_retrieval_calls=0,retained=True);save()
 except BaseException as exc:
  report.update(status='FAIL_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),quarantined=True,retained=True);save();raise
if __name__=='__main__':main()
