import sys,pathlib,json,subprocess,socket,contextlib,io,sqlite3,tempfile,shutil,time
REPO=pathlib.Path(__file__).resolve().parents[3];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as l
from pipeline_v2.experiments.cm4_r36_runner.test_lifecycle import LifecycleTests
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key
r=pathlib.Path(__file__).parent;frozen=json.loads((r/'CODE_FREEZE.json').read_text())['code'];assert l.code_pins()==frozen
logs=[];rows=[];cleanup=[]
def call(root,cmd='verify',extra=[]):
 argv=[sys.executable,'-B','-m','pipeline_v2.experiments.cm4_r36_runner',cmd,'--root',str(root),*extra];p=subprocess.run(argv,cwd=REPO,capture_output=True,text=True,encoding='utf8',timeout=30);logs.append(dict(argv=argv,exit=p.returncode,stdout=p.stdout,stderr=p.stderr));return p
for kind in ['valid','owner','input','code','seal','registry','stop']:
 t=LifecycleTests();t.setUp();root=t.root
 try:
  if kind in ('owner','code','seal'):
   if kind=='seal':t.sealed()
   path=root/({'owner':'FIXTURE.json','code':'FIXTURE_MANIFEST.json','seal':'FIXTURE_PREFLIGHT.json'}[kind]);v=l.read(path)
   if kind=='owner':v['owner']='foreign'
   elif kind=='code':v['code']['native_worker.py']='modified'
   else:v['modified']=True
   l.write(path,v)
  if kind=='input':t.input.write_text('modified')
  if kind=='registry':t.reg.path.unlink()
  if kind=='stop':
   t.sealed();assert call(root,'stop').returncode==0 and t.reg.stopped();p=call(root,'execute',['--session',session_key(approved_sessions()[0])])
  else:p=call(root)
  assert (p.returncode==0)==(kind=='valid')
  if kind=='registry':assert not t.reg.path.exists()
  assert not list(root.rglob('HTTP_MOCK.jsonl'));rows.append(dict(case=kind,status='PASS'))
 finally:t.tearDown();assert not root.exists();cleanup.append(str(root))
assert call(pathlib.Path('E:/r3b/p')).returncode!=0;rows.append(dict(case='operational_root',status='PASS'))
root=pathlib.Path(tempfile.mkdtemp(prefix='r36b1-'));db=sqlite3.connect(root/'coordinator.sqlite3');db.close()
code="from pathlib import Path;import sys;from pipeline_v2.experiments.cm4_r36_runner.lifecycle import lease;ctx=lease(Path(sys.argv[1]));ctx.__enter__();print('LOCKED',flush=True);sys.stdin.read()"
child=subprocess.Popen([sys.executable,'-B','-c',code,str(root)],cwd=REPO,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
try:
 assert child.stdout.readline().strip()=='LOCKED'
 try:
  with l.lease(root):raise AssertionError('Second lease acquired')
 except sqlite3.OperationalError:pass
 child.kill();out,err=child.communicate(timeout=10)
 with l.lease(root):pass
 rows.append(dict(case='two_process_lease_crash_release',status='PASS',pid=child.pid))
finally:
 if child.poll() is None:child.kill();child.communicate(timeout=10)
 shutil.rmtree(root);assert not root.exists();cleanup.append(str(root))
t=LifecycleTests();t.setUp();root=t.root
try:
 with contextlib.redirect_stdout(io.StringIO()):l.cli(['verify','--root',str(root)])
 try:socket.getaddrinfo('localhost',80);raise AssertionError('Network permitted')
 except RuntimeError as e:assert 'forbids real network' in str(e)
 rows.append(dict(case='public_cli_network_deny',status='PASS'))
finally:t.tearDown();assert not root.exists();cleanup.append(str(root))
assert l.code_pins()==frozen
(r/'INDEPENDENT_SAFETY.json').write_text(json.dumps(dict(profile='INDEPENDENT_SYNTHETIC_PUBLIC_CLI_SAFETY',status='PASS',checks=rows,commands=logs,removed_roots=cleanup,windows_cleanup='PASS',code_freeze_match=True,historical_native_runs=0),indent=2)+'\n',encoding='utf8');print('SafetyPASS',len(rows),'cleanup',len(cleanup))
