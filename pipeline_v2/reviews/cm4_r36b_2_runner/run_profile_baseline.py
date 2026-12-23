"""Profiling bootstrap only: legacy cold worker with one HTTP mock per fresh session.
Not a sealed lifecycle run or warm benchmark. Preserves native guards and legacy policy.
"""
import hashlib,json,subprocess,sys,tempfile,time,uuid
from pathlib import Path
REPO=Path(__file__).resolve().parents[3];sys.path.insert(0,str(REPO))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as life
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key

def main():
 sys.addaudithook(life.deny_network);out=Path(__file__).with_name('profiling_baseline');out.mkdir(exist_ok=False)
 worker=REPO/'pipeline_v2/experiments/cm4_r36_runner/native_worker.py';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();worker_sha=sha(worker)
 report=dict(profile='LEGACY_COLD_BOOTSTRAP_NOT_LIFECYCLE_BENCHMARK',worker_sha256=worker_sha,rows=[],operational_ready=False,policy='unchanged legacy_choose; not current lifecycle action parity')
 for enabled in (False,True):
  root=Path(tempfile.gettempdir())/('r36b1-b2prof-'+uuid.uuid4().hex[:6]);life.prepare(root,Path('E:/Git/coliee-case-retrieval'));report.setdefault('roots',[]).append(str(root))
  desc=next(d for d in approved_sessions() if d['scope']['query_case_id']=='016438.txt' and d['variant']=='BASELINE');sid=session_key(desc);directory=root/'sessions'/sid;dest=out/('profiled.json' if enabled else 'unprofiled.json')
  cmd=[sys.executable,'-I','-B',str(worker),'--request',str(directory/'request.json'),'--registry',str(root/'registry'),'--session-id',sid,'--output',str(dest),'--steps','1']+(['--profile'] if enabled else [])
  started=time.perf_counter();child=subprocess.run(cmd,capture_output=True,text=True,encoding='utf8',timeout=1200);elapsed=time.perf_counter()-started
  value=life.read(dest) if dest.exists() else dict(status='NO_JSON',stderr_tail=child.stderr[-3000:]);row=dict(profiled=enabled,status=value.get('status'),parent_wall_seconds=elapsed,exit_code=child.returncode,output=dest.name,worker_unchanged=sha(worker)==worker_sha);report['rows'].append(row);life.write(out/'PROFILE_MATRIX.json',report)
  life.require(child.returncode==0 and value.get('status')=='PASS' and row['worker_unchanged'],'Bootstrap sample failed; preserve roots, no resend')
 report['status']='PASS';report['instrumented_parent_wall_ratio']=report['rows'][1]['parent_wall_seconds']/report['rows'][0]['parent_wall_seconds'];report['overhead_limit']='One ordered pair; OS cache/order confounded. Ratio is not a calibrated instrumentation overhead estimate.';life.write(out/'PROFILE_MATRIX.json',report)
if __name__=='__main__':main()
