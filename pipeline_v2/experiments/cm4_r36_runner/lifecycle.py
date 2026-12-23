"""Persistent fixture lifecycle, never an operational campaign lifecycle."""
import argparse,contextlib,csv,hashlib,json,os,sqlite3,subprocess,sys,tempfile,time
from pathlib import Path
from .core import Registry,approved_sessions,session_key,accounting,binding
from .cli_errors import FixtureArgumentParser

PROFILE='CM4_R36B1_OFFLINE_FIXTURE'
def require(ok,why):
 if not ok:raise ValueError(why)
def read(path):return json.loads(path.read_text(encoding='utf8'))
def sha(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for chunk in iter(lambda:stream.read(4194304),b''):h.update(chunk)
 return h.hexdigest()
def write(path,value):
 temporary=path.with_name(path.name+'.tmp');temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n');os.replace(temporary,path)
def deny_network(event,args):
 if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Fixture lifecycle forbids real network')
def owner():
 if os.name=='nt':return next(csv.reader(subprocess.check_output(['whoami','/user','/fo','csv','/nh'],text=True,encoding='utf8').splitlines()))[-1]
 return str(os.getuid())
BASE_ADAPTER_PATHS=tuple('pipeline_v2/experiments/'+directory+'/'+name+'.py' for directory,names in (
 ('cm4_r32_multiworker/vendor/cm4_r32_pilot',('native','native_factory','core')),
 ('cm4_r32_runtime_compat',('delivery_guard','openrouter_guard')),
 ('cm4_r36_replay',('engine_probe','observations','preflight','checks'))
 ) for name in names)

def code_pins():
 repo=Path(__file__).resolve().parents[3]
 return ({p.name:sha(p) for p in sorted(Path(__file__).parent.glob('*.py'))}
  |{'approved.json':sha(Path(__file__).with_name('approved.json'))}
  |{'base_adapter/'+relative:sha(repo/relative) for relative in BASE_ADAPTER_PATHS})
def safe_root(root):
 original=Path(root);require(not original.is_symlink() and not (hasattr(original,'is_junction') and original.is_junction()),'Fixture root link forbidden');root=original.resolve();require(root.parent==Path(tempfile.gettempdir()).resolve() and root.name.startswith('r36b1-'),'Only new short r36b1 OS-temp fixture roots');return root

def package(root):
 root=safe_root(root);require((root/'FIXTURE.json').is_file(),'Missing fixture ownership marker');marker=read(root/'FIXTURE.json');require(marker==dict(profile=PROFILE,root=str(root),owner=owner(),operational_ready=False),'Wrong fixture owner/root/profile')
 
 for item in root.rglob('*'):require(not item.is_symlink() and not (hasattr(item,'is_junction') and item.is_junction()),'Fixture links forbidden')
 manifest=read(root/'FIXTURE_MANIFEST.json');require(manifest['profile']==PROFILE and manifest['root']==str(root) and manifest['owner']==owner() and manifest['operational_ready'] is False,'Wrong manifest binding');require(manifest['code']==code_pins(),'Runner changed after fixture preparation')
 require(manifest['sessions']==approved_sessions(),'Fixture scope differs')
 for relative,expected in manifest['inputs'].items():
  path=(root/relative).resolve();require(path.is_relative_to(root) and path.is_file() and sha(path)==expected,'Immutable fixture input changed: '+relative)
 registry=Registry(root/'registry');require(registry.identity==manifest['registry_identity'],'Registry identity differs');return root,manifest,registry

@contextlib.contextmanager
def lease(root):
 # OS-released lock survives process crashes without a resettable lockfile.
 require((root/'coordinator.sqlite3').is_file(),'Coordinator lease database missing')
 db=sqlite3.connect((root/'coordinator.sqlite3').as_uri()+'?mode=rw',uri=True,timeout=0)
 try:
  db.execute('BEGIN EXCLUSIVE');yield
 finally:db.rollback();db.close()

def prepare(root,assets_root):
 sys.addaudithook(deny_network);root=safe_root(root);require(not root.exists(),'Never recreate an existing fixture root');root.mkdir()
 write(root/'FIXTURE.json',dict(profile=PROFILE,root=str(root),owner=owner(),operational_ready=False))
 registry=Registry.create(root/'registry',approved_sessions());db=sqlite3.connect(root/'coordinator.sqlite3')
 try:db.execute('CREATE TABLE identity(profile TEXT NOT NULL)');db.execute('INSERT INTO identity VALUES (?)',(PROFILE,));db.commit()
 finally:db.close()
 for lease_name in ('worker_owner.sqlite3','worker_operation.sqlite3'):
  lease_db=sqlite3.connect(root/lease_name);lease_db.close()
 from pipeline_v2.experiments.cm4_r36_replay.engine_probe import prepare_scope_fixture
 accepted=read(Path(__file__).resolve().parents[2]/'reviews/cm4_r36a_replay/MATRIX.json');inputs={}
 for desc in approved_sessions():
  sid=session_key(desc);prior=next(s for s in accepted['scopes'] if all(s['scope'].get(k)==v for k,v in desc['scope'].items()));scope=dict(desc['scope'],sq_order=prior['sq_order'],request_id=prior['scope']['request_id']);directory=root/'sessions'/sid
  request,_=prepare_scope_fixture(scope,desc['variant'],directory,Path(assets_root));request['runner_descriptor']=desc;write(directory/'request.json',request)
  for p in directory.iterdir():
   if p.is_file():inputs[p.relative_to(root).as_posix()]=sha(p)
 manifest=dict(profile=PROFILE,root=str(root),owner=owner(),operational_ready=False,sessions=approved_sessions(),registry_identity=registry.identity,inputs=inputs,code=code_pins())
 write(root/'FIXTURE_MANIFEST.json',manifest);return dict(status='PREPARED_FIXTURE',root=str(root),operational_ready=False)

def _cold_worker(root,desc,mode,fault=None):
 sid=session_key(desc);directory=root/'sessions'/sid;result_path=root/(mode+'-'+sid+'.json');result_path.unlink(missing_ok=True)
 command=[sys.executable,'-I','-B',str(Path(__file__).with_name('native_worker.py').resolve()),'--request',str(directory/'request.json'),'--registry',str(root/'registry'),'--session-id',sid,'--output',str(result_path),'--mode',mode,'--steps','1']
 if fault:command+=['--fault',fault]
 started=time.perf_counter()
 try:child=subprocess.run(command,capture_output=True,text=True,encoding='utf8',timeout=600)
 except subprocess.TimeoutExpired:
  Registry(root/'registry').recover();value=dict(status='UNKNOWN',error='Fixture worker timeout; no resend',mode=mode,operational_ready=False);write(result_path,value);return value
 expected=sha(Path(__file__).with_name('native_worker.py'))
 value=read(result_path) if result_path.exists() else dict(status='UNKNOWN',error='Worker exited without result; no resend',stderr_tail=child.stderr[-2500:],executed_worker_sha256=None)
 value['child_exit_code']=child.returncode;value['expected_worker_sha256']=expected
 if value.get('executed_worker_sha256')!=expected or child.returncode!=0:
  value['reported_status']=value.get('status');value['status']='UNKNOWN'
  if value.get('executed_worker_sha256') is not None and value['executed_worker_sha256']!=expected:value['error']='Executed worker revision differs; no resend'
 value['parent_worker_wall_seconds']=time.perf_counter()-started
 if value.get('status') in ('PASS','BLOCKED'):write(root/('state-'+sid+'.json'),value)
 write(result_path,value);return value

def worker(root,desc,mode,fault=None,backend='cold',command_id=None):
 started=time.perf_counter();sid=session_key(desc)
 if mode=='execute':
  from .persistent import dispatch
  value=dispatch(root,desc,mode=mode,fault=fault,backend=backend,command_id=command_id)
  expected=sha(Path(__file__).with_name('native_worker.py'));value['expected_worker_sha256']=expected
  if value.get('status') in ('PASS','BLOCKED') and value.get('executed_worker_sha256')!=expected:value.update(reported_status=value['status'],status='UNKNOWN',error='Executed worker revision differs; no resend')
  value['parent_worker_wall_seconds']=time.perf_counter()-started
 else:value=_cold_worker(root,desc,mode,fault)
 if value.get('status') in ('PASS','BLOCKED'):
  registry=Registry(root/'registry');current=next(s for s in registry.status()['sessions'] if s['id']==sid)
  if value.get('final_head')==current['head']:
   write(root/('state-'+sid+'.json'),value)
   if value.get('native_db_sha256') and (root/'FIXTURE_SEAL.json').is_file():
    from .status_cache import publish,quiescent
    with quiescent(root):value['snapshot_published']=publish(root,desc,value,read(root/'FIXTURE_MANIFEST.json'),registry)
  else:require(value.get('replayed_response') is True,'Worker response head differs from current registry')
 write(root/(mode+'-'+sid+'.json'),value);return value

def verify(root):
 root,m,reg=package(root)
 if (root/'FIXTURE_SEAL.json').exists():require(read(root/'FIXTURE_SEAL.json')==dict(profile=PROFILE,manifest_sha256=sha(root/'FIXTURE_MANIFEST.json'),preflight_sha256=sha(root/'FIXTURE_PREFLIGHT.json'),operational_ready=False),'Fixture seal differs')
 return dict(status='VERIFIED_FIXTURE',operational_ready=False,manifest_sha256=sha(root/'FIXTURE_MANIFEST.json'))

def preflight(root):
 root,m,reg=package(root)
 with lease(root):
  require(not (root/'FIXTURE_SEAL.json').exists(),'Cannot repeat preflight after seal')
  require(not reg.stopped() and not reg.status()['attempts'],'Preflight requires clean unstarted fixture')
  rows=[worker(root,d,'init') for d in m['sessions']];require(all(r.get('status')=='PASS' for r in rows),'Native preflight failed/UNKNOWN')
  native_hashes={d.name:sha(d/'native/events.sqlite3') for d in (root/'sessions').iterdir() if d.is_dir()}
  value=dict(native_hashes=native_hashes,status='PREFLIGHT_PASS',manifest_sha256=sha(root/'FIXTURE_MANIFEST.json'),worker_sha256=m['code']['native_worker.py'],sessions=[session_key(d) for d in m['sessions']],operational_ready=False);write(root/'FIXTURE_PREFLIGHT.json',value);return value

def seal(root):
 root,m,reg=package(root)
 with lease(root):
  require(not reg.stopped() and not reg.status()['attempts'],'Cannot seal active/stopped fixture');proof=read(root/'FIXTURE_PREFLIGHT.json');require(proof['status']=='PREFLIGHT_PASS' and proof['manifest_sha256']==sha(root/'FIXTURE_MANIFEST.json') and proof['sessions']==[session_key(d) for d in m['sessions']],'Preflight binding differs')
  for sid,expected in proof.get('native_hashes',{}).items():require(sha(root/'sessions'/sid/'native/events.sqlite3')==expected,'Native state changed after preflight')
  require(set(proof.get('native_hashes',{}))=={session_key(d) for d in m['sessions']},'Native preflight coverage missing')
  value=dict(profile=PROFILE,manifest_sha256=sha(root/'FIXTURE_MANIFEST.json'),preflight_sha256=sha(root/'FIXTURE_PREFLIGHT.json'),operational_ready=False)
  require(not (root/'FIXTURE_SEAL.json').exists(),'Fixture already sealed');write(root/'FIXTURE_SEAL.json',value)
  if (root/'worker_operation.sqlite3').is_file():
   from .status_cache import publish,quiescent
   with quiescent(root):
    for desc in m['sessions']:
     saved=root/('state-'+session_key(desc)+'.json')
     if saved.is_file():publish(root,desc,read(saved),m,reg)
  return dict(status='SEALED_FIXTURE_ONLY',operational_ready=False)

def execute(root,sid,fault=None,backend='cold',command_id=None):
 root,m,reg=package(root)
 with lease(root):
  verify(root);require((root/'FIXTURE_SEAL.json').is_file(),'Fixture seal required');require(not reg.stopped(),'STOP requested');state=reg.status();require(all(a['state']=='COMMITTED' for a in state['attempts']),'Unreconciled attempt blocks execute');session=next((s for s in state['sessions'] if s['id']==sid),None);require(session and session['state']=='ACTIVE','Unknown or terminal session');desc=next(d for d in m['sessions'] if session_key(d)==sid)
  return worker(root,desc,'execute',fault,backend=backend,command_id=command_id)

def resume(root):
 root,m,reg=package(root)
 with lease(root):
  verify(root);require((root/'FIXTURE_SEAL.json').is_file(),'Fixture seal required');rows=[];verified_snapshots=[]
  if (root/'worker_mailbox/OWNER.json').is_file():
   from .persistent import retire
   retired=retire(root)
   if retired.get('status')!='RETIRED':return dict(status='BLOCKED_UNKNOWN',worker_retirement=retired,rows=[],registry=reg.status(),operational_ready=False)
  for attempt in reg.status()['attempts']:
   if attempt['state'] in ('SENDING','RECEIVED'):
    desc=next(d for d in m['sessions'] if session_key(d)==attempt['session_id']);rows.append(worker(root,desc,'reconcile'))
  recovered=reg.recover()
  if any(a['state']!='COMMITTED' for a in recovered['attempts']) or any(r.get('status')!='PASS' for r in rows):return dict(status='BLOCKED_UNKNOWN',rows=rows,registry=recovered,operational_ready=False)
  for session in recovered['sessions']:
   if session['state']=='ACTIVE' and not any(a['session_id']==session['id'] and a['state']!='COMMITTED' for a in reg.status()['attempts']):
    desc=next(d for d in m['sessions'] if session_key(d)==session['id']);snapshot=worker(root,desc,'status');verified_snapshots.append(snapshot)
    if snapshot.get('native_terminal_proof',{}).get('query_concluded') is True:rows.append(worker(root,desc,'reconcile'))
  command_reconciliation=dict(status='NO_PENDING_COMMAND')
  if (root/'worker_mailbox/PENDING.json').is_file():
   from .persistent import reconcile_pending
   command_reconciliation=reconcile_pending(root,verified_snapshots+rows)
  state=reg.recover();return dict(status='RECONCILED' if all(a['state']=='COMMITTED' for a in state['attempts']) and all(r.get('status')=='PASS' for r in rows) and command_reconciliation.get('status') in ('PASS','NO_PENDING_COMMAND') else 'BLOCKED_UNKNOWN',rows=rows,registry=state,command_reconciliation={k:v for k,v in command_reconciliation.items() if k in ('status','error_code','command_id','reconciled_command_without_send','new_http_mock_calls')},operational_ready=False)

def status(root):
 root,m,reg=package(root)
 with lease(root):return _status(root,m,reg)

def preserve_policy_blocker(previous,value,code):
 blocker=previous.get('policy_blocker',{})
 if value.get('status') not in ('PASS','BLOCKED') or previous.get('status')!='BLOCKED' or not previous.get('final_head') or previous.get('final_head')!=value.get('final_head') or previous.get('executed_worker_sha256')!=code['native_worker.py'] or value.get('executed_worker_sha256')!=code['native_worker.py'] or previous.get('executed_policy_sha256')!=code['action_policy.py']:return value
 matching=[r for r in value.get('candidate_rows',[]) if r.get('candidate_case_id')==blocker.get('candidate_case_id') and r.get('status')!='CONCLUDED']
 if not matching:return value
 for row in matching:
  row.update(status='BLOCKED',reason=blocker.get('reason','Fixture policy blocked'),proof=dict(row.get('proof',{}),policy_blocker=dict(blocker),worker_sha256=code['native_worker.py'],policy_sha256=code['action_policy.py']))
 value.update(status='BLOCKED',policy_blocker=blocker,executed_policy_sha256=code['action_policy.py']);return value

def _status(root,m,reg):
 rows=[];candidates=[]
 for desc in m['sessions']:
  sid=session_key(desc);path=root/('state-'+sid+'.json');previous=read(path) if path.exists() else {}
  value=worker(root,desc,'status') if (root/'sessions'/sid/'native').exists() else dict(status='NOT_INITIALIZED')
  value=preserve_policy_blocker(previous,value,m['code'])
  if value.get('status')=='BLOCKED':write(path,value)
  rows.append(dict(session_id=sid,scope=desc['scope'],variant=desc['variant'],state=value));candidates+=value.get('candidate_rows',[])
 return dict(status='FIXTURE_STATUS',operational_ready=False,sealed=(root/'FIXTURE_SEAL.json').exists(),registry=reg.status(),sessions=rows,candidate_rows=candidates,accounting=accounting(reg))

def cli(argv):
 cli_wall=time.perf_counter();cli_cpu=time.process_time()
 sys.addaudithook(deny_network);ap=FixtureArgumentParser(description=__doc__);ap.add_argument('command',choices=('prepare','preflight','verify','seal','status','status-fast','execute','stop','resume','worker-status','worker-stop'));ap.add_argument('--root',type=Path,required=True);ap.add_argument('--assets-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'));ap.add_argument('--session');ap.add_argument('--worker',choices=('cold','warm'),default='cold');ap.add_argument('--command-id');ap.add_argument('--fault',choices=('after_intent','after_admission','before_http','timeout','after_send','after_receipt','after_native_commit','after_registry_commit'));args=ap.parse_args(argv)
 if args.command=='prepare':value=prepare(args.root,args.assets_root)
 elif args.command=='execute':require(args.session,'--session required');value=execute(args.root,args.session,args.fault,backend=args.worker,command_id=args.command_id)
 elif args.command=='status-fast':
  from .status_cache import read_status
  value=read_status(args.root,args.session)
 elif args.command in ('worker-status','worker-stop'):
  from . import persistent
  root,_,_=package(args.root)
  with lease(root):value=persistent.inspect_worker(root) if args.command=='worker-status' else persistent.retire(root)
 elif args.command=='stop':root,_,reg=package(args.root);write(reg.root/'STOP',dict(stop=True));value=dict(status='STOP_REQUESTED',operational_ready=False)
 else:value=globals()[args.command](args.root)
 value['operational_ready']=False
 value['controller_cli_wall_seconds']=time.perf_counter()-cli_wall
 value['controller_cli_cpu_seconds']=time.process_time()-cli_cpu
 value['controller_metrics_scope']='CLI process through result assembly; child/server metrics separate; final JSON rendering/flush excluded'
 print(json.dumps(value,ensure_ascii=False,indent=2))
 if args.command in ('execute','resume','status-fast','worker-stop') and value.get('status') in ('UNKNOWN','FAIL','BLOCKED','BLOCKED_UNKNOWN','STALE'):raise SystemExit(2)
 return value
