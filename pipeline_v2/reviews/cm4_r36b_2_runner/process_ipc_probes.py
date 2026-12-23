"""Process/IPC probes using actual client/server plus delay-only startup shim.
The startup fixture has no native model work; replay uses a pre-existing mock reply.
"""
import datetime,json,sqlite3,subprocess,sys,threading,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life,persistent as p,test_lifecycle as fixtures
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key
REAL_POPEN=subprocess.Popen
def no_worker_spawn(argv,*a,**k):
 if '--serve' in argv and any(Path(str(v)).name=='persistent.py' for v in argv):raise AssertionError('Replay must not spawn a worker')
 return REAL_POPEN(argv,*a,**k)
sys.addaudithook(life.deny_network);out=Path(__file__).parent;checks=[];desc=approved_sessions()[0];sid=session_key(desc)
def fixture():
 t=fixtures.LifecycleTests();t.setUp();t.sealed()
 for name in ('worker_owner.sqlite3','worker_operation.sqlite3'):
  db=sqlite3.connect(t.root/name);db.close()
 return t
# Only the client transport is mocked: a previous, already-durable reply.
t=fixture()
try:
 box=t.root/'worker_mailbox';cid='known-reply';cmd=dict(command_id=cid,generation='mock-generation',session_id=sid,backend='warm',worker_sha256=life.sha(Path(life.__file__).with_name('native_worker.py')));reply=dict(status='PASS',command_id=cid,worker_generation=cmd['generation'],session_id=sid,backend='warm',executed_worker_sha256=cmd['worker_sha256'],http_mock_calls=1);p.write(box/'commands'/f'{cid}.json',cmd);p.write(box/'replies'/f'{cid}.json',reply)
 with patch.object(p.subprocess,'Popen',side_effect=no_worker_spawn):
  with life.lease(t.root):value=p.dispatch(t.root,desc,backend='warm',command_id=cid)
 assert value['replayed_response'] and value['new_http_mock_calls']==0;checks.append(dict(case='known_reply_replay_no_spawn_no_send',status='PASS',new_http=0))
 for key in ('command_id','worker_generation','session_id','backend','executed_worker_sha256'):
  p.write(box/'replies'/f'{cid}.json',dict(reply,**{key:'wrong'}))
  with patch.object(p.subprocess,'Popen',side_effect=no_worker_spawn):
   try:
    with life.lease(t.root):p.dispatch(t.root,desc,backend='warm',command_id=cid)
    raise AssertionError('Invalid reply accepted')
   except ValueError:pass
  checks.append(dict(case='wrong_reply_'+key,status='PASS',new_http=0))
finally:t.tearDown();assert not t.root.exists()
# Actual source server: force STARTING to exceed the public 30-second deadline.
t=fixture();children=[];spawn_events=[];original_popen=subprocess.Popen;retire_result={};thread=None
try:
 runtime='E:/r3b/ex638' if desc['runtime'].startswith('638') else 'E:/r3b/exa25';assets='E:/r3b/as638' if desc['runtime'].startswith('638') else 'E:/r3b/asa25';directory=t.root/'sessions'/sid
 p.write(directory/'request.json',dict(runner_descriptor=desc,directory=str(directory.resolve()),adapter_root=str(Path(__file__).resolve().parents[3]),runtime_root=runtime,assets_root=assets,runtime_commit=desc['runtime']))
 def intercept(argv,*a,**k):
  if '--serve' in argv and any(Path(str(v)).name=='persistent.py' for v in argv):
   launch=argv[argv.index('--serve')+1];argv=[sys.executable,'-I','-B',str(out/'slow_startup_shim.py'),'--serve',str(launch)];spawn_events.append(dict(at=time.time()));child=original_popen(argv,*a,**k);children.append(child);return child
  return original_popen(argv,*a,**k)
 with patch.object(p.subprocess,'Popen',side_effect=intercept):
  begin=time.perf_counter()
  with life.lease(t.root):first=p.dispatch(t.root,desc,backend='warm',command_id='slow-startup')
  assert first['error_code']=='WORKER_STARTUP_UNKNOWN_NO_SEND' and not (t.root/'worker_mailbox/PENDING.json').exists()
  with life.lease(t.root):second=p.dispatch(t.root,desc,backend='warm',command_id='second-controller')
  assert second['error_code']=='WORKER_STARTING_NO_SEND' and len(spawn_events)==1;checks.append(dict(case='startup_timeout_second_controller_no_spawn',status='PASS',elapsed_seconds=time.perf_counter()-begin,spawn_count=1,new_http=0))
 def retire():retire_result.update(p.retire(t.root,timeout=20))
 thread=threading.Thread(target=retire);thread.start();deadline=time.monotonic()+20
 while not (t.root/'probe-close-begin.json').exists() and time.monotonic()<deadline:time.sleep(.02)
 assert (t.root/'probe-close-begin.json').exists(),'Cleanup hook never reached';observations=0
 while not (t.root/'probe-close-end.json').exists() and time.monotonic()<deadline:
  assert not p.free(t.root/'worker_owner.sqlite3'),'Owner released before cleanup ended';observations+=1;time.sleep(.02)
 thread.join(timeout=5);assert not thread.is_alive() and retire_result['status']=='RETIRED' and observations>0
 for child in children:assert child.wait(timeout=10)==0
 assert p.free(t.root/'worker_owner.sqlite3') and p.free(t.root/'worker_operation.sqlite3');assert not list(t.root.rglob('HTTP_MOCK.jsonl'));checks.append(dict(case='actual_serve_owner_held_through_slow_cleanup',status='PASS',locked_observations=observations,new_http=0))
finally:
 if thread is not None:thread.join(timeout=25)
 for child in children:
  if child.poll() is None:raise RuntimeError('Probe worker still alive; preserve '+str(t.root))
 t.tearDown();assert not t.root.exists()
value=dict(profile='R36B2_INDEPENDENT_PROCESS_IPC_PROBES',status='PASS',checks=checks,production_code_modified=False,actual_native_requests=0,provider_calls=0,windows_cleanup='PASS',notes=['Known reply is an explicit mocked pre-existing transport result; this does not prove native receipt/cite execution.','Startup/cleanup uses actual persistent.serve with delay-only fixture hooks; worker.main is never invoked.','No private capability or launch journal is copied to this report.']);(out/'PROCESS_IPC_PROBES.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf8');print(json.dumps(dict(status='PASS',checks=len(checks))))
