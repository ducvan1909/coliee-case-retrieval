"""Read-only ledger snapshot status; never an execute authorization or asset check.
The authoritative registry binds snapshot body and worker-proven database bytes.
"""
import contextlib,datetime,hashlib,json,os,sqlite3,time
from pathlib import Path
from . import lifecycle as life
from .core import Registry,approved_sessions,session_key,binding
VERSION='CM4_R36B2_LEDGER_SNAPSHOT_V1'
FIELDS=('status','session_id','scope','variant','candidate_rows','native_initialized','query_concluded','native_pending','final_head','final_usage','native_terminal_proof','active_candidate_case_id','policy_blocker','executed_worker_sha256','executed_policy_sha256','native_event_count','native_db_sha256','worker_generation','assets_verified_at_utc')
def file_sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for chunk in iter(lambda:stream.read(4194304),b''):h.update(chunk)
 return h.hexdigest()
def physical(path):
 path=Path(path);life.require(not path.is_symlink() and not (hasattr(path,'is_junction') and path.is_junction()),'Snapshot path link forbidden');return path

def database_digest(path):
 path=physical(path);life.require(path.is_file(),'Native database missing')
 def identity():
  stat=path.stat();return stat.st_dev,stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns
 def journals():
  for suffix in ('-wal','-journal'):
   side=physical(Path(str(path)+suffix));life.require(not side.exists() or side.stat().st_size==0,'Active native journal prevents snapshot proof')
 journals();before=identity();digest=file_sha(path);journals();life.require(identity()==before,'Native database changed during snapshot verification');return digest

@contextlib.contextmanager
def quiescent(root):
 """Exclude a worker that outlived its controller, even if coordinator is free."""
 path=physical(root/'worker_operation.sqlite3');life.require(path.is_file(),'Worker operation lease missing')
 db=sqlite3.connect(path.resolve().as_uri()+'?mode=rw',uri=True,timeout=0)
 try:db.execute('BEGIN EXCLUSIVE');yield
 finally:db.rollback();db.close()

def paths(root,sid):return root/('verified-snapshot-'+sid+'.json'),root/'sessions'/sid/'native/events.sqlite3'

def publish(root,desc,value,manifest,registry):
 """Caller owns coordinator and operation quiescence; no proof synthesis fallback."""
 sid=session_key(desc)
 if value.get('status') not in ('PASS','BLOCKED') or not value.get('native_db_sha256') or not (root/'FIXTURE_SEAL.json').is_file():return False
 life.require(value.get('session_id')==sid and value.get('scope')==desc['scope'] and value.get('variant')==desc['variant'],'Snapshot worker session/scope/variant differs')
 life.require(value.get('executed_worker_sha256')==manifest['code']['native_worker.py'],'Snapshot worker revision differs')
 view=registry.snapshot_view(sid);life.require(not any(a['state']!='COMMITTED' for a in view['attempts']),'Unresolved attempt cannot publish a fresh native snapshot');head=value.get('final_head')
 life.require(head and view['session']['head']==head,'Snapshot native/registry head differs')
 path,database=paths(root,sid);life.require(database_digest(database)==value['native_db_sha256'],'Worker-proven database bytes changed before snapshot publication')
 body={k:value[k] for k in FIELDS if k in value};body.update(session_id=sid,scope=desc['scope'],variant=desc['variant']);stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
 packet=dict(version=VERSION,root=str(root),session_id=sid,variant=desc['variant'],verified_at_utc=stamp,native_head=head,generation=dict(event_count=value.get('native_event_count'),attempt_count=len(view['attempts'])),assets_verified_at_utc=value.get('assets_verified_at_utc'),worker_sha256=manifest['code']['native_worker.py'],manifest_sha256=file_sha(root/'FIXTURE_MANIFEST.json'),seal_sha256=file_sha(root/'FIXTURE_SEAL.json'),registry_fingerprint=binding(view),native_db_sha256=value['native_db_sha256'],snapshot=body,source='NATIVE_WORKER_VERIFIED_STATE')
 life.write(path,packet)
 proof={k:packet[k] for k in packet if k!='snapshot'};proof['packet_sha256']=file_sha(path)
 registry.record_snapshot_proof(sid,proof,packet['registry_fingerprint']);return True

def snapshot_package(root):
 root=life.safe_root(root);principal=life.owner();life.require(life.read(root/'FIXTURE.json')==dict(profile=life.PROFILE,root=str(root),owner=principal,operational_ready=False),'Wrong fixture owner/root/profile')
 for item in root.rglob('*'):physical(item)
 manifest=life.read(root/'FIXTURE_MANIFEST.json');life.require(manifest['profile']==life.PROFILE and manifest['root']==str(root) and manifest['owner']==principal and manifest['operational_ready'] is False,'Wrong snapshot manifest binding');life.require(manifest['sessions']==approved_sessions(),'Snapshot fixture scope differs');life.require(manifest['code']==life.code_pins(),'Snapshot code pins changed')
 seal=life.read(root/'FIXTURE_SEAL.json');life.require(seal==dict(profile=life.PROFILE,manifest_sha256=file_sha(root/'FIXTURE_MANIFEST.json'),preflight_sha256=file_sha(root/'FIXTURE_PREFLIGHT.json'),operational_ready=False),'Snapshot fixture seal differs');registry=Registry(root/'registry');life.require(registry.identity==manifest['registry_identity'],'Snapshot registry identity differs');return root,manifest,registry

def read_status(root,sid=None):
 started=time.perf_counter();root,manifest,registry=snapshot_package(root);descriptors=[d for d in manifest['sessions'] if sid is None or session_key(d)==sid];life.require(bool(descriptors),'Snapshot session outside approved scope');rows=[]
 with life.lease(root),quiescent(root):
  state=registry.status()
  for desc in descriptors:
   session=session_key(desc)
   try:
    path,database=paths(root,session);proof=registry.snapshot_proof(session);life.require(proof is not None,'Verified snapshot proof missing');packet=life.read(physical(path));life.require(file_sha(path)==proof['packet_sha256'],'Snapshot body/proof digest differs')
    life.require({k:v for k,v in packet.items() if k!='snapshot'}=={k:v for k,v in proof.items() if k!='packet_sha256'},'Snapshot binding/proof differs')
    life.require(packet['version']==VERSION and packet['root']==str(root) and packet['session_id']==session and packet['variant']==desc['variant'],'Snapshot version/root/session differs');life.require(packet['manifest_sha256']==file_sha(root/'FIXTURE_MANIFEST.json') and packet['seal_sha256']==file_sha(root/'FIXTURE_SEAL.json') and packet['worker_sha256']==manifest['code']['native_worker.py'],'Snapshot immutable binding differs')
    view=registry.snapshot_view(session);life.require(binding(view)==packet['registry_fingerprint'],'Registry state/attempts differ from snapshot');life.require(packet['native_head']==view['session']['head'],'Snapshot head differs');life.require(not any(a['state']!='COMMITTED' for a in view['attempts']),'Native session outcome unresolved');life.require(database_digest(database)==packet['native_db_sha256'],'Native database bytes differ from snapshot');life.require(binding(registry.snapshot_view(session))==packet['registry_fingerprint'],'Registry changed during snapshot verification')
    rows.append(dict(session_id=session,scope=desc['scope'],variant=desc['variant'],freshness='FRESH_LEDGER_SNAPSHOT',head=packet['native_head'],generation=packet['generation'],verified_at_utc=packet['verified_at_utc'],assets_verified_at_utc=packet.get('assets_verified_at_utc'),source=packet['source'],state=packet['snapshot']))
   except (ValueError,KeyError,TypeError,OSError,json.JSONDecodeError) as exc:rows.append(dict(session_id=session,scope=desc['scope'],variant=desc['variant'],freshness='STALE',head=next(x['head'] for x in state['sessions'] if x['id']==session),reason=str(exc)))
  final_state=registry.status();life.require(binding(state)==binding(final_state),'Registry changed during status read')
 clean=all(r['freshness']=='FRESH_LEDGER_SNAPSHOT' for r in rows) and all(a['state']=='COMMITTED' for a in final_state['attempts']);status='FAST_STATUS' if clean else 'STALE'
 return dict(status=status,version=VERSION,freshness_scope='LEDGER_SNAPSHOT',source_integrity_current='NOT_CHECKED',assets_verified_at='See per-session assets_verified_at_utc; UNKNOWN when absent; assets are not checked by status-fast',execute_allowed=False,operational_ready=False,registry=final_state,sessions=rows,candidate_rows=[v for r in rows for v in r.get('state',{}).get('candidate_rows',[])],wall_seconds=time.perf_counter()-started)
