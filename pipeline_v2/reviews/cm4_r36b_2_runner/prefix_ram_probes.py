"""Independent tiny SQLite/RAM corruption probes on actual historical reducers.
These use existing native test builders and synthetic assets, not the 58 source rows.
"""
import argparse,copy,hashlib,json,os,sqlite3,subprocess,sys,tempfile,time,types
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('--runtime-root',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);args=ap.parse_args()
def deny(event,detail):
 if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Offline probe network denied')
sys.addaudithook(deny);runtime=args.runtime_root.resolve();assert runtime in (Path('E:/r3b/ex638').resolve(),Path('E:/r3b/exa25').resolve());adapter=Path(__file__).resolve().parents[3];sys.path.insert(0,str(runtime));import pipeline_v2,pipeline_v2.experiments
assert Path(pipeline_v2.__file__).resolve().parent.parent==runtime;pipeline_v2.experiments.__path__.append(str(adapter/'pipeline_v2/experiments'))
from pipeline_v2.experiments.cm4_r36_runner import session_cache as cache
from pipeline_v2.experiments.context_manager_v2.tests.test_engine import EngineTests
from pipeline_v2.agent_harness.ledger import Ledger
results=[]
class Fixture:
 def __enter__(self):
  self.temp=tempfile.TemporaryDirectory(prefix='r36b1-');self.root=Path(self.temp.name);self.engine,_=EngineTests().make(self.root/'native');self.asset=self.root/'assets';self.asset.mkdir();(self.asset/'literal').write_bytes(b'synthetic asset');self.expected=hashlib.sha256((self.asset/'literal').read_bytes()).hexdigest();self.http=0
  def revalidate():
   if hashlib.sha256((self.asset/'literal').read_bytes()).hexdigest()!=self.expected:raise ValueError('SYNTHETIC_ASSET_CONTENT_CHANGED')
  self.c=cache.SessionCache();self.c.engine=self.engine;self.c.lexical=types.SimpleNamespace(revalidate=revalidate);self.c.asset_root=self.asset;self.c.asset_inventory=cache.inventory(self.asset);self.c.backing_inventory=lambda:cache.inventory(self.asset);self.c.uses=1;self.c.seal_current();self.c.checkpoint();return self
 def __exit__(self,*_):
  path=self.root;self.temp.cleanup();assert not path.exists()
 def validate_before_mock_http(self):self.c.validate();self.http+=1
 def sql(self,sql,params=()):
  db=sqlite3.connect(self.root/'native/events.sqlite3')
  try:
   # Corrupt only this isolated negative-test database, never runtime guard code.
   db.execute('DROP TRIGGER IF EXISTS events_no_update');db.execute('DROP TRIGGER IF EXISTS events_no_delete');db.execute(sql,params);db.commit()
  finally:db.close()
def reject(name,mutate):
 start=time.perf_counter()
 with Fixture() as f:
  mutate(f)
  try:f.validate_before_mock_http();raise AssertionError('Corrupt cache accepted: '+name)
  except ValueError as exc:reason=str(exc)
  expected='WARM_CACHE_INTEGRITY_MISMATCH' if name.startswith('ram_') or name=='stale_ram_seal' else 'WARM_DURABLE_LEDGER_CHANGED'
  assert reason==expected,(name,reason,expected)
  assert f.http==0
 results.append(dict(case=name,status='PASS',rejection=reason,mock_http=0,wall_seconds=time.perf_counter()-start))
def record_edit(f):
 p=f.root/'native/events.sqlite3';old=p.stat();raw=p.read_bytes();needle=b'cm23';assert needle in raw;p.write_bytes(raw.replace(needle,b'cm24',1));os.utime(p,ns=(old.st_atime_ns,old.st_mtime_ns));assert p.stat().st_size==old.st_size and p.stat().st_mtime_ns==old.st_mtime_ns
reject('middle_record_same_size_mtime',record_edit)
reject('truncated_file',lambda f:(f.root/'native/events.sqlite3').write_bytes((f.root/'native/events.sqlite3').read_bytes()[:-100]))
reject('missing_event',lambda f:f.sql('DELETE FROM events WHERE seq=1'))
reject('sequence_gap',lambda f:f.sql('UPDATE events SET seq=seq+2'))
reject('duplicate_body_new_seq',lambda f:f.sql('INSERT INTO events(seq,record) SELECT seq+1,record FROM events WHERE seq=1'))
reject('foreign_session_append',lambda f:f.sql('INSERT INTO events(seq,record) VALUES (?,?)',(2,json.dumps(dict(kind='request_admitted',request_id='foreign-request',session_id='foreign-session',retry_of=None)))))
reject('wrong_saved_hash',lambda f:setattr(f.c,'db_hash','0'*64))
reject('stale_ram_seal',lambda f:setattr(f.c,'seal','0'*64))
reject('ram_current_records',lambda f:f.engine._runtime.state.current_records.update({'forged':{'text':'not delivered'}}))
reject('ram_delivered',lambda f:f.engine._runtime.state.delivered.add('forged-ref'))
reject('ram_pending_action',lambda f:setattr(f.engine._runtime.state,'pending_action',{'action':{'action':'forged'}}))
reject('ram_in_flight_payload',lambda f:setattr(f.engine._runtime.state,'in_flight',{'request_id':'forged','payload':'changed'}))
reject('ram_navigation_received',lambda f:f.engine._runtime.navigation_received.update({'forged':[0,10]}))
reject('ram_new_projection_field',lambda f:setattr(f.engine._runtime,'new_projection',{'forged':True}))
with Fixture() as f:
 f.engine.stop('operator_stop_file');f.c.uses=3;f.c.seal_current();f.c.checkpoint();f.validate_before_mock_http();assert f.http==1
 # The full replay oracle must detect corruption independently of the saved seal.
 f.engine._runtime.state.current_records['forged']={'text':'bad'}
 try:f.c.checkpoint();raise AssertionError('Full oracle missed RAM corruption')
 except ValueError as exc:assert 'ORACLE_MISMATCH' in str(exc)
 results.append(dict(case='normal_append_full_oracle_and_ram_differential',status='PASS',mock_http=1))
# Restart creates a new runtime projection from the unchanged durable fixture.
with Fixture() as f:
 f.engine.stop('operator_stop_file');f.c.seal_current();restored,_=EngineTests().make(f.root/'native');holder=types.SimpleNamespace(_runtime=restored._runtime);assert cache.fingerprint(cache.projection(holder,oracle=True))==cache.fingerprint(cache.projection(f.engine,oracle=True));results.append(dict(case='restart_full_reconstruction_equivalent',status='PASS',mock_http=0))
runtime_head=subprocess.check_output(['git','-C',str(runtime),'rev-parse','HEAD'],text=True).strip()
source_hashes={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(cache.__file__),runtime/'pipeline_v2/experiments/context_manager_v2/runtime_snapshot.py',runtime/'pipeline_v2/agent_harness/ledger.py',runtime/'pipeline_v2/experiments/context_manager_v2/tests/test_engine.py')}
value=dict(runtime_head=runtime_head,source_hashes=source_hashes,profile='R36B2_INDEPENDENT_TINY_SQLITE_RAM_NEGATIVES',status='PASS',runtime_root=str(runtime),checks=results,actual_network_calls=0,provider_calls=0,source_candidate_rows=0,windows_cleanup='PASS',notes=['Historical test-builder source IDs are preserved literally for technical compatibility.','Corruption occurs only in isolated synthetic databases; runtime/guard sources and historical evidence are unchanged.','Simulated HTTP counter proves ordering inside these cache probes, not a native provider-send integration test.','The synthetic fixture explicitly overrides backing_inventory with its local literal-file inventory. It does not claim native nine-backing or source asset validation proof.'])
args.output.write_text(json.dumps(value,indent=2)+'\n',encoding='utf8');print(json.dumps(dict(status='PASS',runtime_root=str(runtime),checks=len(results))))
