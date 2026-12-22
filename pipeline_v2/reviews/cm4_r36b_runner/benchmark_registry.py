"""Small local registry overhead sample; not a provider/runtime benchmark."""
import json,sys,time,tempfile,statistics,tracemalloc,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r36_runner.core import Registry,approved_sessions,session_key

def main():
 tracemalloc.start();started=time.perf_counter();cpu=time.process_time();rows=[]
 with tempfile.TemporaryDirectory(prefix='r36b-b-') as temporary:
  root=Path(temporary)/'r';before=time.perf_counter();reg=Registry.create(root,approved_sessions());initial=time.perf_counter()-before
  for desc in approved_sessions():
   sid=session_key(desc);record={'session_id':sid}
   tick=time.perf_counter();aid=reg.reserve(sid,'shared-native-id','wire-'+sid,search_query_id=desc['scope']['search_query_id'],input_tokens=100,output_tokens=10);record['reserve_ms']=(time.perf_counter()-tick)*1000
   tick=time.perf_counter();reg.sending(aid);record['sending_ms']=(time.perf_counter()-tick)*1000
   tick=time.perf_counter();reg.receive(aid,dict(attempt_id=aid,session_id=sid,native_request_id='shared-native-id',payload_binding='wire-'+sid,input_tokens=100,output_tokens=10,status='success',received_response=True,unknown=False));record['receipt_ms']=(time.perf_counter()-tick)*1000
   tick=time.perf_counter();reg.commit(aid,'synthetic-head-'+sid);record['commit_ms']=(time.perf_counter()-tick)*1000;rows.append(record)
  tick=time.perf_counter();reopened=Registry(root);assert len(reopened.status()['attempts'])==6;reopen=time.perf_counter()-tick
 peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop();result=dict(profile='SYNTHETIC_REGISTRY_LOCAL_MICROBENCHMARK',sample_sessions=6,initial_registry_seconds=initial,reopen_seconds=reopen,cpu_seconds=time.process_time()-cpu,wall_seconds=time.perf_counter()-started,peak_python_tracemalloc_bytes=peak,cleanup='PASS_ROOT_REMOVED',new_provider_requests=0,rows=rows,limits='Single local sample, possibly concurrent native fixture workload; registry-only latency excludes tokenizer/fit/guard/native/HTTP work; Python allocation peak is not process RSS')
 result['mean_ms']={key:statistics.mean(r[key] for r in rows) for key in ('reserve_ms','sending_ms','receipt_ms','commit_ms')}
 out=Path(__file__).with_name('RESOURCE_OVERHEAD.json');out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8',newline='\n');print(json.dumps({k:v for k,v in result.items() if k not in ('rows',)}))
if __name__=='__main__':main()
