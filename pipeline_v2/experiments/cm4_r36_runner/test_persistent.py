"""Independent-of-native unit probes for command/cache invariants."""
import contextlib,json,sqlite3,tempfile,unittest,types
from pathlib import Path
from . import persistent as p
from .session_cache import normalized,fingerprint,memory_seal,inventory,SessionCache
class CacheTests(unittest.TestCase):
 def test_full_state_and_typed_keys(self):
  state=types.SimpleNamespace(current_records={'x':1},in_flight={'payload':'one'},pending_action={'args':1},last_receipt={'tokens':2})
  rt=types.SimpleNamespace(events=[],state=state,context={},hasher=__import__('hashlib').sha256())
  engine=types.SimpleNamespace(_runtime=rt)
  before=memory_seal(engine);state.current_records['x']=2;self.assertNotEqual(before,memory_seal(engine))
  for field in ('in_flight','pending_action','last_receipt'):
   before=memory_seal(engine);getattr(state,field)['changed']=True;self.assertNotEqual(before,memory_seal(engine))
  self.assertNotEqual(fingerprint({1:'x'}),fingerprint({'1':'x'}));self.assertNotEqual(fingerprint({('a',1):'x'}),fingerprint({"('a', 1)":'x'}))
 def test_metadata_preserved_replace_identity(self):
  with tempfile.TemporaryDirectory(prefix='b2t-') as td:
   path=Path(td)/'asset';path.write_bytes(b'ab');old=inventory(td);other=Path(td)/'replacement';other.write_bytes(b'ab');other.replace(path);self.assertNotEqual(old,inventory(td))
 def test_lease(self):
  with tempfile.TemporaryDirectory(prefix='b2t-') as td:
   path=Path(td)/'lease.db';db=sqlite3.connect(path);db.close()
   with p.lock(path):self.assertFalse(p.free(path))
   self.assertTrue(p.free(path))
 def test_memory_indexes_and_ledger_bytes(self):
  import hashlib,os
  from unittest.mock import Mock
  with tempfile.TemporaryDirectory(prefix='b2t-') as td:
   root=Path(td);db=root/'events.sqlite3';db.write_bytes(b'prefix-row1-row2')
   rt=types.SimpleNamespace(events=[],state=types.SimpleNamespace(current_records={}),context={},hasher=hashlib.sha256(),navigation_received={('q','h'):{'x'}})
   engine=types.SimpleNamespace(_runtime=rt,directory=root)
   cache=SessionCache();cache.engine=engine;cache.lexical=types.SimpleNamespace(revalidate=Mock());cache.asset_root=root;cache.asset_inventory=inventory(root);cache.seal=memory_seal(engine);cache.db_hash=hashlib.sha256(db.read_bytes()).hexdigest()
   cache.backing_inventory=lambda:inventory(root)
   cache.validate();cache.lexical.revalidate.assert_called_once()
   rt.navigation_received[('q','h')].add('tampered')
   with self.assertRaisesRegex(ValueError,'CACHE_INTEGRITY'):cache.validate()
   rt.navigation_received[('q','h')].remove('tampered')
   original=db.read_bytes();st=db.stat()
   for changed in (b'prefix-row1',b'prefix-row1-row1',b'prefix-ROW1-row2',b'prefix-row2-row1',b'prefix-row1-row2-row3'):
    db.write_bytes(changed);os.utime(db,ns=(st.st_atime_ns,st.st_mtime_ns))
    with self.assertRaisesRegex(ValueError,'DURABLE_LEDGER_CHANGED'):cache.validate()
   db.write_bytes(original)
 def test_retained_nine_backings_and_unknowns(self):
  import numpy as np
  from unittest.mock import patch
  from . import session_cache as sc
  with tempfile.TemporaryDirectory(prefix='b2t-') as td:
   root=Path(td);database=root/'lexical.sqlite3';connection=sqlite3.connect(database)
   Reader=type('SparseBM25',(),{'__module__':'pipeline_v2.sparse_bm25.index'});Lexical=type('SparseSession',(),{'__module__':'pipeline_v2.sparse_bm25.index'});Sources=type('SourceToolsSession',(),{'__module__':'pipeline_v2.full_search.source_tools'});Tools=type('MapFirstQueryTools',(),{'__module__':'pipeline_v2.experiments.context_manager_v2.query_options'})
   reader=Reader();reader.db=connection;reader.database=database;reader.directory=root;reader.channels={};arrays=[]
   try:
    for channel in ('case','passage'):
     reader.channels[channel]={}
     for name in ('indices','values','offsets','cases'):
      array=np.memmap(root/(channel+'.'+('indptr' if name=='offsets' else name)+'.npy'),dtype='int32',mode='w+',shape=(1,));array[0]=1;array.flush();reader.channels[channel][name]=array;arrays.append(array)
    lexical=Lexical();lexical.reader=reader;lexical.directory=root;lexical.index_dir=root;sources=Sources();sources.snapshot=lexical;sources.owns_snapshot=False
    cache=types.SimpleNamespace(asset_root=root,lexical=lexical,sources=sources,tools=Tools(),hybrid=types.SimpleNamespace(session=None))
    with self.assertRaisesRegex(ValueError,'UNSUPPORTED_ASSET_ROOT'):sc.retained_backings(cache)
    with patch.object(sc,'ASSET_ROOTS',(root.resolve(),)):
     before=sc.retained_backings(cache);self.assertEqual(len(before),9)
     channel=reader.channels['case'];channel['indices'],channel['values']=channel['values'],channel['indices']
     with self.assertRaisesRegex(ValueError,'SLOT_BINDING'):sc.retained_backings(cache)
     channel['indices'],channel['values']=channel['values'],channel['indices']
     journal=Path(str(database)+'-journal');journal.write_bytes(b'fixture')
     with self.assertRaisesRegex(ValueError,'WAL_OR_JOURNAL'):sc.retained_backings(cache)
     journal.unlink()
     cache.hybrid.session=object()
     with self.assertRaisesRegex(ValueError,'HYBRID_SESSION'):sc.retained_backings(cache)
     cache.hybrid.session=None
     connection.execute("ATTACH DATABASE ':memory:' AS extra")
     with self.assertRaisesRegex(ValueError,'SQLITE_ATTACHMENTS'):sc.retained_backings(cache)
     connection.execute('DETACH DATABASE extra')
     path=Path(arrays[0].filename);arrays[0]._mmap.close();other=path.with_suffix('.new');other.write_bytes(path.read_bytes());other.replace(path)
     with self.assertRaisesRegex(ValueError,'ARRAY_BACKING'):sc.retained_backings(cache)
   finally:
    for array in arrays:
     if not array._mmap.closed:array._mmap.close()
    connection.close()
 def test_imported_worker_profile_closed_twice(self):
  from . import native_worker as worker
  from .profiling import Profiler
  from unittest.mock import patch
  owner=types.SimpleNamespace(fn=lambda:5);original=owner.fn
  def fake():
   worker.PROFILE=Profiler();worker.PROFILE.wrap(owner,'fn','fixture.fn');self.assertEqual(owner.fn(),5)
  with patch.object(worker,'_main',side_effect=fake):
   for _ in range(2):worker.main();self.assertIsNone(worker.PROFILE);self.assertIs(owner.fn,original)
 def test_native_output_binding_all_modes(self):
  from . import native_worker as worker
  from unittest.mock import patch
  with tempfile.TemporaryDirectory(prefix='b2t-') as td:
   path=Path(td)/'result.json';other=Path(td)/'other.json';ctx=dict(session_id='approved-session',scope={'need_id':'need'},variant='BASELINE')
   with patch.object(worker,'OUTPUT_PATH',path.resolve()),patch.object(worker,'OUTPUT_NATIVE_DB',None),patch.object(worker,'RESULT_CONTEXT',ctx),patch.object(worker,'PROTOCOL_META',{}):
    worker.save(path,{'status':'PASS','mode':'status'});self.assertEqual(p.read(path)['session_id'],ctx['session_id']);self.assertEqual(p.read(path)['scope'],ctx['scope']);self.assertEqual(p.read(path)['variant'],'BASELINE')
    worker.save(other,{'prepared':True});self.assertNotIn('session_id',p.read(other))
 def test_reply_binding(self):
  with tempfile.TemporaryDirectory(prefix='b2t-') as td:
   path=Path(td)/'reply';cmd=dict(command_id='x',generation='g',session_id='s',backend='warm',worker_sha256='h');reply=dict(command_id='x',worker_generation='g',session_id='s',backend='warm',executed_worker_sha256='h')
   p.write(path,reply);self.assertEqual(p.checked_reply(path,cmd),reply)
   for key in reply:
    bad=dict(reply);bad[key]='wrong';p.write(path,bad)
    with self.assertRaises(ValueError):p.checked_reply(path,cmd)
class TerminalReplyRaceTests(unittest.TestCase):
 def scenario(self,mode):
  from unittest.mock import patch
  from . import lifecycle as life
  from .core import approved_sessions,session_key
  with tempfile.TemporaryDirectory(prefix='b2-race-') as td:
   root=Path(td);desc=approved_sessions()[0];sid=session_key(desc);cid='terminal-reply';box=root/'worker_mailbox';reply=box/'replies'/str(cid+'.json');worker_sha=p.sha(Path(p.__file__).with_name('native_worker.py'))
   owner=dict(session_id=sid,backend='cold',worker_sha256=worker_sha,generation='unit-generation',capability='unit-only',status='IDLE');p.write(box/'OWNER.json',owner)
   registry=types.SimpleNamespace(status=lambda:dict(sessions=[dict(id=sid,head='prior-head')],attempts=[]));manifest=dict(sessions=[desc]);owner_observations=[];written={};evidence=root/'raw-evidence.bin';evidence.write_bytes(b'\x00raw-native-receipt-\xff\r\n')
   original=evidence.read_bytes()
   def free(path):
    if Path(path).name=='worker_owner.sqlite3':
     owner_observations.append('owner')
     if len(owner_observations)==1:return False
     if mode!='missing':
      value=dict(status='PASS',command_id=cid,worker_generation='wrong' if mode=='wrong_binding' else owner['generation'],session_id=sid,backend='cold',executed_worker_sha256=worker_sha,http_mock_calls=1)
      p.write(reply,value);written['bytes']=reply.read_bytes()
     return True
    if Path(path).name=='worker_operation.sqlite3':return mode!='operation_busy'
    raise AssertionError('Unexpected gate')
   with patch.object(life,'package',return_value=(root,manifest,registry)),patch.object(life,'owner',return_value='unit-owner'),patch.object(p,'free',side_effect=free),patch.object(p.subprocess,'Popen',side_effect=AssertionError('No worker spawn/resend allowed')):
    if mode=='wrong_binding':
     with self.assertRaisesRegex(ValueError,'worker_generation'):p.dispatch(root,desc,backend='cold',command_id=cid)
     value=None
    else:value=p.dispatch(root,desc,backend='cold',command_id=cid)
   self.assertEqual(len(owner_observations),2);self.assertEqual(evidence.read_bytes(),original)
   if mode=='arrived':
    self.assertEqual(value['status'],'PASS');self.assertEqual(value['new_http_mock_calls'],1);self.assertFalse((box/'PENDING.json').exists());self.assertTrue((box/'acks'/str(cid+'.json')).exists())
   else:
    self.assertEqual(p.read(box/'PENDING.json')['command_id'],cid);self.assertFalse((box/'acks'/str(cid+'.json')).exists())
    if mode=='missing':self.assertEqual(value['error_code'],'WORKER_DIED_OUTCOME_UNKNOWN_NO_RESEND')
    if mode=='operation_busy':self.assertEqual(value['error_code'],'REPLY_WORKER_STILL_BUSY_NO_RESEND')
   if 'bytes'in written:self.assertEqual(reply.read_bytes(),written['bytes'])
 def test_reply_persisted_between_exists_and_owner_exit_is_acknowledged(self):self.scenario('arrived')
 def test_owner_exit_without_reply_keeps_unknown_and_pending(self):self.scenario('missing')
 def test_terminal_reply_with_wrong_binding_is_rejected(self):self.scenario('wrong_binding')
 def test_terminal_reply_operation_busy_fails_closed(self):self.scenario('operation_busy')

class MailboxWindowsTests(unittest.TestCase):
 @contextlib.contextmanager
 def fixture(self):
  with tempfile.TemporaryDirectory(prefix='b2-mail-') as td:
   box=Path(td);command=dict(command_id='held',generation='g',session_id='s',backend='warm',worker_sha256='worker');value=dict(status='PASS',command_id='held',worker_generation='g',session_id='s',backend='warm',executed_worker_sha256='worker',http_mock_calls=1,rows=[dict(committed=True)])
   p.write(box/'commands/held.json',command);p.write(box/'PENDING.json',command);p.write(box/'replies/held.json',value);yield box,command,value
 def hold(self,path):
  import ctypes
  k=ctypes.windll.kernel32;k.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_void_p,ctypes.c_ulong,ctypes.c_ulong,ctypes.c_void_p];k.CreateFileW.restype=ctypes.c_void_p;k.CloseHandle.argtypes=[ctypes.c_void_p]
  handle=k.CreateFileW(str(path),0x80000000,3,None,3,0,None)
  self.assertNotEqual(handle,ctypes.c_void_p(-1).value);return lambda:k.CloseHandle(handle)
 @unittest.skipUnless(__import__('os').name=='nt','Windows sharing semantics')
 def test_real_held_pending_release_retries_and_idempotent_ack(self):
  import threading
  with self.fixture() as (box,command,value):
   raw=(box/'replies/held.json').read_bytes();release=self.hold(box/'PENDING.json');timer=threading.Timer(.03,release);timer.start()
   try:self.assertEqual(p._ack(box,command,value)['status'],'PASS')
   finally:timer.join()
   before=(box/'acks/held.json').read_bytes();mtime=(box/'acks/held.json').stat().st_mtime_ns;p._ack(box,command,value,replayed=True)
   self.assertEqual((box/'acks/held.json').read_bytes(),before);self.assertEqual((box/'acks/held.json').stat().st_mtime_ns,mtime);self.assertEqual((box/'replies/held.json').read_bytes(),raw);self.assertFalse((box/'PENDING.json').exists())
 @unittest.skipUnless(__import__('os').name=='nt','Windows sharing semantics')
 def test_permanent_hold_explicit_known_cleanup_error(self):
  from unittest.mock import patch
  from .cli_errors import failure
  with self.fixture() as (box,command,value):
   release=self.hold(box/'PENDING.json')
   try:
    with patch.object(p,'IO_ATTEMPTS',2),patch.object(p.time,'sleep'):
     with self.assertRaises(p.MailboxCleanupError) as raised:p._ack(box,command,value)
    self.assertIsInstance(raised.exception.__cause__,PermissionError);self.assertEqual(failure(raised.exception)['status'],'COMMITTED_CLEANUP_BLOCKED');self.assertTrue(failure(raised.exception)['committed']);self.assertTrue((box/'PENDING.json').exists());self.assertEqual(p.read(box/'acks/held.json')['reply_sha256'],p.sha(box/'replies/held.json'))
   finally:release()
 def test_different_pending_never_deleted(self):
  from unittest.mock import patch
  with self.fixture() as (box,command,value):
   original=p.delete_matching_pending
   def replace_then_delete(path,expected):p.write(path,dict(command,command_id='another'));return original(path,expected)
   with patch.object(p,'delete_matching_pending',side_effect=replace_then_delete):
    with self.assertRaisesRegex(ValueError,'Pending changed'):p._ack(box,command,value)
   self.assertEqual(p.read(box/'PENDING.json')['command_id'],'another')
 def test_bad_ack_and_reply_fail_without_overwrite(self):
  with self.fixture() as (box,command,value):
   p.write(box/'acks/held.json',{'wrong':'ack'});raw=(box/'acks/held.json').read_bytes()
   with self.assertRaisesRegex(ValueError,'Existing ACK'):p._ack(box,command,value)
   self.assertEqual((box/'acks/held.json').read_bytes(),raw);self.assertTrue((box/'PENDING.json').exists())
   p.write(box/'replies/held.json',dict(value,worker_generation='wrong'))
   with self.assertRaisesRegex(ValueError,'binding'):p._ack(box,command,value)
 def test_prior_reply_validates_ack_heals_missing_and_busy_blocks(self):
  from unittest.mock import patch
  from . import lifecycle as life
  from .core import approved_sessions,session_key
  for mode in ('corrupt','missing','existing','busy'):
   with self.subTest(mode=mode),tempfile.TemporaryDirectory(prefix='b2-replay-') as td:
    root=Path(td);box=root/'worker_mailbox';desc=approved_sessions()[0];sid=session_key(desc);cid='old';prior=dict(command_id=cid,generation='g',session_id=sid,backend='cold',worker_sha256='sha');reply=dict(status='PASS',command_id=cid,worker_generation='g',session_id=sid,backend='cold',executed_worker_sha256='sha',http_mock_calls=1,rows=[dict(committed=True)])
    p.write(box/'commands/old.json',prior);p.write(box/'replies/old.json',reply);ack=box/'acks/old.json'
    if mode!='missing':p.write(ack,dict(command_id=cid,generation='g',reply_sha256='bad' if mode=='corrupt' else p.sha(box/'replies/old.json')))
    before=ack.read_bytes() if ack.exists() else None;mtime=ack.stat().st_mtime_ns if ack.exists() else None
    with patch.object(life,'package',return_value=(root,dict(sessions=[desc]),None)),patch.object(p,'free',return_value=mode!='busy'),patch.object(p.subprocess,'Popen',side_effect=AssertionError('No fresh send/spawn')):
     if mode=='corrupt':
      with self.assertRaisesRegex(ValueError,'Existing ACK'):p.dispatch(root,desc,command_id=cid)
     else:
      value=p.dispatch(root,desc,command_id=cid)
      if mode=='busy':self.assertEqual(value['error_code'],'REPLY_WORKER_STILL_BUSY_NO_RESEND')
      else:self.assertTrue(value['replayed_response']);self.assertEqual(value['new_http_mock_calls'],0);self.assertEqual(p.read(ack)['reply_sha256'],p.sha(box/'replies/old.json'))
    if before is not None:self.assertEqual(ack.read_bytes(),before);self.assertEqual(ack.stat().st_mtime_ns,mtime)
 def test_cleanup_error_replay_http_attribution(self):
  from unittest.mock import patch
  with self.fixture() as (box,command,value):
   for replayed in (False,True):
    with patch.object(p,'delete_matching_pending',side_effect=PermissionError(13,'held')),patch.object(p,'IO_ATTEMPTS',1):
     with self.assertRaises(p.MailboxCleanupError) as caught:p._ack(box,command,value,replayed=replayed)
    self.assertEqual(caught.exception.public_result['new_http_mock_calls'],0 if replayed else 1);self.assertEqual(caught.exception.public_result['historical_http_mock_calls'],1)
 def test_nonwindows_atomic_delete_fails_closed(self):
  from unittest.mock import patch
  with self.fixture() as (box,command,value):
   raw=(box/'PENDING.json').read_bytes()
   with patch.object(p.os,'name','posix'):
    with self.assertRaises(p.UnsupportedAtomicCleanup):p.delete_matching_pending(box/'PENDING.json',raw)
   self.assertEqual((box/'PENDING.json').read_bytes(),raw)
 def test_all_ack_io_permission_failures_are_explicit(self):
  import errno
  from unittest.mock import patch
  for stage in ('command','pending','ack_verify','reply_verify'):
   with self.subTest(stage=stage),self.fixture() as (box,command,value):
    original_read=p.read;original_bytes=Path.read_bytes;original_sha=p.sha;reads=[]
    def read(path):
     if stage=='command' and Path(path)==box/'commands/held.json':raise PermissionError(errno.EACCES,'unit-held')
     if stage=='ack_verify' and Path(path)==box/'acks/held.json':
      reads.append(path)
      if len(reads)>1:raise PermissionError(errno.EACCES,'unit-held')
     return original_read(path)
    def read_bytes(path):
     if stage=='pending' and path==box/'PENDING.json':raise PermissionError(errno.EACCES,'unit-held')
     return original_bytes(path)
    def sha(path):
     if stage=='reply_verify' and Path(path)==box/'replies/held.json':raise PermissionError(errno.EACCES,'unit-held')
     return original_sha(path)
    with patch.object(p,'read',side_effect=read),patch.object(Path,'read_bytes',read_bytes),patch.object(p,'sha',side_effect=sha),patch.object(p,'IO_ATTEMPTS',1):
     with self.assertRaises(p.MailboxCleanupError) as raised:p._ack(box,command,value)
    self.assertTrue(raised.exception.public_result['committed']);self.assertIsNone(raised.exception.public_result['ack_durable']);self.assertTrue((box/'PENDING.json').exists())
 def test_permission_retries_bounded_integrity_not_retried(self):
  import errno
  from unittest.mock import Mock,patch
  operation=Mock(side_effect=PermissionError(errno.EACCES,'unit-held'))
  with patch.object(p,'IO_ATTEMPTS',3),patch.object(p.time,'sleep'):
   with self.assertRaises(PermissionError):p.io_retry(operation)
  self.assertEqual(operation.call_count,3)
  operation=Mock(side_effect=ValueError('integrity'))
  with self.assertRaises(ValueError):p.io_retry(operation)
  self.assertEqual(operation.call_count,1)

if __name__=='__main__':unittest.main()
