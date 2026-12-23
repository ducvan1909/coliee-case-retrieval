"""One-shot fixture evidence queue after all controlled benchmark measurements."""
import datetime,json,os,shutil,subprocess,sys,time,uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent;REPO=HERE.parents[2];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
GROUPS=('warm_contiguous','cold_contiguous','cold_alternating','warm_alternating')
def main():
 sys.addaudithook(life.deny_network);target=HERE/'EVIDENCE_QUEUE.json';life.require(not target.exists(),'Evidence queue already started; never duplicate or overwrite');freeze=life.read(HERE/'BENCH_CODE_FREEZE.json');helpers={p.name:life.sha(p) for p in HERE.glob('*.py')};record=dict(status='WAITING_ALL_BENCHMARKS',started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),parent_pid=os.getpid(),code_pins=freeze['code'],review_helper_sha256=helpers,jobs=[],operational_ready=False,provider_calls=0,notes=['No automatic retry, fallback send or registry recreation.','Ownership mocks, native parity audits and native fault evidence are separate phases.','Recovery uses process-scoped TEMP/TMP on E; all paired benchmark groups stay on C.'])
 with target.open('x',encoding='utf8') as stream:json.dump(record,stream)
 def save():life.write(target,record)
 def verify():
  life.require(life.code_pins()==freeze['code'],'Frozen production changed')
  life.require(all(life.sha(HERE/name)==digest for name,digest in helpers.items()),'Review helper changed after queue freeze')
 def job(name,command,env=None):
  verify();row=dict(name=name,status='RUNNING',started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());record['jobs'].append(row);record['status']='RUNNING_'+name;save();started=time.perf_counter()
  with (HERE/(name+'.stdout.txt')).open('x',encoding='utf8') as stdout,(HERE/(name+'.stderr.txt')).open('x',encoding='utf8') as stderr:
   child=subprocess.Popen([sys.executable,'-B',*command],cwd=REPO,stdout=stdout,stderr=stderr,env=env);row['pid']=child.pid;save();code=child.wait()
  row.update(exit_code=code,wall_seconds=time.perf_counter()-started,status='PASS' if code==0 else 'FAIL');save();verify();life.require(code==0,'Evidence job failed; retain roots/process evidence and stop')
 try:
  start=time.monotonic()
  while True:
   verify();queue=life.read(HERE/'BENCHMARK_QUEUE.json')
   if queue['status']=='BENCHMARKS_COMPLETE_PARITY_RECOVERY_PENDING':break
   life.require(queue['status'] in ('WAITING_FIRST_GROUP','RUNNING'),'Benchmark queue stopped without full acceptance; evidence not dispatched');life.require(time.monotonic()-start<43200,'Benchmark wait deadline reached; no child terminated or retried');time.sleep(20)
  command=[str(HERE/'analyze_benchmarks.py')]
  for group in GROUPS:
   matrix=life.read(HERE/('benchmark_'+group)/'BENCHMARK_MATRIX.json');life.require(matrix['status']=='PASS_CONTROLLED_BENCHMARK' and matrix.get('cleanup')=='WORKERS_RETIRED_ROOT_RETAINED' and matrix['code_pins']==freeze['code'],'Benchmark completion/freeze gate failed');command+=['--group',str(HERE/('benchmark_'+group))]
  analysis=HERE/'FINAL_BENCHMARK_ANALYSIS.json';job('analyze_final_benchmarks',command+['--output',str(analysis)]);result=life.read(analysis);life.require(len(result['groups'])==4 and all(g['status']=='PASS' for g in result['groups']) and result['all_four_backend_schedule_groups_proven'],'Benchmark action/payload/usage/fast-status parity not proven; stop')
  record['observed_performance_target']=result['overall_target70percent'];save() # target failure is reported; safety gates still mandatory
  ownership=HERE/'process_ownership_final';job('ownership_mock_probes',[str(HERE/'process_ownership_probes.py'),'--output',str(ownership)]);life.require(life.read(ownership/'PROCESS_OWNERSHIP_PROBES.json')['status']=='PASS_MOCK_PROCESS_OWNERSHIP','Mock ownership proof incomplete')
  job('readonly_native_parity_audits',[str(HERE/'run_parity_audits.py')]);life.require(life.read(HERE/'PARITY_AUDIT_QUEUE.json')['status']=='PASS','Native parity not proven')
  # Preserve benchmark roots. Only new recovery children select another OS temp base.
  cache=Path('E:/Git/coliee-case-retrieval/cache').resolve();life.require(cache.is_relative_to(Path('E:/Git/coliee-case-retrieval').resolve()),'Recovery temp parent escapes writable checkout');base=cache/('r36b2t-'+uuid.uuid4().hex[:8]);life.require(not base.exists(),'Fresh recovery temp base required');life.require(shutil.disk_usage(cache).free>16000000000,'Insufficient E capacity for four retained native recovery roots');base.mkdir();life.write(base/'RECOVERY_TEMP_OWNER.json',dict(profile='R36B2_PROCESS_SCOPED_OS_TEMP',root=str(base),owner=life.owner(),operational_ready=False));record['recovery_temp_base']=str(base);record['recovery_environment_override']={'TEMP':str(base),'TMP':str(base)};save();environment=os.environ.copy();environment.update(record['recovery_environment_override'])
  fault=HERE/'native_fault_final';job('native_fault_matrix',[str(HERE/'native_fault_matrix.py'),'--output',str(fault)],env=environment);life.require(life.read(fault/'NATIVE_FAULT_MATRIX.json')['status']=='PASS_NATIVE_FAULT_MATRIX','Native fault proof incomplete')
  record.update(status='EVIDENCE_COMPLETE_MAIN_REVIEW_HANDOFF_PENDING',completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),savings_proven=False);save()
 except BaseException as exc:record.update(status='BLOCKED_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),no_retry_or_resend=True);save();raise
if __name__=='__main__':main()
