"""Review-only ownership/concurrency/coordinator-death/STOP protocol probes.
Actual serve/client and SQLite leases; mock worker only, native_requests=0.
Do not run alongside native benchmark. Only terminates its own proved controller.
"""
import argparse,hashlib,json,os,shutil,sqlite3,subprocess,sys,tempfile,time,uuid
from pathlib import Path
REPO=Path(__file__).resolve().parents[3];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life,persistent as p
from pipeline_v2.experiments.cm4_r36_runner.core import Registry,approved_sessions,session_key
from pipeline_v2.experiments.cm4_r36_runner.cli_errors import failure
REAL_POPEN=subprocess.Popen
PYTHON=str(Path(getattr(sys,'_base_executable',sys.executable)).resolve())
def require(ok,reason):
 if not ok:raise ValueError(reason)
def wait_file(path,deadline=45):
 end=time.monotonic()+deadline
 while time.monotonic()<end:
  if Path(path).is_file():return p.read(path)
  time.sleep(.02)
 raise TimeoutError('Probe checkpoint missing: '+Path(path).name)
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def controller(args):
 sys.addaudithook(life.deny_network);root=life.safe_root(args.root);config=p.read(root/'OWNERSHIP_PROBE.json');require(config['probe_id']==args.probe_id and config['root']==str(root),'Controller binding differs');desc=approved_sessions()[0];sid=session_key(desc)
 proof=dict(pid=os.getpid(),parent_pid=os.getppid(),root=str(root),probe_id=args.probe_id,role='OWNED_CONTROLLER_HELPER',helper_id=args.helper_id,harness_sha256=sha(__file__))
 p.write(root/('HELPER-'+args.helper_id+'.json'),proof)
 def intercept(argv,*a,**kw):
  if '--serve' in argv and any(Path(str(v)).name=='persistent.py' for v in argv):
   launch_path=Path(argv[argv.index('--serve')+1]);launch=p.read(launch_path);require(Path(launch['root']).resolve()==root,'Worker spawn root differs')
   replacement=[PYTHON,'-I','-B',str(Path(__file__).with_name('ownership_shim.py')),'--serve',str(launch_path),'--probe-id',args.probe_id,'--scenario',config['scenario']]
   child=REAL_POPEN(replacement,*a,**kw);spawns=p.read(root/'WORKER_SPAWNS.json');spawns.append(dict(pid=child.pid,parent_pid=os.getpid(),root=str(root),probe_id=args.probe_id,generation=launch['generation']));p.write(root/'WORKER_SPAWNS.json',spawns);return child
  return REAL_POPEN(argv,*a,**kw)
 p.subprocess.Popen=intercept
 try:value=life.execute(root,sid,backend='warm',command_id=args.command_id);code=0 if value.get('status')=='PASS' else 2
 except Exception as exc:value=failure(exc);code=2
 p.write(root/('HELPER-RESULT-'+args.helper_id+'.json'),dict(exit_code=code,result=value,proof=proof));raise SystemExit(code)
def fixture(root,scenario,probe_id):
 require(not root.exists(),'Fresh tiny fixture required');root.mkdir();desc=approved_sessions()[0];sid=session_key(desc);registry=Registry.create(root/'registry',approved_sessions());life.write(root/'FIXTURE.json',dict(profile=life.PROFILE,root=str(root),owner=life.owner(),operational_ready=False));(root/'immutable.json').write_text('{}')
 for name in ('coordinator.sqlite3','worker_owner.sqlite3','worker_operation.sqlite3'):
  connection=sqlite3.connect(root/name);connection.close()
 life.write(root/'FIXTURE_MANIFEST.json',dict(profile=life.PROFILE,root=str(root),owner=life.owner(),sessions=approved_sessions(),registry_identity=registry.identity,inputs={'immutable.json':life.sha(root/'immutable.json')},code=life.code_pins(),operational_ready=False))
 hashes={}
 for selected in approved_sessions():
  directory=root/'sessions'/session_key(selected)/'native';directory.mkdir(parents=True);(directory/'events.sqlite3').write_bytes(b'NON_NATIVE_SYNTHETIC_PACKAGE');hashes[session_key(selected)]=life.sha(directory/'events.sqlite3')
 runtime='E:/r3b/ex638' if desc['runtime'].startswith('638') else 'E:/r3b/exa25';assets='E:/r3b/as638' if desc['runtime'].startswith('638') else 'E:/r3b/asa25';directory=root/'sessions'/sid
 life.write(directory/'request.json',dict(runner_descriptor=desc,directory=str(directory.resolve()),adapter_root=str(REPO),runtime_root=runtime,assets_root=assets,runtime_commit=desc['runtime']))
 life.write(root/'FIXTURE_PREFLIGHT.json',dict(native_hashes=hashes,status='PREFLIGHT_PASS',manifest_sha256=life.sha(root/'FIXTURE_MANIFEST.json'),sessions=[session_key(d) for d in approved_sessions()]));life.seal(root)
 life.write(root/'OWNERSHIP_PROBE.json',dict(root=str(root),scenario=scenario,probe_id=probe_id,native_requests=0));p.write(root/'WORKER_SPAWNS.json',[]);p.write(root/'MOCK_DISPATCH_COUNT.json',dict(count=0,native_requests=0));return root

def worker_handle(pid):
 if os.name!='nt':raise RuntimeError('UNKNOWN: exact worker-exit handle proof implemented only on Windows')
 import ctypes
 kernel=ctypes.windll.kernel32;kernel.OpenProcess.argtypes=[ctypes.c_ulong,ctypes.c_int,ctypes.c_ulong];kernel.OpenProcess.restype=ctypes.c_void_p
 handle=kernel.OpenProcess(0x00100000,False,pid) # SYNCHRONIZE only; never terminate worker
 require(bool(handle),'Owned worker process handle unavailable');return handle
def wait_worker(handle,timeout=45):
 import ctypes
 kernel=ctypes.windll.kernel32;kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_ulong];kernel.WaitForSingleObject.restype=ctypes.c_ulong
 require(kernel.WaitForSingleObject(handle,int(timeout*1000))==0,'Owned worker did not exit; retain root')
def close_worker_handle(handle):
 import ctypes
 ctypes.windll.kernel32.CloseHandle.argtypes=[ctypes.c_void_p];ctypes.windll.kernel32.CloseHandle(handle)
def run(args):
 sys.addaudithook(life.deny_network);out=args.output.resolve();require(not out.exists(),'New output directory required');out.mkdir(parents=True);frozen=life.code_pins();report=dict(status='STARTED',profile='R36B2_MOCK_PROCESS_OWNERSHIP_ONLY',code_pins=frozen,harness_sha256=sha(__file__),shim_sha256=sha(Path(__file__).with_name('ownership_shim.py')),native_requests=0,provider_calls=0,retrieval_calls=0,cases=[],commands=[],checks=[],limitations=['Tiny fixture has synthetic native database bytes and synthetic preflight/seal; native worker.main is replaced by a barrier/mock result writer.','Mock dispatch count and reply are not native receipt/cite/delivery guard or inference evidence.','Uses base Python interpreter for exact helper PID/parent ownership; missing runtime imports fail with retained artifacts.','Public STOP is attempted through real CLI; if tiny fixture cannot provide sufficient package proof, STOP evidence is UNKNOWN.','Unknown/failing roots and live helper/worker processes are retained; no broad PID enumeration or cleanup kill.'])
 def save():life.write(out/'PROCESS_OWNERSHIP_PROBES.json',report)
 children=[];worker_handles=[]
 def spawn(root,nonce,helper_id,cid):
  require(life.code_pins()==frozen,'Production code changed');entry=dict(role='CONTROLLER',root=str(root),probe_id=nonce,helper_id=helper_id,command_id=cid,status='STARTING');report['commands'].append(entry);save();stdout=(out/(helper_id+'.stdout.txt')).open('w');stderr=(out/(helper_id+'.stderr.txt')).open('w')
  try:child=REAL_POPEN([PYTHON,'-B',str(Path(__file__).resolve()),'--controller','--root',str(root),'--probe-id',nonce,'--helper-id',helper_id,'--command-id',cid],cwd=REPO,stdout=stdout,stderr=stderr)
  finally:stdout.close();stderr.close()
  children.append(child);entry.update(pid=child.pid,status='RUNNING');save();proof=wait_file(root/('HELPER-'+helper_id+'.json'));require(proof['pid']==child.pid and proof['parent_pid']==os.getpid() and proof['root']==str(root) and proof['probe_id']==nonce and proof['helper_id']==helper_id and proof['harness_sha256']==report['harness_sha256'],'Owned helper PID/root/generation proof differs');entry['helper_proof']=proof;save();return child,entry
 def finish(child,entry,root):
  code=child.wait(timeout=45);value=wait_file(root/('HELPER-RESULT-'+entry['helper_id']+'.json'));require(value['exit_code']==code,'Helper exit proof differs');entry.update(status='COMPLETE',exit_code=code,result=value['result']);save();return value['result']
 def check(name,ok,**evidence):
  report['checks'].append(dict(case=name,status='PASS' if ok else 'FAIL',**evidence));save();require(ok,name)
 save()
 try:
  for scenario in ('coordinator_death','stop'):
   nonce=uuid.uuid4().hex;root=Path(tempfile.gettempdir())/('r36b1-own-'+uuid.uuid4().hex[:8]);case=dict(scenario=scenario,root=str(root),probe_id=nonce,status='PREPARING',native_requests=0);report['cases'].append(case);save();fixture(root,scenario,nonce);case['status']='STARTED';save();cid='one-explicit-mock-command';first,e1=spawn(root,nonce,scenario+'-controller1',cid);entered=wait_file(root/'MOCK_OPERATION_ENTERED.json');shim=wait_file(root/'SHIM_PROCESS.json');spawns=p.read(root/'WORKER_SPAWNS.json');require(len(spawns)==1 and shim['pid']==spawns[0]['pid'] and shim['parent_pid']==first.pid and spawns[0]['parent_pid']==first.pid and shim['generation']==spawns[0]['generation'] and entered['generation']==shim['generation'],'Worker process ancestry/generation proof differs');case['worker_proof']=shim;owned_worker=worker_handle(shim['pid']);worker_handles.append(owned_worker);save()
   check(scenario+'_owner_and_operation_held',not p.free(root/'worker_owner.sqlite3') and not p.free(root/'worker_operation.sqlite3'))
   if scenario=='coordinator_death':
    second,e2=spawn(root,nonce,'concurrent-controller2',cid);blocked=finish(second,e2,root);check('concurrent_controller_busy_no_spawn',blocked.get('error_code')=='BUSY_OR_STORAGE_ERROR' and len(p.read(root/'WORKER_SPAWNS.json'))==1 and p.read(root/'MOCK_DISPATCH_COUNT.json')['count']==0)
    # Terminate ONLY the Popen handle created above, after exact PID/root/parent/
    # helper nonce proof. Never enumerate or terminate an unknown PID/worker.
    require(first.poll() is None and e1['helper_proof']['pid']==first.pid,'Owned coordinator no longer live');e1['pending_action']='TERMINATE_PROVED_OWN_CONTROLLER_ONLY';save();first.terminate();e1.update(status='TERMINATED_OWNED_CONTROLLER',exit_code=first.wait(timeout=20));save()
    check('worker_outlives_coordinator_owns_operation',not p.free(root/'worker_owner.sqlite3') and not p.free(root/'worker_operation.sqlite3') and p.free(root/'coordinator.sqlite3'))
    third,e3=spawn(root,nonce,'after-death-controller3',cid);uncertain=finish(third,e3,root);check('old_worker_alive_pending_no_spawn_no_resend',uncertain.get('error_code')=='COMMAND_OUTCOME_UNKNOWN_NO_RESEND' and len(p.read(root/'WORKER_SPAWNS.json'))==1 and p.read(root/'MOCK_DISPATCH_COUNT.json')['count']==0)
    p.write(root/'MOCK_RELEASE.json',dict(probe_id=nonce,generation=shim['generation']));wait_file(root/'worker_mailbox/replies'/str(cid+'.json'));fourth,e4=spawn(root,nonce,'lost-ack-controller4',cid);replayed=finish(fourth,e4,root);check('lost_ack_replay_zero_new_mock_dispatch',replayed.get('replayed_response') is True and replayed.get('new_http_mock_calls')==0 and len(p.read(root/'WORKER_SPAWNS.json'))==1 and p.read(root/'MOCK_DISPATCH_COUNT.json')['count']==1)
   else:
    entry=dict(role='PUBLIC_STOP',root=str(root),probe_id=nonce,status='STARTING');report['commands'].append(entry);save();stdout=out/'public-stop.stdout.json';stderr=out/'public-stop.stderr.txt'
    with stdout.open('w') as output,stderr.open('w') as errors:
     stop=REAL_POPEN([PYTHON,'-B','-m','pipeline_v2.experiments.cm4_r36_runner','stop','--root',str(root)],cwd=REPO,stdout=output,stderr=errors);entry.update(pid=stop.pid,status='RUNNING');save();stop_code=stop.wait(timeout=45)
    stopped=p.read(stdout);entry.update(status='COMPLETE',exit_code=stop_code,result=stopped);save()
    if stop_code!=0 or stopped.get('status')!='STOP_REQUESTED':case.update(status='UNKNOWN',reason='Public STOP not supported by tiny fixture proof');save();raise RuntimeError(case['reason'])
    check('public_stop_during_operation',Registry(root/'registry').stopped() and not p.free(root/'worker_operation.sqlite3'));p.write(root/'MOCK_RELEASE.json',dict(probe_id=nonce,generation=shim['generation']));aborted=finish(first,e1,root);check('mock_worker_stop_before_dispatch',aborted.get('mock_stop_checked') is True and p.read(root/'MOCK_DISPATCH_COUNT.json')['count']==0)
    second,e2=spawn(root,nonce,'stop-controller2','forbidden-after-stop');rejected=finish(second,e2,root);check('public_execute_rejected_after_stop',rejected.get('error_code')=='PRECONDITION_FAILED' and 'STOP' in rejected.get('message','') and len(p.read(root/'WORKER_SPAWNS.json'))==1 and p.read(root/'MOCK_DISPATCH_COUNT.json')['count']==0)
   # Retire actual serve and observe lifetime lease THROUGH the delayed close.
   import threading
   retired={};thread=threading.Thread(target=lambda:retired.update(p.retire(root,timeout=20)));thread.start();wait_file(root/'MOCK_CLOSE_BEGIN.json');observed=0;deadline=time.monotonic()+20
   while not (root/'MOCK_CLOSE_END.json').exists() and time.monotonic()<deadline:require(not p.free(root/'worker_owner.sqlite3'),'Owner released during cleanup');observed+=1;time.sleep(.02)
   thread.join(timeout=25)
   if scenario=='coordinator_death' and observed==0:raise RuntimeError('UNKNOWN: cleanup completed before owner-lease observation; retain fixture, do not claim proof')
   check(scenario+'_retire_cleanup_lease',not thread.is_alive() and retired.get('status')=='RETIRED' and p.free(root/'worker_owner.sqlite3') and p.free(root/'worker_operation.sqlite3') and (observed>0 or (root/'MOCK_CLOSE_END.json').exists()),observed_owner_busy_samples=observed,observation_scope='OWNER_HELD_DURING_CLOSE' if observed else 'EXIT_AFTER_CLOSE_ONLY')
   wait_worker(owned_worker);close_worker_handle(owned_worker);worker_handles.remove(owned_worker);case['worker_exit_proven_by_owned_handle']=True;save()
   check(scenario+'_no_native_or_provider_work',not list(root.rglob('HTTP_MOCK.jsonl')) and not Registry(root/'registry').status()['attempts']);case.update(status='PASS',cleanup_pending=True);save()
   # Delete only this verified fixture after all owned processes have exited
   # their worker leases. Never delete a failing/UNKNOWN fixture.
   require(root.resolve().parent==Path(tempfile.gettempdir()).resolve() and root.name.startswith('r36b1-own-') and p.read(root/'OWNERSHIP_PROBE.json')['probe_id']==nonce,'Cleanup root proof differs');shutil.rmtree(root);require(not root.exists(),'Windows cleanup failed');case.update(cleanup_pending=False,windows_cleanup='PASS',root_removed=True);save()
  report.update(status='PASS_MOCK_PROCESS_OWNERSHIP',native_requests=0,provider_calls=0);save();return report
 except BaseException as exc:
  report.update(status='UNKNOWN_EVIDENCE_RETAINED' if isinstance(exc,(TimeoutError,RuntimeError)) else 'FAIL_EVIDENCE_RETAINED',error=type(exc).__name__+': '+str(exc),no_auto_kill_or_retry=True,retained_live_processes_possible=True);save();raise
 finally:
  for handle in worker_handles:close_worker_handle(handle)

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path);parser.add_argument('--controller',action='store_true');parser.add_argument('--root',type=Path);parser.add_argument('--probe-id');parser.add_argument('--helper-id');parser.add_argument('--command-id');args=parser.parse_args()
 if args.controller:controller(args)
 if args.output is None:parser.error('--output required for explicit probe launch')
 value=run(args);print(json.dumps(dict(status=value['status'],native_requests=0,provider_calls=0)))
if __name__=='__main__':main()
