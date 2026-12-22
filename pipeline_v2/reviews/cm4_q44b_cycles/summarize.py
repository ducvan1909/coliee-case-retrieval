"""Post-scoring resource/alert reporting; never feeds detector decisions."""
import argparse,hashlib,json,statistics,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q44b_cycles.detector import Detector,adapt
from pipeline_v2.experiments.cm4_q44b_cycles.__main__ import freeze
from pipeline_v2.experiments.cm4_q44_progress.detector import Detector as Previous,ActionBaseline,adapt as previous_adapt
from pipeline_v2.experiments.cm4_q44_progress.__main__ import rss,validate
HERE=Path(__file__).resolve().parent

def load(p):return json.loads(p.read_text(encoding='utf8'))
def lines(p):return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines()]
def write(name,value):(HERE/name).write_text(json.dumps(value,indent=2)+'\n',encoding='utf8',newline='\n')
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--batch-repeats',type=int,default=100);args=parser.parse_args();assert 1<=args.batch_repeats<=1000
 assert load(HERE/'CODE_FREEZE.json')['files_sha256']==freeze(HERE)
 source=ROOT/'pipeline_v2/reviews/cm4_q42_review_loop_audit';validate(source)
 rows=lines(source/'TIMELINE.jsonl');predictions=lines(HERE/'PREDICTIONS.jsonl');bench=load(HERE/'BENCHMARK.json');config=load(HERE/'CONFIG.json')
 methods={'q44b':(lambda:Detector(config['max_period'],config['repetitions']),adapt),'q44':(lambda:Previous(3),previous_adapt),'baseline':(lambda:ActionBaseline(3),previous_adapt)}
 metrics=[];summary={}
 for name,(factory,adapter) in methods.items():
  detector=factory()
  for row,pred in zip(rows,predictions):
   start=time.perf_counter_ns();observation=adapter(row);adapter_ns=time.perf_counter_ns()-start
   start=time.perf_counter_ns();cpu=time.process_time_ns();actual=detector.update(observation);cpu_ns=time.process_time_ns()-cpu;wall_ns=time.perf_counter_ns()-start
   assert actual==pred[name]
   metrics.append(dict(method=name,session_id=row['session_id'],ordinal=row['ordinal'],adapter_wall_ns=adapter_ns,detector_wall_ns=wall_ns,detector_cpu_ns=cpu_ns,process_working_set_bytes=rss()))
  subset=[m for m in metrics if m['method']==name];stats={}
  for field in ('adapter_wall_ns','detector_wall_ns','detector_cpu_ns','process_working_set_bytes'):
   values=sorted(m[field] for m in subset if m[field] is not None)
   stats[field]=dict(samples=len(values),unknown=270-len(values),minimum=min(values) if values else None,median=statistics.median(values) if values else None,p95_nearest_rank=values[max(0,(95*len(values)+99)//100-1)] if values else None,maximum=max(values) if values else None)
  observations=[adapter(row) for row in rows];start=time.perf_counter_ns();cpu=time.process_time_ns()
  for _ in range(args.batch_repeats):
   detector=factory()
   for observation in observations:detector.update(observation)
  batch_cpu=time.process_time_ns()-cpu;batch_wall=time.perf_counter_ns()-start
  summary[name]=dict(per_step=stats,batch_cpu_ns=batch_cpu,batch_wall_ns=batch_wall,batch_updates=len(rows)*args.batch_repeats,amortized_batch_cpu_ns=batch_cpu/(len(rows)*args.batch_repeats))
 (HERE/'COMPARISON_METRICS.jsonl').write_text(''.join(json.dumps(m,sort_keys=True)+'\n' for m in metrics),encoding='utf8',newline='\n')
 write('RESOURCE_SUMMARY.json',dict(methods=summary,scope='Post-score descriptive same-input measurement; outputs verified against locked predictions. Batch uses preadapted observations and includes detector construction each repeat; excludes input/adapter/output/validation.',limitations=['Per-step CPU can quantize to zero; zero is not no work.','RAM is entire process with input rows, observations and outputs loaded; not isolated per-detector allocation.','Timing/RSS vary by host/cache/scheduler and are not historical pilot metrics.','Diagnostic instrumentation only; no algorithm or thresholds changed after scoring.']))
 review=[];special=[]
 for row,p in zip(rows,predictions):
  for segment in bench['q44b']['segments']:
   if (row['query_case_id'],row['variant'])!=(segment['query_case_id'],segment['variant']):continue
   alerts=[method for method in methods if row['ordinal'] in next(s for s in bench[method]['segments'] if (s['query_case_id'],s['variant'])==(row['query_case_id'],row['variant']))['methods']['detector']['pre_segment_warnings']]
   record={k:row[k] for k in ('query_case_id','need_id','search_query_id','candidate_case_id','variant','session_id','attempt_id','native_request_id','ordinal','action','new_visible_proven_bytes','content_new_bytes_ignoring_rights')}
   record.update(warning_methods=alerts,q44b=p['q44b'],assessment='Observable context/coverage or authority change; semantic necessity UNKNOWN, not false-positive gold')
   if alerts:review.append(record)
   if row['ordinal']==segment['start']-1:special.append(record)
 completed=[s for s in bench['q44b']['sessions'] if s['complete']]
 write('ALERT_REVIEW.json',dict(post_prediction_only=True,early_alerts=review,pre_segment_boundary_checks=special,completed_sessions=len(completed),completed_request_denominator=sum(s['requests'] for s in completed),completed_warning_counts={method:sum(len(s['methods']['detector']['warning_ordinals']) for s in bench[method]['sessions'] if s['complete']) for method in methods},interpretation='Known diagnostic segments; completed sessions are not semantic negative gold. No savings inferred.'))
 assert load(HERE/'CODE_FREEZE.json')['files_sha256']==freeze(HERE);validate(source)
 print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
