"""One-shot sequential final offline evidence suite. Writing this file does not run it.
No retry, kill, resume, root reuse, provider access or operational readiness.
"""
import argparse,datetime,hashlib,json,os,shutil,sqlite3,subprocess,sys,tempfile,time,uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent;REPO=HERE.parents[2];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life,persistent
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key,Registry
from pipeline_v2.experiments.cm4_r36_runner.status_cache import quiescent
WORKER_SHA='c0bbddbd261a956d90d1023021cee49581adaeb620cec76c894bf49c66593382'
GROUPS=(('warm_contiguous','warm','contiguous',True),('cold_contiguous','cold','contiguous',True),('cold_alternating','cold','alternating',False),('warm_alternating','warm','alternating',False))
def require(ok,reason):
 if not ok:raise ValueError(reason)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def helper_pins():
 result={}
 for path in sorted(HERE.glob('*.py')):
  require(not path.is_symlink() and not (hasattr(path,'is_junction') and path.is_junction()),'Helper source link forbidden');result[path.name]=sha(path)
 return result
def retired_gate(root,code):
 root=life.safe_root(root);checked,manifest,registry=life.package(root);require(manifest['code']==code,'Root code binding differs')
 # No process is terminated or started here. These locks prove the native
 # source is retired/quiescent, matching the collector's own stronger recheck.
 with life.lease(root),quiescent(root),persistent.lock(root/'worker_owner.sqlite3'):
  state=registry.status();require(all(row['state']=='COMMITTED' for row in state['attempts']),'Source root has unresolved outcome')
  return dict(root=str(root),owner_retired=True,operation_quiescent=True,attempt_count=len(state['attempts']),registry_identity=registry.identity,proof='COORDINATOR_OPERATION_OWNER_LEASES_HELD',observed_at_utc=now())
def run(args):
 sys.addaudithook(life.deny_network);out=args.output.resolve();require(not out.exists(),'One-shot output must not exist');out.mkdir(parents=True)
 frozen_path=args.freeze.resolve();frozen=life.read(frozen_path);code=frozen['code'];helpers=helper_pins();freeze_sha=sha(frozen_path);started=time.perf_counter();parent_cpu=time.process_time();effective_temp=Path(tempfile.gettempdir()).resolve()
 record=dict(profile='R36B2_ONE_SHOT_FINAL_OFFLINE_SUITE',status='INITIALIZING',parent_pid=os.getpid(),parent_parent_pid=os.getppid(),output=str(out),created_utc=now(),freeze=str(frozen_path),freeze_sha256=freeze_sha,code_pins=code,helper_sha256=helpers,jobs=[],groups=[],retained_source_roots=[],operational_ready=False,savings_proven=False,network_denied=True,source_worker_sha256=WORKER_SHA,parent_environment_modified=False,effective_os_temp=str(effective_temp),benchmark_storage_drive=effective_temp.drive,notes=['All jobs sequential; no child is killed or retried after timeout/error.','Existing STOP/UNKNOWN roots are never reused.','All paired benchmark jobs inherit the same process-scoped OS temp base; the final fault child may select a separate E temp base. No global environment change or full environment logging.','Suite parent CPU excludes child/server CPU; public/native command observers have separate scopes.','Performance NOT_MET does not bypass safety checks and does not stop the remaining safety evidence.'])
 def save():
  record.update(suite_parent_wall_seconds=time.perf_counter()-started,suite_parent_process_cpu_seconds=time.process_time()-parent_cpu);record['retained_source_roots']=[g['root'] for g in record['groups'] if Path(g['root']).exists()];life.write(out/'FINAL_SUITE.json',record)
 def verify():
  require(len(code)==40 and code.get('native_worker.py')==WORKER_SHA,'Expected40 approved source pins/final worker required');require(sha(frozen_path)==freeze_sha,'Final freeze changed');require(life.code_pins()==code,'Production code changed after suite lock');require(helper_pins()==helpers,'Top-review helper source set/bytes changed after suite lock')
 def capacity_temp():
  free=shutil.disk_usage(effective_temp).free;require(free>=3*1024**3,'Less than3GiB free on effective OS temp before new benchmark fixture');return dict(temp_root=str(effective_temp),free_bytes=free,minimum_bytes=3*1024**3,observed_at_utc=now())
 def job(name,arguments,timeout,env_override=None,planned=None):
  verify();index=len(record['jobs']);row=dict(index=index,name=name,status='STARTING',started_utc=now(),parent_pid=os.getpid(),argv=[sys.executable,'-B',*map(str,arguments)],freeze_sha256=freeze_sha,code_pins=code,helper_sha256=helpers,timeout_seconds=timeout,environment_override=env_override or {},planned=planned or {})
  record['jobs'].append(row);record['status']='RUNNING_'+name;save() # durable checkpoint BEFORE every Popen
  stdout=out/f'{index:03d}-{name}.stdout.txt';stderr=out/f'{index:03d}-{name}.stderr.txt';begin=time.perf_counter();child_env=None
  if env_override is not None:
   require(set(env_override)=={'TEMP','TMP'} and env_override['TEMP']==env_override['TMP'],'Only known child TEMP/TMP override allowed');child_env=os.environ.copy();child_env.update(env_override)
  with stdout.open('x',encoding='utf8') as output,stderr.open('x',encoding='utf8') as errors:
   child=subprocess.Popen(row['argv'],cwd=REPO,stdout=output,stderr=errors,env=child_env);row.update(pid=child.pid,status='RUNNING',stdout=stdout.name,stderr=stderr.name);save()
   while child.poll() is None:
    if time.perf_counter()-begin>timeout:
     row.update(status='UNKNOWN_CHILD_RETAINED',wall_seconds=time.perf_counter()-begin,late_child_pid=child.pid,no_retry_or_resend=True);save();raise TimeoutError('Job deadline exceeded; child and roots retained; no automatic termination')
    time.sleep(1)
  row.update(status='PASS' if child.returncode==0 else 'FAIL',exit_code=child.returncode,wall_seconds=time.perf_counter()-begin,completed_utc=now());save();verify();require(child.returncode==0,'Child job failed: '+name+'; preserve evidence without retry');return row
 def benchmark_gate(directory,root,restart):
  matrix=life.read(directory/'BENCHMARK_MATRIX.json');require(matrix.get('status')=='PASS_CONTROLLED_BENCHMARK' and matrix.get('cleanup')=='WORKERS_RETIRED_ROOT_RETAINED','Benchmark did not finish/retire');require(matrix.get('code_pins')==code and matrix.get('worker_sha256')==WORKER_SHA and Path(matrix['root']).resolve()==root,'Benchmark binding differs')
  require(matrix.get('phases',{}).get('baseline',{}).get('status')=='PASS' and matrix['phases']['baseline'].get('requests')==18,'Baseline18 incomplete')
  if restart:require(matrix.get('phases',{}).get('restart',{}).get('status')=='PASS' and matrix['phases']['restart'].get('requests')==6,'Six restart checks incomplete')
  last=matrix['commands'][-1];require(last.get('command')=='worker-stop' and last.get('phase')=='cleanup' and last.get('status')=='RETIRED' and last.get('exit_code')==0,'Final public worker-stop proof missing')
  proof=retired_gate(root,code);require(proof['attempt_count']==(24 if restart else 18),'Final attempt count differs');return proof
 save()
 try:
  verify();require(effective_temp.exists(),'OS temp missing');group_dirs={};roots={}
  for name,backend,schedule,restart in GROUPS:
   capacity=capacity_temp();root=effective_temp/('r36b1-'+uuid.uuid4().hex[:8]);require(root.parent==effective_temp and not root.exists(),'Fresh direct child of effective OS temp required');directory=out/('benchmark_'+name);info=dict(name=name,backend=backend,schedule=schedule,restart=restart,root=str(root),output=str(directory),status='PLANNED',capacity=capacity);record['groups'].append(info);record['retained_source_roots'].append(str(root));save()
   command=[HERE/'benchmark_lifecycle.py','--backend',backend,'--schedule',schedule,'--output',directory,'--root',root,'--freeze',frozen_path,'--fast-samples','3','--session-fast-samples','4']
   if restart:command+=['--restart-phase']
   job('benchmark_'+name,command,43200,planned=dict(fresh_root=str(root),capacity=capacity));info.update(status='PASS',retired_proof=benchmark_gate(directory,root,restart));save();group_dirs[name]=directory;roots[name]=root
  analysis_path=out/'ANALYSIS.json';analysis_command=[HERE/'analyze_benchmarks.py']
  for name,_,_,_ in GROUPS:analysis_command+=['--group',group_dirs[name]]
  job('analyze_benchmarks',analysis_command+['--output',analysis_path],600);analysis=life.read(analysis_path)
  require(len(analysis.get('groups',[]))==4 and all(g.get('status')=='PASS' and g.get('baseline_complete') is True for g in analysis['groups']),'Analysis lacks four complete groups');require(analysis.get('all_four_backend_schedule_groups_proven') is True and len(analysis.get('comparisons',[]))==2 and {r['schedule'] for r in analysis['comparisons']}=={'contiguous','alternating'},'Matched schedule pairs incomplete')
  for pair in analysis['comparisons']:require(pair.get('status')=='PASS' and len(pair.get('matched_samples',[]))==18 and all(r.get('status')=='PASS' and all(r.get('checks',{}).values()) for r in pair['matched_samples']),'Exact action/payload/usage comparison not proven')
  for group in analysis['groups']:
   fast=[r for r in group['commands'] if r['command']=='status-fast'];require(len(fast)==27 and all(r.get('status')=='PASS' and r.get('parity',{}).get('status')=='PASS' for r in fast),'Aggregate/selected fast-status parity incomplete')
  record['observed_performance_target']=analysis.get('overall_target70percent');record['benchmark_analysis_gate']='PASS';save() # NOT_MET is reported, never a safety exemption
  ownership=out/'ownership';job('ownership_mock_probes',[HERE/'process_ownership_probes.py','--output',ownership],900);ownership_result=life.read(ownership/'PROCESS_OWNERSHIP_PROBES.json');require(ownership_result.get('status')=='PASS_MOCK_PROCESS_OWNERSHIP' and ownership_result.get('native_requests')==0 and ownership_result.get('provider_calls')==0,'Ownership mock evidence incomplete')
  for label,runtime in (('638',Path('E:/r3b/ex638')),('a25',Path('E:/r3b/exa25'))):
   result_path=out/('PREFIX_RAM_'+label+'.json');job('prefix_ram_'+label,[HERE/'prefix_ram_probes.py','--runtime-root',runtime,'--output',result_path],3900);result=life.read(result_path);require(result.get('status')=='PASS' and Path(result['runtime_root']).resolve()==runtime.resolve() and result.get('provider_calls')==0,'Prefix/RAM synthetic proof incomplete')
  witnesses=out/'native_witnesses';witnesses.mkdir();descs=approved_sessions()
  for name,_,_,_ in GROUPS:
   destination=witnesses/name;destination.mkdir();record.setdefault('collection_gates',{})[name]=retired_gate(roots[name],code);save()
   for desc in descs:
    sid=session_key(desc);target=destination/(sid+'.json');job('collect_'+name+'_'+sid[:12],[HERE/'collect_native_session.py','--root',roots[name],'--session',sid,'--output',target,'--freeze',frozen_path],3900);proof=life.read(target)
    require(proof.get('status')=='PASS' and proof.get('read_only') is True and proof.get('session_id')==sid and proof.get('provenance',{}).get('code_pins')==code and proof['provenance'].get('code_freeze_sha256')==freeze_sha,'Read-only witness/final freeze proof differs')
   retired_gate(roots[name],code)
  for schedule,steps in (('contiguous',4),('alternating',3)):
   target=out/('PARITY_'+schedule+'.json');job('compare_parity_'+schedule,[HERE/'compare_parity.py','--left',witnesses/('cold_'+schedule),'--right',witnesses/('warm_'+schedule),'--steps',str(steps),'--freeze',frozen_path,'--output',target],600);proof=life.read(target);require(proof.get('status')=='PASS' and proof.get('session_count')==6 and proof.get('candidate_session_rows')==58 and len(proof.get('matched_steps',[]))==6*steps,'Native cold/warm parity incomplete')
  # Process-scoped E temp for the last child only. Never mutate parent env or
  # relocate/reuse benchmark roots, historical sources, STOP or UNKNOWN roots.
  checkout=Path('E:/Git/coliee-case-retrieval').resolve();cache_requested=checkout/'cache';cache=cache_requested.resolve();require(cache.is_relative_to(checkout) and cache.parent==checkout and cache.name=='cache' and cache.exists(),'Recovery cache parent must remain in named E checkout')
  require(shutil.disk_usage(cache).free>16*1024**3,'Recovery needs more than16GiB free on E');base=cache/('r36b2t-'+uuid.uuid4().hex);require(base.parent==cache and not base.exists(),'Fresh recovery OS-temp parent required');base.mkdir();marker=dict(profile='R36B2_CHILD_PROCESS_TEMP_ONLY',root=str(base),owner=life.owner(),freeze_sha256=freeze_sha,operational_ready=False);life.write(base/'RECOVERY_TEMP_OWNER.json',marker)
  require(base.resolve()==base and base.is_relative_to(cache) and not base.is_symlink() and not (hasattr(base,'is_junction') and base.is_junction()) and life.read(base/'RECOVERY_TEMP_OWNER.json')==marker,'Recovery temp containment/marker differs');overrides={'TEMP':str(base),'TMP':str(base)};record.update(recovery_temp_base=str(base),recovery_environment_override=overrides,recovery_capacity_free_bytes=shutil.disk_usage(cache).free);save();require(record['recovery_capacity_free_bytes']>16*1024**3,'Recovery capacity changed below gate')
  faults=out/'native_faults';job('native_fault_matrix',[HERE/'native_fault_matrix.py','--freeze',frozen_path,'--output',faults],43200,env_override=overrides,planned=dict(new_temp_parent=str(base),marker='RECOVERY_TEMP_OWNER.json',all_roots_retained=True));fault_result=life.read(faults/'NATIVE_FAULT_MATRIX.json')
  require(fault_result.get('status')=='PASS_NATIVE_FAULT_MATRIX' and fault_result.get('cases_passed')==8 and fault_result.get('sessions_covered')==6 and fault_result.get('all_final_roots_quarantined') is True and fault_result.get('code_pins')==code,'Native fault matrix not proven on final code')
  for item in fault_result['groups']:
   source=Path(item['root']).resolve();require(source.parent==base and source.is_relative_to(base) and item.get('quarantined') is True,'Fault source root escaped/quarantine missing')
  verify();record.update(status='EVIDENCE_COMPLETE_HANDOFF_PENDING',completed_utc=now(),operational_ready=False,savings_proven=False);save();return record
 except BaseException as exc:
  record.update(status='BLOCKED_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),no_retry_or_resend=True,children_and_roots_retained=True,operational_ready=False,savings_proven=False);save();raise

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--freeze',type=Path,required=True);args=parser.parse_args();result=run(args);print(json.dumps(dict(status=result['status'],operational_ready=False,savings_proven=False)))
if __name__=='__main__':main()
