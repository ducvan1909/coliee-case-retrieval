"""REPRO_V3: mock mailbox processes only; no Engine or historical fixture access.
Run from repository root with project Python -B. Failure retains owned roots.
"""
import sys,pathlib,tempfile,sqlite3,subprocess,time,json,shutil,types
from unittest.mock import patch
REPO=pathlib.Path.cwd();assert (REPO/'pipeline_v2/experiments/cm4_r36_runner/persistent.py').is_file();sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import persistent as p,lifecycle as life
sys.addaudithook(life.deny_network)
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key
CHILD=r"""
import sys,pathlib,time,json,os,sqlite3,types
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path.cwd()))
from pipeline_v2.experiments.cm4_r36_runner import persistent as p,lifecycle as life
sys.addaudithook(life.deny_network)
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions
r=pathlib.Path(sys.argv[1]);mode=sys.argv[2];box=r/'worker_mailbox';command=p.read(box/'commands/unit.json');reply=p.read(r/'seed.json')
if mode=='poll':
 with p.lock(r/'worker_owner.sqlite3'):
  p.write(r/'ready',{});deadline=time.monotonic()+4;missing=0
  while time.monotonic()<deadline:
   missing+=p.read_optional(box/'PENDING.json') is None
   if (r/'done').exists():break
   time.sleep(.001)
  assert missing>0;print(json.dumps({'missing':missing}))
elif mode.startswith('controller'):
 p.write(r/(mode+'.ready'),{});deadline=time.monotonic()+4
 while not (r/'go').exists():
  assert time.monotonic()<deadline;time.sleep(.005)
 try:
  with life.lease(r):
   time.sleep(.15);desc=approved_sessions()[0]
   with patch.object(life,'package',return_value=(r,{'sessions':[desc]},types.SimpleNamespace())),patch.object(p.subprocess,'Popen',side_effect=AssertionError('No send')):
    value=p.dispatch(r,desc,backend='warm',command_id='unit')
   assert value['new_http_mock_calls']==0;print(json.dumps({'result':'REPLAY'}))
 except sqlite3.OperationalError:print(json.dumps({'result':'BUSY'}))
else:
 with life.lease(r),p.lock(r/'worker_dispatch.sqlite3'):
  p.write(box/'replies/unit.json',reply)
  if mode=='reply':os._exit(17)
  original=p.write
  def write(path,value):
   original(path,value)
   if pathlib.Path(path)==box/'acks/unit.json' and mode=='ack':os._exit(17)
  def delete(*args):os._exit(17)
  with patch.object(p,'write',side_effect=write):
   if mode=='delete':
    with patch.object(p,'delete_matching_pending',side_effect=delete):p._ack(box,command,reply,replayed=True)
   else:p._ack(box,command,reply,replayed=True)
 raise AssertionError('Crash checkpoint missed')
"""
roots=[];children=[];results=[]
def fixture():
 root=pathlib.Path(tempfile.mkdtemp(prefix='r36b1-ipcv3-')).resolve();roots.append(root)
 for name in ['coordinator','worker_dispatch','worker_operation','worker_owner']:
  db=sqlite3.connect(root/(name+'.sqlite3'));db.close()
 box=root/'worker_mailbox';sid=session_key(approved_sessions()[0]);command=dict(command_id='unit',generation='mock',session_id=sid,backend='warm',worker_sha256='mock');reply=dict(status='PASS',command_id='unit',worker_generation='mock',session_id=sid,backend='warm',executed_worker_sha256='mock',http_mock_calls=1,rows=[{'committed':True}])
 p.write(box/'commands/unit.json',command);p.write(box/'PENDING.json',command);p.write(root/'seed.json',reply);(root/'HTTP_MOCK.jsonl').write_bytes(b'mock-journal-unchanged');return root,box,command,reply
def start(root,mode):
 child=subprocess.Popen([sys.executable,'-B','-c',CHILD,str(root),mode],cwd=REPO,stdout=subprocess.PIPE,stderr=subprocess.PIPE);children.append(child);return child
def wait_file(path):
 deadline=time.monotonic()+5
 while not path.exists():
  assert time.monotonic()<deadline;time.sleep(.005)
def finish(child,expected=0):
 out,err=child.communicate(timeout=9);assert child.returncode==expected,(child.returncode,err.decode());return json.loads(out) if out else None
def reconcile(root,box,command,reply):
 with life.lease(root),p.lock(root/'worker_owner.sqlite3'),p.lock(root/'worker_operation.sqlite3'),p.lock(root/'worker_dispatch.sqlite3'):
  value=p._ack(box,command,p.checked_reply(box/'replies/unit.json',command),replayed=True)
 assert value['new_http_mock_calls']==0 and not (box/'PENDING.json').exists()
try:
 root,box,command,reply=fixture();p.write(box/'replies/unit.json',reply);child=start(root,'poll');wait_file(root/'ready');p._ack(box,command,reply,replayed=True);time.sleep(.1);p.write(root/'done',{});results.append({'poll':finish(child)})
 root,box,command,reply=fixture();p.write(box/'replies/unit.json',reply);one=start(root,'controller1');two=start(root,'controller2');wait_file(root/'controller1.ready');wait_file(root/'controller2.ready');p.write(root/'go',{});values=[finish(one),finish(two)];assert any(v['result']=='REPLAY' for v in values) and all(v['result'] in ('REPLAY','BUSY') for v in values);results.append({'controllers':values})
 for mode in ['reply','ack','delete']:
  root,box,command,reply=fixture();finish(start(root,mode),17);assert (box/'PENDING.json').exists();reconcile(root,box,command,reply);snapshot={str(f.relative_to(root)):f.read_bytes() for f in root.rglob('*') if f.is_file()};reconcile(root,box,command,reply);assert snapshot=={str(f.relative_to(root)):f.read_bytes() for f in root.rglob('*') if f.is_file()};results.append({'crash':mode,'new_http':0})
 for root in roots:assert (root/'HTTP_MOCK.jsonl').read_bytes()==b'mock-journal-unchanged'
 for child in children:assert child.poll() is not None;child.stdout.close();child.stderr.close()
 for root in roots:
  assert root.parent==pathlib.Path(tempfile.gettempdir()).resolve() and root.name.startswith('r36b1-ipcv3-') and not root.is_symlink();shutil.rmtree(root);assert not root.exists()
 print(json.dumps({'profile':'REPRO_V3_MOCK_IPC_NOT_NATIVE_RUNTIME','status':'PASS','cases':results,'children_exited':len(children),'windows_roots_cleaned':len(roots),'new_native_requests':0,'old_root_calls':0}))
except BaseException:
 print(json.dumps({'status':'FAIL_RETAINED','roots':list(map(str,roots)),'no_kill_retry_or_resend':True}));raise
