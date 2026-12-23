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
   cache.validate();cache.lexical.revalidate.assert_called_once()
   rt.navigation_received[('q','h')].add('tampered')
   with self.assertRaisesRegex(ValueError,'CACHE_INTEGRITY'):cache.validate()
   rt.navigation_received[('q','h')].remove('tampered')
   original=db.read_bytes();st=db.stat()
   for changed in (b'prefix-row1',b'prefix-row1-row1',b'prefix-ROW1-row2',b'prefix-row2-row1',b'prefix-row1-row2-row3'):
    db.write_bytes(changed);os.utime(db,ns=(st.st_atime_ns,st.st_mtime_ns))
    with self.assertRaisesRegex(ValueError,'DURABLE_LEDGER_CHANGED'):cache.validate()
   db.write_bytes(original)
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
if __name__=='__main__':unittest.main()
