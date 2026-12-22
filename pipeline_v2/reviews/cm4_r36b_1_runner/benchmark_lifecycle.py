"""Small synthetic lifecycle/registry overhead sample; not native throughput."""
import json,statistics,sys,time,tracemalloc
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner import lifecycle as l
from pipeline_v2.experiments.cm4_r36_runner.core import approved_sessions,session_key
from pipeline_v2.experiments.cm4_r36_runner.test_lifecycle import LifecycleTests
r=Path(__file__).parent;freeze=json.loads((r/'CODE_FREEZE.json').read_text(encoding='utf8'))['code'];assert l.code_pins()==freeze
tracemalloc.start();start=time.perf_counter();cpu=time.process_time();t=LifecycleTests();t.setUp();samples=[];steps=[]
try:
 for _ in range(10):
  tick=time.perf_counter();l.verify(t.root);samples.append((time.perf_counter()-tick)*1000)
 for d in approved_sessions():
  sid=session_key(d);row={'session_id':sid}
  tick=time.perf_counter();aid=t.reg.reserve(sid,'shared-mock-id','mock-wire',search_query_id=d['scope']['search_query_id'],input_tokens=100,output_tokens=10);row['reserve_ms']=(time.perf_counter()-tick)*1000
  tick=time.perf_counter();t.reg.sending(aid);row['sending_ms']=(time.perf_counter()-tick)*1000
  tick=time.perf_counter();t.reg.receive(aid,dict(attempt_id=aid,session_id=sid,native_request_id='shared-mock-id',payload_binding='mock-wire',input_tokens=90,output_tokens=9,status='success',received_response=True,unknown=False));row['receive_ms']=(time.perf_counter()-tick)*1000
  tick=time.perf_counter();t.reg.commit(aid,'synthetic-head-'+sid);row['commit_ms']=(time.perf_counter()-tick)*1000;steps.append(row)
 peak=tracemalloc.get_traced_memory()[1]
finally:root=t.root;t.tearDown()
assert not root.exists() and l.code_pins()==freeze
v=dict(profile='SYNTHETIC_SMALL_PACKAGE_LIFECYCLE_OVERHEAD',status='PASS',verify_samples_ms=samples,verify_mean_ms=statistics.mean(samples),registry_steps=steps,cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-start,peak_python_allocated_bytes=peak,windows_cleanup='PASS',native_executions=0,limits='Single warm small-input sample concurrent with native groups; Python allocated peak is not process RSS; no production/native incremental overhead or savings inferred')
(r/'RESOURCE_OVERHEAD.json').write_text(json.dumps(v,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps({k:v[k] for k in ('status','verify_mean_ms','cpu_seconds','wall_seconds','windows_cleanup')}))
