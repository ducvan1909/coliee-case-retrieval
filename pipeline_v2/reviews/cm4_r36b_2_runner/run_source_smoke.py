"""Frozen intermediate source smoke; never a speed benchmark or operational run."""
import json,os,subprocess,sys,tempfile,time,uuid,datetime
from pathlib import Path
REPO=Path(__file__).resolve().parents[3];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key

def main():
 sys.addaudithook(life.deny_network);out=Path(__file__).with_name('source_smoke');life.require(not out.exists(),'New evidence directory required');out.mkdir()
 frozen=life.read(Path(__file__).with_name('SMOKE_CODE_FREEZE.json'));life.require(life.code_pins()==frozen['code'],'Frozen code differs')
 root=Path(tempfile.gettempdir())/('r36b1-b2sm-'+uuid.uuid4().hex[:6]);desc=next(d for d in approved_sessions() if d['prefix_last_seq']==385 and d['variant']=='BASELINE');sid=session_key(desc);started=time.perf_counter()
 report=dict(profile='INTERMEDIATE_SOURCE_WARM_SMOKE_NOT_BENCHMARK',root=str(root),session_id=sid,status='STARTED',parent_pid=os.getpid(),commands=[],worker_sha256=frozen['code']['native_worker.py'],freeze='SMOKE_CODE_FREEZE.json',network_denied=True,operational_ready=False)
 def save():report['wall_seconds']=time.perf_counter()-started;life.write(out/'SMOKE_MATRIX.json',report)
 def call(command,*extra):
  life.require(life.code_pins()==frozen['code'],'Frozen code changed; no dispatch');index=len(report['commands']);dest=out/f'{index:03d}-{command}.json';err=out/f'{index:03d}-{command}.stderr.txt';entry=dict(index=index,command=command,extra=list(extra),status='STARTING',output=dest.name,start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());report['commands'].append(entry);save()
  args=[sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',command,'--root',str(root),*extra];begin=time.perf_counter();peak=0;cpu={};limit=3900 if command=='preflight' else 1500
  with open(dest,'w',encoding='utf8') as stdout,open(err,'w',encoding='utf8') as stderr:
   child=subprocess.Popen(args,stdout=stdout,stderr=stderr,cwd=REPO);entry.update(pid=child.pid,status='RUNNING');save()
   try:
    import psutil
    while child.poll() is None:
     group=[psutil.Process(child.pid)]
     try:group+=group[0].children(recursive=True)
     except psutil.Error:pass
     rss=0
     for proc in group:
      try:
       timing=proc.cpu_times();cpu[str(proc.pid)]=max(cpu.get(str(proc.pid),0),timing.user+timing.system);rss+=proc.memory_info().rss
      except psutil.Error:pass
     peak=max(peak,rss)
     if time.perf_counter()-begin>limit:raise TimeoutError('Parent deadline exceeded; process/root retained; no retry')
     time.sleep(.5)
   except ImportError:child.wait(timeout=limit)
  try:value=life.read(dest)
  except Exception:value=dict(status='NO_JSON',stderr_tail=err.read_text(encoding='utf8')[-3000:])
  entry.update(status=value.get('status','UNKNOWN'),exit_code=child.returncode,wall_seconds=time.perf_counter()-begin,observed_process_cpu_seconds=sum(cpu.values()) if cpu else None,peak_process_tree_rss_bytes=peak or None);save();life.require(child.returncode==0,'CLI failed '+command+': '+str(value.get('error_code',value.get('error'))));return value
 def compare(fast,full):
  life.require(len(full['candidate_rows'])==58,'Full status must cover58');f=next(r['state'] for r in fast['sessions'] if r['session_id']==sid);c=next(r['state'] for r in full['sessions'] if r['session_id']==sid)
  fields=('candidate_rows','final_head','final_usage','query_concluded','native_pending');checks={key:f.get(key)==c.get(key) for key in fields};life.require(all(checks.values()),'Fast/full mismatch '+str(checks));return checks
 save()
 try:
  call('prepare');call('preflight');call('verify');call('seal');steps=[]
  for step in range(1,4):
   value=call('execute','--session',sid,'--worker','warm','--command-id',f'smoke-sq3-{step}');life.require(value.get('status')=='PASS','Native execute notPASS; stop without resend');steps.append(value)
  life.require(len({s['worker_generation'] for s in steps})==1 and [s['cache_reused'] for s in steps]==[False,True,True],'Warm generation/cache sequence differs')
  fast=call('status-fast','--session',sid);full=call('status');report['after3_parity']=compare(fast,full);save();call('worker-stop')
  value=call('execute','--session',sid,'--worker','warm','--command-id','smoke-sq3-4');life.require(value.get('status')=='PASS' and value['worker_generation']!=steps[-1]['worker_generation'] and value.get('cache_reused') is False,'Restart execute differs');steps.append(value)
  fast=call('status-fast','--session',sid);full=call('status');report['after4_parity']=compare(fast,full);life.require(len(full['registry']['attempts'])==4 and all(a['state']=='COMMITTED' for a in full['registry']['attempts']),'Expected4commits');call('worker-stop');report.update(status='PASS',new_provider_requests=0,new_retrieval_calls=0,committed_attempts=4,roots_retained=True,generations=[s['worker_generation'] for s in steps],cache_sequence=[s['cache_reused'] for s in steps]);save()
 except BaseException as exc:
  report.update(status='FAIL_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),root_reuse_forbidden=True,retained=True);save();raise
if __name__=='__main__':main()
