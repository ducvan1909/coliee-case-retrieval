"""Sequential read-only audits after all benchmark workers have retired."""
import datetime,json,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent;REPO=HERE.parents[2];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key
def main():
 sys.addaudithook(life.deny_network);out=HERE/'PARITY_AUDIT_QUEUE.json';life.require(not out.exists(),'New audit queue required');freeze=life.read(HERE/'BENCH_CODE_FREEZE.json');record=dict(status='STARTED',jobs=[],operational_ready=False,read_only_native_sources=True)
 def save():life.write(out,record)
 with out.open('x',encoding='utf8') as stream:json.dump(record,stream)
 try:
  queue=life.read(HERE/'BENCHMARK_QUEUE.json');life.require(queue['status']=='BENCHMARKS_COMPLETE_PARITY_RECOVERY_PENDING','All benchmark measurements must finish before heavy audits')
  for backend,schedule in [('warm','contiguous'),('cold','contiguous'),('cold','alternating'),('warm','alternating')]:
   checked=life.read(HERE/('benchmark_'+backend+'_'+schedule)/'BENCHMARK_MATRIX.json');life.require(checked['status']=='PASS_CONTROLLED_BENCHMARK' and checked.get('cleanup')=='WORKERS_RETIRED_ROOT_RETAINED' and checked['code_pins']==freeze['code'] and checked['backend']==backend and checked['schedule']==schedule,'Full four-group completion/freeze gate failed')
  for backend,schedule in [('warm','contiguous'),('cold','contiguous'),('cold','alternating'),('warm','alternating')]:
   name='benchmark_'+backend+'_'+schedule;matrix=life.read(HERE/name/'BENCHMARK_MATRIX.json');life.require(matrix['status']=='PASS_CONTROLLED_BENCHMARK' and matrix['cleanup']=='WORKERS_RETIRED_ROOT_RETAINED' and matrix['code_pins']==freeze['code'],'Audit requires completed retired frozen benchmark');directory=HERE/(name+'_audit');life.require(not directory.exists(),'Never overwrite native witness');directory.mkdir()
   for desc in approved_sessions():
    life.require(life.code_pins()==freeze['code'],'Frozen production changed');sid=session_key(desc);target=directory/(sid+'.json');entry=dict(group=name,session_id=sid,status='RUNNING',output=str(target.relative_to(HERE)),started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());record['jobs'].append(entry);save();start=time.perf_counter()
    with target.with_suffix('.stdout.txt').open('w',encoding='utf8') as stdout,target.with_suffix('.stderr.txt').open('w',encoding='utf8') as stderr:child=subprocess.Popen([sys.executable,'-I','-B',str(HERE/'collect_native_session.py'),'--root',matrix['root'],'--session',sid,'--output',str(target)],cwd=REPO,stdout=stdout,stderr=stderr);entry['pid']=child.pid;save();code=child.wait()
    entry.update(exit_code=code,wall_seconds=time.perf_counter()-start,status='PASS' if code==0 else 'FAIL');save();life.require(code==0,'Audit failed; stop without another native action')
  for schedule,steps in [('contiguous',4),('alternating',3)]:
   command=[sys.executable,'-I','-B',str(HERE/'compare_parity.py'),'--left',str(HERE/('benchmark_cold_'+schedule+'_audit')),'--right',str(HERE/('benchmark_warm_'+schedule+'_audit')),'--steps',str(steps),'--output',str(HERE/('PARITY_'+schedule.upper()+'.json'))];life.require(subprocess.run(command,cwd=REPO).returncode==0,'Differential parity failed')
  record['status']='PASS';save()
 except BaseException as exc:record.update(status='FAIL_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc));save();raise
if __name__=='__main__':main()
