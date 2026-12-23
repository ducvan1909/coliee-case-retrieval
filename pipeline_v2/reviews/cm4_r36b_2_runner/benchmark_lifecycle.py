"""Controlled offline lifecycle benchmark; one fixture and one schedule per run.
No provider/retrieval. Final code must be frozen before dispatch. Retain all roots.
"""
import argparse,datetime,json,os,statistics,subprocess,sys,tempfile,time,uuid
from pathlib import Path
REPO=Path(__file__).resolve().parents[3];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key

def run(args):
 sys.addaudithook(life.deny_network);frozen=life.read(args.freeze);life.require(life.code_pins()==frozen['code'],'Benchmark code differs from freeze');out=args.output.resolve();life.require(not out.exists(),'New benchmark output required');out.mkdir(parents=True);root=args.root or Path(tempfile.gettempdir())/('r36b1-'+uuid.uuid4().hex[:8]);root=life.safe_root(root);life.require(not root.exists(),'Fresh benchmark root required');started=time.perf_counter()
 matrix=dict(profile='R36B2_NATIVE_CONTROLLED_LIFECYCLE_BENCHMARK',status='STARTED',root=str(root),fixture_root=str(root),backend=args.backend,schedule=args.schedule,worker_sha256=frozen['code']['native_worker.py'],code_pins=frozen['code'],freeze=str(args.freeze),commands=[],phases={},operational_ready=False,network_denied=True,notes=['All roots retained; no implicit provider retries.','Per-command parent wall includes CLI, IPC, safety checks and persistence.','Observed process CPU is sampled and may miss short startup/exit intervals; native command observer is separate.','Fast-status validation samples and restart phase are separate from baseline18execute+3fullstatus workload.'])
 def save():matrix['observed_total_wall_seconds']=time.perf_counter()-started;life.write(out/'BENCHMARK_MATRIX.json',matrix)
 def call(command,*extra,phase='baseline'):
  life.require(life.code_pins()==frozen['code'],'Code changed; benchmark dispatch blocked');index=len(matrix['commands']);path=out/f'{index:03d}-{command}.json';err=out/f'{index:03d}-{command}.stderr.txt';entry=dict(index=index,command=command,extra=list(extra),phase=phase,status='RUNNING',output=path.name,start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());matrix['commands'].append(entry);save();cmd=[sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',command,'--root',str(root),*extra];begin=time.perf_counter();cpu_first={};cpu_last={};peak=0;limit=3900 if command=='preflight' else 1500
  with path.open('w',encoding='utf8') as stdout,err.open('w',encoding='utf8') as stderr:
   child=subprocess.Popen(cmd,cwd=REPO,stdout=stdout,stderr=stderr);entry['pid']=child.pid;save()
   try:
    import psutil
    while child.poll() is None:
     group={child.pid}
     try:group.update(p.pid for p in psutil.Process(child.pid).children(recursive=True))
     except psutil.Error:pass
     owner=root/'worker_mailbox/OWNER.json'
     if owner.exists():
      try:
       meta=life.read(owner);proc=psutil.Process(meta['pid']);line=' '.join(proc.cmdline())
       if 'launch-'+meta['generation']+'.json' in line:group.add(proc.pid)
      except (psutil.Error,ValueError,OSError,KeyError):pass
     rss=0
     for pid in group:
      try:
       proc=psutil.Process(pid);timing=proc.cpu_times();key=(pid,proc.create_time());value=timing.user+timing.system;cpu_first.setdefault(key,value);cpu_last[key]=value;rss+=proc.memory_info().rss
      except psutil.Error:pass
     peak=max(peak,rss)
     if time.perf_counter()-begin>limit:raise TimeoutError('CLI deadline exceeded; retain root/process, no automatic resend')
     time.sleep(.2)
   except ImportError:child.wait(timeout=limit)
  value=life.read(path);entry.update(status=value.get('status','UNKNOWN'),exit_code=child.returncode,wall_seconds=time.perf_counter()-begin,observed_cpu_delta_seconds=sum(max(0,cpu_last[k]-v) for k,v in cpu_first.items()) if cpu_first else None,peak_observed_process_rss_bytes=peak or None);save();life.require(child.returncode==0,'Benchmark CLI failed: '+str(path));return value
 save()
 try:
  call('prepare','--assets-root',str(args.assets_root));call('preflight');call('verify');call('seal');descs=approved_sessions();sequence=[d for _ in range(3) for d in descs] if args.schedule=='alternating' else [d for d in descs for _ in range(3)];per_session={session_key(d):0 for d in descs};execs=[];statuses=[]
  for index,desc in enumerate(sequence,1):
   sid=session_key(desc);per_session[sid]+=1;value=call('execute','--session',sid,'--worker',args.backend,'--command-id',f'baseline-{sid[:12]}-{per_session[sid]}');life.require(value.get('status')=='PASS' and value.get('new_http_mock_calls')==1 and value.get('executed_worker_sha256')==matrix['worker_sha256'],'Baseline requires one known native request on final worker');execs.append(dict(session_id=sid,step=per_session[sid],output=matrix['commands'][-1]['output']))
   if index%6==0:statuses.append(call('status'))
  baseline=statuses[-1];life.require(len(baseline['candidate_rows'])==58 and len(baseline['registry']['attempts'])==18 and all(a['state']=='COMMITTED' for a in baseline['registry']['attempts']),'Baseline58/18 reconciliation differs');life.write(out/'BASELINE_58.json',baseline);matrix['phases']['baseline']=dict(status='PASS',requests=18,full_status_calls=3,executions=execs,accounting=baseline['accounting'],candidate_rows=baseline['candidate_rows'],all_sessions_complete=all(s['state']=='COMPLETE' for s in baseline['registry']['sessions']),sum_completed_command_wall_seconds=sum(c['wall_seconds'] for c in matrix['commands'] if c['phase']=='baseline'));save()
  fast=[]
  for _ in range(args.fast_samples):fast.append(call('status-fast',phase='fast_status'))
  for desc in descs:
   sid=session_key(desc)
   for _ in range(args.session_fast_samples):
    value=call('status-fast','--session',sid,phase='fast_status');reference=next(s['state'] for s in baseline['sessions'] if s['session_id']==sid);current=value['sessions'][0]['state'];life.require(value['status']=='FAST_STATUS' and all(current.get(k)==reference.get(k) for k in ('candidate_rows','final_head','final_usage','query_concluded','native_pending')),'Fast/full status parity differs')
  matrix['phases']['fast_status']=dict(status='PASS',aggregate_samples=len(fast),per_session_samples=args.session_fast_samples)
  if args.restart_phase:
   restart=[]
   for desc in descs:
    sid=session_key(desc);call('worker-stop',phase='restart');value=call('execute','--session',sid,'--worker',args.backend,'--command-id',f'restart-{sid[:12]}-4',phase='restart');life.require(value.get('status')=='PASS' and value.get('new_http_mock_calls')==1 and value.get('cache_reused') is False,'Restart must perform one fresh known request');restart.append(dict(session_id=sid,output=matrix['commands'][-1]['output']))
   final=call('status',phase='restart');life.write(out/'FINAL_58.json',final);matrix['phases']['restart']=dict(status='PASS',requests=6,executions=restart,accounting=final['accounting'],candidate_rows=final['candidate_rows'])
  else:life.write(out/'FINAL_58.json',baseline)
  call('worker-stop',phase='cleanup');matrix.update(status='PASS_CONTROLLED_BENCHMARK',retained=True,cleanup='WORKERS_RETIRED_ROOT_RETAINED');save();return matrix
 except BaseException as exc:matrix.update(status='FAIL_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),retained=True);save();raise

def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--backend',choices=('cold','warm'),required=True);ap.add_argument('--schedule',choices=('alternating','contiguous'),required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--root',type=Path);ap.add_argument('--freeze',type=Path,default=Path(__file__).with_name('BENCH_CODE_FREEZE.json'));ap.add_argument('--assets-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'));ap.add_argument('--fast-samples',type=int,default=3);ap.add_argument('--session-fast-samples',type=int,default=4);ap.add_argument('--restart-phase',action='store_true');args=ap.parse_args();v=run(args);print(json.dumps(dict(status=v['status'],root=v['root'],backend=v['backend'],schedule=v['schedule'])))
if __name__=='__main__':main()
