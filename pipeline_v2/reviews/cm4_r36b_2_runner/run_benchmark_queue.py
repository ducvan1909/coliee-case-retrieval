"""Sequential fixture-only benchmark queue; stop first failure, never retry."""
import datetime,json,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent;REPO=HERE.parents[2];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
def main():
 sys.addaudithook(life.deny_network);out=HERE/'BENCHMARK_QUEUE.json';life.require(not out.exists(),'Queue already started; inspect checkpoint, never duplicate supervisor');freeze=life.read(HERE/'BENCH_CODE_FREEZE.json');record=dict(status='WAITING_FIRST_GROUP',started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),commands=[],operational_ready=False)
 def save():life.write(out,record)
 with out.open('x',encoding='utf8') as stream:json.dump(record,stream)
 try:
  first=HERE/'benchmark_warm_contiguous/BENCHMARK_MATRIX.json'
  while True:
   life.require(life.code_pins()==freeze['code'],'Frozen production changed');v=life.read(first)
   if v['status']=='PASS_CONTROLLED_BENCHMARK':
    life.require(v['code_pins']==freeze['code'] and v['backend']=='warm' and v['schedule']=='contiguous' and v.get('cleanup')=='WORKERS_RETIRED_ROOT_RETAINED','First group provenance or cleanup differs');break
   life.require(v['status']=='STARTED','First group failed; no follow-on dispatch');time.sleep(20)
  for backend,schedule,restart in [('cold','contiguous',True),('cold','alternating',False),('warm','alternating',False)]:
   life.require(life.code_pins()==freeze['code'],'Frozen production changed');name='benchmark_'+backend+'_'+schedule;destination=HERE/name;life.require(not destination.exists(),'Never repeat benchmark group');command=[sys.executable,'-B',str(HERE/'benchmark_lifecycle.py'),'--backend',backend,'--schedule',schedule,'--output',str(destination)]
   if restart:command+=['--restart-phase']
   entry=dict(group=name,status='RUNNING',started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());record['commands'].append(entry);record['status']='RUNNING';save()
   with (HERE/(name+'.stdout.txt')).open('w',encoding='utf8') as stdout,(HERE/(name+'.stderr.txt')).open('w',encoding='utf8') as stderr:child=subprocess.Popen(command,cwd=REPO,stdout=stdout,stderr=stderr);entry['pid']=child.pid;save();code=child.wait()
   entry['exit_code']=code;entry['status']='PASS' if code==0 else 'FAIL';save();life.require(code==0,'Benchmark failed; root/evidence retained, queue stopped')
  record['status']='BENCHMARKS_COMPLETE_PARITY_RECOVERY_PENDING';save();print(json.dumps(record))
 except BaseException as exc:record.update(status='BLOCKED_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc));save();raise
if __name__=='__main__':main()
