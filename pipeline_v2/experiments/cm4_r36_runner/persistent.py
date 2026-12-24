"""Fixture-only command journal and a single session worker. JSON IPC; no sockets.
Cold and warm share command identity and lifetime ownership. No automatic retries.
"""
import argparse,contextlib,hashlib,json,os,re,sqlite3,subprocess,sys,time,uuid,tempfile,csv,gc
SERVE_ENTRY_WALL=time.perf_counter();SERVE_ENTRY_CPU=time.process_time()
from pathlib import Path

IO_ATTEMPTS=6
class UnsupportedAtomicCleanup(ValueError):pass
class MailboxCleanupError(ValueError):
 def __init__(self,result,ack_durable=True,error_code='MAILBOX_CLEANUP_PERMISSION',replayed=False):
  super().__init__('Known reply mailbox cleanup blocked')
  committed=result.get('status')=='PASS' and (result.get('reconciled_command_without_send') is True or bool(result.get('rows')) and all(r.get('committed') is True for r in result['rows']))
  execution=result.get('status') if result.get('status') in ('PASS','FAIL','UNKNOWN','BLOCKED') else 'UNRECOGNIZED'
  count=result.get('http_mock_calls');count=count if type(count) is int and count in (0,1) else None
  self.public_result=dict(status='COMMITTED_CLEANUP_BLOCKED' if committed else 'ACKNOWLEDGED_CLEANUP_BLOCKED',committed=committed,ack_durable=ack_durable,execution_status=execution,historical_http_mock_calls=count,new_http_mock_calls=0 if replayed else count,no_automatic_retry=True,operational_ready=False,error_code=error_code)
def io_retry(operation):
 for attempt in range(IO_ATTEMPTS):
  try:return operation()
  except PermissionError as exc:
   if getattr(exc,'winerror',None) not in (5,32,33) and getattr(exc,'errno',None)!=13:raise
   if attempt+1==IO_ATTEMPTS:raise
   time.sleep(.01*(2**attempt))
def read(p):return json.loads(io_retry(lambda:Path(p).read_text(encoding='utf8')))
def read_optional(p):
 try:return read(p)
 except FileNotFoundError:return None
def write(p,v):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.tmp-'+uuid.uuid4().hex);text=json.dumps(v,ensure_ascii=False,indent=2)+'\n';io_retry(lambda:tmp.write_text(text,encoding='utf8'));io_retry(lambda:os.replace(tmp,p))
def sha(p):return hashlib.sha256(io_retry(lambda:Path(p).read_bytes())).hexdigest()
def delete_matching_pending(path,expected):
 if os.name!='nt':raise UnsupportedAtomicCleanup('Atomic pending cleanup is unsupported on this platform')
 import ctypes
 from ctypes import wintypes as w
 k=ctypes.windll.kernel32;k.CreateFileW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,ctypes.c_void_p,w.DWORD,w.DWORD,ctypes.c_void_p];k.CreateFileW.restype=w.HANDLE;k.CloseHandle.argtypes=[w.HANDLE]
 h=k.CreateFileW(str(path),0x80000000|0x00010000,1,None,3,0x00200000,None) # OPEN_REPARSE_POINT; READ+DELETE, share READ only
 if h==ctypes.c_void_p(-1).value:raise ctypes.WinError()
 try:
  class Attributes(ctypes.Structure):_fields_=[('FileAttributes',w.DWORD),('ReparseTag',w.DWORD)]
  attrs=Attributes();k.GetFileInformationByHandleEx.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD];k.GetFileType.argtypes=[w.HANDLE]
  if not k.GetFileInformationByHandleEx(h,9,ctypes.byref(attrs),ctypes.sizeof(attrs)):raise ctypes.WinError()
  if attrs.FileAttributes & (0x400|0x10) or k.GetFileType(h)!=1:raise ValueError('Pending is not a regular non-reparse file')
  name=ctypes.create_unicode_buffer(32768);k.GetFinalPathNameByHandleW.argtypes=[w.HANDLE,w.LPWSTR,w.DWORD,w.DWORD];length=k.GetFinalPathNameByHandleW(h,name,len(name),0)
  if not length or length>=len(name):raise ValueError('Pending physical path unavailable')
  actual=name.value
  if actual.startswith('\\\\?\\'):actual=actual[4:]
  if os.path.normcase(os.path.normpath(actual))!=os.path.normcase(os.path.abspath(path)):raise ValueError('Pending physical path differs')
  size=ctypes.c_longlong();k.GetFileSizeEx.argtypes=[w.HANDLE,ctypes.POINTER(ctypes.c_longlong)]
  if not k.GetFileSizeEx(h,ctypes.byref(size)):raise ctypes.WinError()
  if size.value!=len(expected):raise ValueError('Pending changed; cleanup refused')
  data=ctypes.create_string_buffer(size.value);count=w.DWORD();k.ReadFile.argtypes=[w.HANDLE,ctypes.c_void_p,w.DWORD,ctypes.POINTER(w.DWORD),ctypes.c_void_p]
  if not k.ReadFile(h,data,size.value,ctypes.byref(count),None):raise ctypes.WinError()
  if count.value!=len(expected) or data.raw!=expected:raise ValueError('Pending changed; cleanup refused')
  delete=w.BOOL(True);k.SetFileInformationByHandle.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD]
  if not k.SetFileInformationByHandle(h,4,ctypes.byref(delete),ctypes.sizeof(delete)):raise ctypes.WinError()
 finally:k.CloseHandle(h)
@contextlib.contextmanager
def lock(path):
 db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=rw',uri=True,timeout=0)
 try:db.execute('BEGIN EXCLUSIVE');yield
 finally:db.rollback();db.close()
def free(path):
 try:
  with lock(path):pass
  return True
 except sqlite3.OperationalError:return False
def error(code,**kw):return dict(status='UNKNOWN',error_code=code,operational_ready=False,**kw)
def inspect_worker(root):
 root=Path(root);path=root/'worker_mailbox/OWNER.json'
 if not path.exists():return dict(status='ABSENT',owner_live=not free(root/'worker_owner.sqlite3'))
 value=read(path);return {k:v for k,v in dict(value,owner_live=not free(root/'worker_owner.sqlite3')).items() if k!='capability'}
def retire(root,timeout=30):
 root=Path(root);box=root/'worker_mailbox';info=read(box/'OWNER.json') if (box/'OWNER.json').exists() else {}
 if free(root/'worker_owner.sqlite3'):return dict(status='RETIRED',operational_ready=False)
 if not free(root/'worker_operation.sqlite3'):return error('WORKER_BUSY_CANNOT_RETIRE')
 write(box/'RETIRE.json',dict(generation=info.get('generation'),capability=info.get('capability')))
 started=time.monotonic()
 while time.monotonic()-started<timeout:
  if free(root/'worker_owner.sqlite3'):return dict(status='RETIRED',operational_ready=False)
  time.sleep(.05)
 return error('WORKER_RETIRE_UNCONFIRMED')
def checked_reply(path,command):
 value=read(path)
 for key,wanted in (('command_id',command['command_id']),('worker_generation',command['generation']),('session_id',command['session_id']),('backend',command['backend']),('executed_worker_sha256',command['worker_sha256'])):
  if value.get(key)!=wanted:raise ValueError('Durable reply binding differs: '+key)
 return value
def _ack_impl(box,pending,result,replayed=False):
 reply=box/'replies'/str(pending['command_id']+'.json');raw=io_retry(reply.read_bytes);value=json.loads(raw)
 for key,wanted in (('command_id',pending['command_id']),('worker_generation',pending['generation']),('session_id',pending['session_id']),('backend',pending['backend']),('executed_worker_sha256',pending['worker_sha256'])):
  if value.get(key)!=wanted:raise ValueError('Durable reply binding differs: '+key)
 if value!=result:raise ValueError('Reply changed before acknowledgement')
 if read(box/'commands'/str(pending['command_id']+'.json'))!=pending:raise ValueError('Command changed before acknowledgement')
 target=box/'PENDING.json'
 try:pending_bytes=io_retry(target.read_bytes)
 except FileNotFoundError:pending_bytes=None
 if pending_bytes is not None and json.loads(pending_bytes)!=pending:raise ValueError('Other pending command; cleanup refused')
 expected=dict(command_id=pending['command_id'],generation=pending['generation'],reply_sha256=hashlib.sha256(raw).hexdigest());ack=box/'acks'/str(pending['command_id']+'.json')
 try:existing=read_optional(ack)
 except PermissionError as exc:raise MailboxCleanupError(value,ack_durable=None,replayed=replayed) from exc
 if existing is not None and existing!=expected:raise ValueError('Existing ACK differs; cleanup refused')
 if existing is None:
  try:write(ack,expected)
  except PermissionError as exc:raise MailboxCleanupError(value,ack_durable=False,replayed=replayed) from exc
 if read(ack)!=expected or sha(reply)!=expected['reply_sha256']:raise ValueError('ACK/reply changed before cleanup')
 if pending_bytes is not None:
  try:io_retry(lambda:delete_matching_pending(target,pending_bytes))
  except PermissionError as exc:raise MailboxCleanupError(value,replayed=replayed) from exc
 return dict(result,replayed_response=replayed,new_http_mock_calls=0 if replayed else result.get('http_mock_calls',0),mailbox_cleanup_status='COMPLETE')

def _ack(box,pending,result,replayed=False):
 try:return _ack_impl(box,pending,result,replayed)
 except PermissionError as exc:raise MailboxCleanupError(result,ack_durable=None,replayed=replayed) from exc
 except UnsupportedAtomicCleanup as exc:raise MailboxCleanupError(result,ack_durable=True,error_code='MAILBOX_ATOMIC_CLEANUP_UNSUPPORTED',replayed=replayed) from exc

def dispatch(root,desc,mode='execute',fault=None,backend='cold',command_id=None,timeout=900):
 from . import lifecycle as life
 from .core import session_key
 root,manifest,registry=life.package(root);life.require(mode=='execute' and backend in ('cold','warm'),'Unsupported dispatch mode/backend');sid=session_key(desc);life.require(desc in manifest['sessions'],'Scope differs')
 box=root/'worker_mailbox';box.mkdir(exist_ok=True)
 # Coordinator lease belongs to caller. This additional lock serializes direct
 # clients too, including the interval waiting for a child response.
 dispatch_db=root/'worker_dispatch.sqlite3'
 if not dispatch_db.exists():
  db=sqlite3.connect(dispatch_db);db.close()
 with lock(dispatch_db):
  if (box/'PENDING.json').exists():
   pending=read(box/'PENDING.json');reply=box/'replies'/str(pending['command_id']+'.json')
   if pending['session_id']!=sid:return error('UNRECONCILED_COMMAND_OTHER_SESSION')
   if command_id is not None and pending['command_id']!=command_id:return error('UNRECONCILED_COMMAND_DIFFERENT_ID')
   if reply.exists():
    if not free(root/'worker_operation.sqlite3'):return error('REPLY_WORKER_STILL_BUSY_NO_RESEND',command_id=pending['command_id'])
    return _ack(box,pending,checked_reply(reply,pending),replayed=True)
   return error('COMMAND_OUTCOME_UNKNOWN_NO_RESEND',command_id=pending['command_id'])
  cid=command_id or uuid.uuid4().hex;life.require(bool(re.fullmatch(r'[A-Za-z0-9_-]{1,80}',cid)),'Invalid command id')
  reply=box/'replies'/str(cid+'.json');prior_cmd=box/'commands'/str(cid+'.json')
  if reply.exists():
   prior=read(prior_cmd);life.require(prior['session_id']==sid and prior['backend']==backend,'Command id binding differs')
   if not free(root/'worker_operation.sqlite3'):return error('REPLY_WORKER_STILL_BUSY_NO_RESEND',command_id=cid)
   return _ack(box,prior,checked_reply(reply,prior),replayed=True)
  if prior_cmd.exists():return error('COMMAND_ID_ALREADY_ADMITTED_NO_RESEND',command_id=cid)
  owner_path=box/'OWNER.json';owner=read(owner_path) if owner_path.exists() else None
  if not free(root/'worker_owner.sqlite3'):
   if not owner or owner['session_id']!=sid or owner['backend']!=backend or owner['worker_sha256']!=life.sha(Path(__file__).with_name('native_worker.py')):
    retired=retire(root)
    if retired['status']!='RETIRED':return retired
    owner=None
  else:
   if (box/'STARTUP.json').exists():return error('WORKER_STARTUP_UNRESOLVED_NO_SEND')
   owner=None
  if owner is not None and owner.get('status')=='STARTING':return error('WORKER_STARTING_NO_SEND')
  if owner is None:
   generation=uuid.uuid4().hex;capability=uuid.uuid4().hex+uuid.uuid4().hex
   launch=dict(generation=generation,capability=capability,session_id=sid,backend=backend,root=str(root),owner=life.owner(),descriptor=desc,worker_sha256=life.sha(Path(__file__).with_name('native_worker.py')),server_sha256=life.sha(Path(__file__)),code=manifest['code'])
   launch_path=box/('launch-'+generation+'.json');write(launch_path,launch);write(box/'STARTUP.json',dict(generation=generation,launch_path=str(launch_path),no_send_until_ready=True))
   args=[sys.executable,'-I','-B',str(Path(__file__).resolve()),'--serve',str(launch_path)]
   log=open(box/('server-'+generation+'.log'),'ab',buffering=0)
   try:subprocess.Popen(args,stdout=log,stderr=log,stdin=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),close_fds=True)
   finally:log.close()
   begin=time.monotonic()
   while time.monotonic()-begin<30:
    if owner_path.exists() and read(owner_path).get('generation')==generation and read(owner_path).get('status')=='IDLE' and not free(root/'worker_owner.sqlite3'):owner=read(owner_path);break
    time.sleep(.05)
   if owner is None:return error('WORKER_STARTUP_UNKNOWN_NO_SEND')
  prior_registry=registry.status();before_session=next(row for row in prior_registry['sessions'] if row['id']==sid)
  pending=dict(before_head=before_session['head'],before_attempt_ids=[row['id'] for row in prior_registry['attempts']],command_id=cid,generation=owner['generation'],capability=owner['capability'],session_id=sid,backend=backend,mode=mode,fault=fault,owner=life.owner(),descriptor=desc,worker_sha256=owner['worker_sha256'])
  write(box/'PENDING.json',pending);write(prior_cmd,pending)
  begin=time.monotonic()
  while time.monotonic()-begin<timeout:
   if reply.exists():
    if not free(root/'worker_operation.sqlite3') or (backend=='cold' and not free(root/'worker_owner.sqlite3')):
     time.sleep(.05);continue
    return _ack(box,pending,checked_reply(reply,pending))
   if free(root/'worker_owner.sqlite3'):
    # The worker can persist its reply and exit between the first exists()
    # probe and this lease observation. Recheck only after owner exit; never send.
    if not free(root/'worker_operation.sqlite3'):return error('REPLY_WORKER_STILL_BUSY_NO_RESEND',command_id=cid)
    if reply.exists():return _ack(box,pending,checked_reply(reply,pending))
    return error('WORKER_DIED_OUTCOME_UNKNOWN_NO_RESEND',command_id=cid)
   time.sleep(.05)
  return error('COMMAND_WAIT_TIMEOUT_NO_RESEND',command_id=cid)
def reconcile_pending(root,verified_reconcile_results):
 """Acknowledge one known committed command after explicit native recovery.
 Caller holds coordinator lease, retires worker, then supplies fresh full status.
 Zero-proof and UNKNOWN outcomes remain blocked; this function never dispatches.
 """
 from . import lifecycle as life
 from .core import Registry
 root,manifest,registry=life.package(root);box=root/'worker_mailbox';path=box/'PENDING.json'
 if not path.exists():return dict(status='NO_PENDING_COMMAND',operational_ready=False)
 if not free(root/'worker_owner.sqlite3') or not free(root/'worker_operation.sqlite3'):return error('COMMAND_WORKER_NOT_RETIRED')
 with lock(root/'worker_dispatch.sqlite3'):
  pending=read(path);reply=box/'replies'/str(pending['command_id']+'.json')
  if reply.exists():return _ack(box,pending,checked_reply(reply,pending),replayed=True)
  state=registry.status();sid=pending['session_id'];session=next(r for r in state['sessions'] if r['id']==sid)
  attempts=[r for r in state['attempts'] if r['id'] not in pending['before_attempt_ids'] and r['session_id']==sid]
  if len(attempts)!=1 or attempts[0]['state']!='COMMITTED' or any(r['state']!='COMMITTED' for r in state['attempts']):return error('COMMAND_RECONCILE_REQUIRES_ONE_KNOWN_COMMIT')
  attempt=attempts[0];receipt=json.loads(attempt['receipt'])
  if receipt.get('_registry_validated') is not True or receipt.get('session_id')!=sid or receipt.get('native_request_id')!=attempt['native_id']:return error('COMMAND_RECONCILE_RECEIPT_BINDING_DIFFERS')
  rows=verified_reconcile_results if isinstance(verified_reconcile_results,list) else [verified_reconcile_results]
  proof=next((r for r in rows if r.get('status')=='PASS' and r.get('session_id',r.get('native_terminal_proof',{}).get('session_id'))==sid and r.get('executed_worker_sha256')==pending['worker_sha256'] and r.get('final_head')==session['head']==attempt['native_head'] and r.get('native_pending') is False),None)
  if proof is None:return error('COMMAND_RECONCILE_NATIVE_PROOF_MISSING')
  if proof.get('native_db_sha256')!=sha(root/'sessions'/sid/'native/events.sqlite3'):return error('COMMAND_RECONCILE_NATIVE_DB_CHANGED')
  if any(r.get('status')=='BLOCKED' for r in proof.get('candidate_rows',[])):return error('COMMAND_RECONCILE_NATIVE_ACTION_BLOCKED')
  value=dict(proof,status='PASS',session_id=sid,command_id=pending['command_id'],worker_generation=pending['generation'],backend=pending['backend'],executed_worker_sha256=pending['worker_sha256'],reconciled_command_without_send=True,http_mock_calls=0)
  write(reply,value);return _ack(box,pending,value,replayed=True)
def serve(launch_path):
 def deny(event,args):
  if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Fixture worker network forbidden')
 sys.addaudithook(deny)
 launch=read(launch_path);original=Path(launch['root']);root=original.resolve();sid=launch['session_id'];adapter=Path(__file__).resolve().parents[3]
 def require(ok,reason):
  if not ok:raise ValueError(reason)
 require(root.parent==Path(tempfile.gettempdir()).resolve() and root.name.startswith('r36b1-') and not original.is_symlink() and not (hasattr(original,'is_junction') and original.is_junction()),'Server physical fixture root differs')
 require(Path(launch_path).resolve().parent==root/'worker_mailbox','Server launch path differs')
 actual_owner=next(csv.reader(subprocess.check_output(['whoami','/user','/fo','csv','/nh'],text=True,encoding='utf8').splitlines()))[-1] if os.name=='nt' else str(os.getuid())
 require(read(root/'FIXTURE.json')==dict(profile='CM4_R36B1_OFFLINE_FIXTURE',root=str(root),owner=actual_owner,operational_ready=False) and launch['owner']==actual_owner,'Server owner/profile differs')
 catalog=Path(__file__).with_name('approved.json');require(sha(catalog)=='f63e3c56b7b5d3f23da47579f25e6d662b4fa21e1b6c6f2b2445801485451623','Approved catalog differs')
 require(launch['descriptor'] in read(catalog),'Unapproved descriptor')
 require(hashlib.sha256(json.dumps(launch['descriptor'],sort_keys=True,separators=(',',':')).encode()).hexdigest()==sid,'Server session binding differs')
 directory=root/'sessions'/sid;req=read(directory/'request.json')
 require(req['runner_descriptor']==launch['descriptor'] and Path(req['directory']).resolve()==directory and Path(req['adapter_root']).resolve()==adapter,'Server request binding differs')
 views={Path('E:/r3b/ex638').resolve():Path('E:/r3b/as638').resolve(),Path('E:/r3b/exa25').resolve():Path('E:/r3b/asa25').resolve()}
 require(Path(req['runtime_root']).resolve() in views and Path(req['assets_root']).resolve()==views[Path(req['runtime_root']).resolve()],'Server runtime/assets view differs')
 require(sha(Path(__file__).with_name('native_worker.py'))==launch['worker_sha256'] and sha(Path(__file__))==launch['server_sha256'],'Server source revision differs')
 for name,expected in launch['code'].items():
  target=adapter/name.removeprefix('base_adapter/') if name.startswith('base_adapter/') else Path(__file__).parent/name
  require(target.is_file() and sha(target)==expected,'Server pinned adapter revision differs')
 require(subprocess.check_output(['git','-C',req['runtime_root'],'rev-parse','HEAD'],text=True,encoding='utf8').strip()==req['runtime_commit']==launch['descriptor']['runtime'],'Server runtime HEAD differs')
 box=root/'worker_mailbox';cache=None;owner_context=lock(root/'worker_owner.sqlite3');owner_context.__enter__()
 try:
  write(box/'OWNER.json',dict(launch,pid=os.getpid(),status='STARTING'))
  # Load pinned historical namespace before runner adapter modules, like cold worker.
  sys.path.insert(0,req['runtime_root']);import pipeline_v2,pipeline_v2.experiments
  if Path(pipeline_v2.__file__).resolve().parent.parent!=Path(req['runtime_root']).resolve():raise ValueError('Server runtime namespace differs')
  pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
  from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life,native_worker as worker
  from pipeline_v2.experiments.cm4_r36_runner.session_cache import SessionCache
  from pipeline_v2.experiments.cm4_r36_runner.resources import memory_usage
  sys.addaudithook(life.deny_network)
  root,manifest,registry=life.package(root);life.require(life.owner()==launch['owner'] and manifest['code']==launch['code'],'Worker launch binding differs')
  life.require(life.sha(Path(worker.__file__))==launch['worker_sha256'] and life.sha(Path(__file__))==launch['server_sha256'],'Worker launch revision differs')
  cache=SessionCache() if launch['backend']=='warm' else None
  write(box/'OWNER.json',dict(launch,pid=os.getpid(),status='IDLE'));io_retry(lambda:(box/'STARTUP.json').unlink(missing_ok=True))
  generation_startup=dict(wall_seconds=time.perf_counter()-SERVE_ENTRY_WALL,cpu_seconds=time.process_time()-SERVE_ENTRY_CPU,scope='server_module_entry_through_READY; before-command; excludes Python startup before module entry')
  while True:
   retire_path=box/'RETIRE.json'
   if retire_path.exists():
    stop=read(retire_path)
    if stop.get('generation')==launch['generation'] and stop.get('capability')==launch['capability']:break
   pending=read_optional(box/'PENDING.json')
   if pending and pending['generation']==launch['generation']:
    cid=pending['command_id'];command=box/'commands'/str(cid+'.json');reply=box/'replies'/str(cid+'.json')
    if command.exists() and not reply.exists():
     life.require(read(command)==pending and pending['session_id']==sid and pending['descriptor']==launch['descriptor'] and pending['owner']==life.owner() and pending['capability']==launch['capability'],'Command capability/binding differs')
     output=box/('native-'+cid+'.json')
     with lock(root/'worker_operation.sqlite3'):
      worker.SESSION_CACHE=cache;worker.PROTOCOL_META=dict(command_id=cid,worker_generation=launch['generation'],backend=launch['backend'],worker_pid=os.getpid(),cache_reused=bool(cache and cache.engine is not None));worker.OUTPUT_PATH=None
      sys.argv=[str(worker.__file__),'--request',str(directory/'request.json'),'--registry',str(root/'registry'),'--session-id',sid,'--output',str(output),'--mode','execute','--steps','1']+(['--fault',pending['fault']] if pending.get('fault') else [])
      command_wall=time.perf_counter();command_cpu=time.process_time()
      try:worker.main();value=read(output)
      except BaseException as exc:value=error('NATIVE_COMMAND_FAILED_NO_RESEND',error=type(exc).__name__+': '+str(exc),command_id=cid,session_id=sid,backend=launch['backend'],worker_generation=launch['generation'],worker_pid=os.getpid(),executed_worker_sha256=worker.EXECUTED_WORKER_SHA256)
      gc_start=time.perf_counter();gc.collect();gc_wall=time.perf_counter()-gc_start;memory=memory_usage()
      value.update(command_wall_seconds=time.perf_counter()-command_wall,command_cpu_seconds=time.process_time()-command_cpu,post_main_gc_wall_seconds=gc_wall,idle_memory_after_main_gc=memory,generation_startup=generation_startup,command_metric_scope='worker.main + result load + gc + memory sample; excludes durable reply persist; lifetime counters in native output remain cumulative')
      if cache is not None:value.update(cache_reused=cache.last_cache_hit,cache_miss_reason=cache.last_miss_reason,cache_components=cache.metrics,cache_component_nesting='Inclusive nested measurements; do not sum')
      write(reply,value) # durable reply before operation unlock; no next send implicit
     if launch['backend']=='cold' or value['status'] not in ('PASS','BLOCKED'):break
   time.sleep(.05)
 finally:
  try:
   if cache is not None:cache.close()
  finally:owner_context.__exit__(None,None,None)
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--serve',type=Path,required=True);serve(parser.parse_args().serve)

