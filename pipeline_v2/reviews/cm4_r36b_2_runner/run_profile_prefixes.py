"""Complete three prefix profiling bootstrap, reuse unused clean sessions only."""
import sys,time,subprocess,tempfile
from pathlib import Path
REPO=Path(__file__).resolve().parents[3];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key,Registry
sys.addaudithook(life.deny_network)
out=Path(__file__).with_name('profiling_baseline');root=Path(tempfile.gettempdir())/'r36b1-b2prof-364ae9';worker=REPO/'pipeline_v2/experiments/cm4_r36_runner/native_worker.py';matrix=life.read(out/'PROFILE_MATRIX.json');sha=life.sha(worker);life.require(sha==matrix['worker_sha256'],'Worker changed');reg=Registry(root/'registry');life.require(all(r['state']=='COMMITTED' for r in reg.status()['attempts']),'Unresolved root')
for sq in (3,8):
 desc=next(d for d in approved_sessions() if d['scope']['query_case_id']=='053591.txt' and d['prefix_last_seq']=={3:385,8:957}[sq] and d['variant']=='BASELINE')
 sid=session_key(desc);directory=root/'sessions'/sid;life.require(not (directory/'native').exists(),'Never repeat initialized session');dest=out/f'profiled-sq{sq}.json';row=dict(status='STARTED',scope=desc['scope'],session_id=sid,root=str(root),output=dest.name);matrix.setdefault('extra_prefixes',[]).append(row);life.write(out/'PROFILE_MATRIX.json',matrix)
 args=[sys.executable,'-I','-B',str(worker),'--request',str(directory/'request.json'),'--registry',str(root/'registry'),'--session-id',sid,'--output',str(dest),'--steps','1','--profile'];started=time.perf_counter();child=subprocess.run(args,capture_output=True,text=True,encoding='utf8',timeout=1200);value=life.read(dest) if dest.exists() else dict(status='NO_JSON',stderr_tail=child.stderr[-3000:]);row.update(status=value['status'],exit_code=child.returncode,parent_wall_seconds=time.perf_counter()-started,worker_unchanged=life.sha(worker)==sha);life.write(out/'PROFILE_MATRIX.json',matrix);life.require(child.returncode==0 and value['status']=='PASS' and row['worker_unchanged'],'Sample failed; retain root')

