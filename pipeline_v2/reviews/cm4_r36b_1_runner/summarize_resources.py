"""Summarize recorded public-command and native-worker metrics without dispatch."""
import json,statistics
from pathlib import Path
base=Path(__file__).parent;out=[]
def visit(v,file,path='$'):
 if isinstance(v,dict):
  if v.get('mode') in ('execute','init','reconcile'):
   metrics={k:v[k] for k in ('startup_seconds','cpu_seconds','wall_seconds','total_worker_cpu_seconds','total_worker_wall_seconds','peak_working_set_bytes','parent_worker_wall_seconds','http_mock_calls') if k in v}
   if metrics:out.append(dict(file=file,json_path=path,mode=v.get('mode'),status=v.get('status'),worker_sha256=v.get('executed_worker_sha256'),**metrics))
  for key,value in v.items():
   if isinstance(value,(dict,list)):visit(value,file,path+'.'+key)
 elif isinstance(v,list):
  for index,value in enumerate(v):visit(value,file,path+'['+str(index)+']')
for folder in ('native_lifecycle','fault_lifecycle'):
 for p in sorted((base/folder).glob('*.json')):
  if 'MATRIX' in p.name:continue
  visit(json.loads(p.read_text(encoding='utf-8-sig')),str(p.relative_to(base)).replace('\\','/'))
summary={}
for k in ('startup_seconds','total_worker_cpu_seconds','total_worker_wall_seconds','parent_worker_wall_seconds','peak_working_set_bytes'):
 a=[v[k] for v in out if isinstance(v.get(k),(int,float))]
 if a:summary[k]=dict(samples=len(a),min=min(a),median=statistics.median(a),max=max(a))
by_mode={}
for mode in sorted({v['mode'] for v in out}):
 by_mode[mode]={}
 for k in summary:
  a=[v[k] for v in out if v['mode']==mode and isinstance(v.get(k),(int,float))]
  if a:by_mode[mode][k]=dict(samples=len(a),min=min(a),median=statistics.median(a),max=max(a))
value=dict(by_mode=by_mode,profile='OBSERVED_NATIVE_WORKER_RESOURCES',samples=out,summary=summary,notes=['Source-backed primary and fault groups may overlap: wall/startup includes contention and filesystem cache effects.','Peak working set is per worker, not total group RAM.','Startup is included in total worker wall time; do not add it again.','Hard-exit child CPU/RSS without a final result is unknown; command wall remains recorded in the fault matrix.','Mock HTTP elapsed and fixture cost are not live provider latency/cost.','Public command duration includes package verification and child startup; see matrices for commands without child metrics.'])
(base/'RESOURCE_SUMMARY.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf8')
print(json.dumps(summary,indent=2))
