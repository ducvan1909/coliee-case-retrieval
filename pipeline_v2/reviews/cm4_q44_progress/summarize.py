"""Reproduce descriptive resource summary and post-prediction alert review."""
from pathlib import Path
import argparse,hashlib,json,statistics,sys,time
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q44_progress.detector import Detector,adapt
from pipeline_v2.experiments.cm4_q44_progress.__main__ import validate
HERE=Path(__file__).resolve().parent

def load(name): return json.loads((HERE/name).read_text(encoding='utf8'))
def lines(path): return [json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]
def write(name,value): (HERE/name).write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf8',newline='\n')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--batch-repeats',type=int,default=100);args=parser.parse_args()
    if not 1<=args.batch_repeats<=1000: raise ValueError('batch repeats must be 1..1000')
    source=ROOT/'pipeline_v2/reviews/cm4_q42_review_loop_audit';validate(source)
    rows=lines(source/'TIMELINE.jsonl');pred=lines(HERE/'PREDICTIONS.jsonl');metrics=lines(HERE/'METRICS.jsonl');config=load('CONFIG.json')
    assert len(rows)==len(pred)==len(metrics)==270
    summary={}
    for field in ('detector_cpu_ns','detector_wall_ns','adapter_wall_ns','baseline_wall_ns','process_working_set_bytes'):
        values=sorted(m[field] for m in metrics if m[field] is not None)
        summary[field]=dict(samples=len(values),unknown=len(metrics)-len(values),minimum=min(values) if values else None,median=statistics.median(values) if values else None,p95_nearest_rank=values[max(0,(95*len(values)+99)//100-1)] if values else None,maximum=max(values) if values else None)
    obs=[adapt(row) for row in rows]
    start=time.perf_counter_ns();cpu=time.process_time_ns()
    for _ in range(args.batch_repeats):
        detector=Detector(config['threshold'])
        for item in obs: detector.update(item)
    batch_cpu=time.process_time_ns()-cpu;batch_wall=time.perf_counter_ns()-start
    count=len(obs)*args.batch_repeats
    write('RESOURCE_SUMMARY.json',dict(per_step=summary,batch_cpu_check=dict(repetitions=args.batch_repeats,updates=count,cpu_ns=batch_cpu,wall_ns=batch_wall,amortized_cpu_ns=batch_cpu/count,scope='Synthetic repeated replay CPU measurement, preadapted observations; includes Detector construction each repeat, excludes input load/adapter/metrics/output. Not historical per-request CPU.'),clock=dict(implementation=time.get_clock_info('process_time').implementation,reported_resolution_seconds=time.get_clock_info('process_time').resolution),limitations=['Per-step CPU samples may all quantize to zero; zero is not proof of zero CPU work.','Working set is for whole CLI process, including preloaded future input rows and accumulated outputs, not isolated detector RAM.','Timing/working set vary by host, scheduler, cache and instrumentation; one descriptive run.'],detector_sha256=hashlib.sha256((ROOT/'pipeline_v2/experiments/cm4_q44_progress/detector.py').read_bytes()).hexdigest()))
    bounds={('024310.txt','BASELINE'):38,('024310.txt','CONTEXT'):11,('016438.txt','CONTEXT'):28}
    review=[]
    for row,p in zip(rows,pred):
        if not p['baseline']['warning'] or row['ordinal']>=bounds.get((row['query_case_id'],row['variant']),0): continue
        review.append(dict(query_case_id=row['query_case_id'],need_id=row['need_id'],search_query_id=row['search_query_id'],candidate_case_id=row['candidate_case_id'],variant=row['variant'],session_id=row['session_id'],attempt_id=row['attempt_id'],native_request_id=row['native_request_id'],ordinal=row['ordinal'],action=row['action'],source_permission_display_new_bytes=row['new_visible_proven_bytes'],globally_new_content_bytes=row['content_new_bytes_ignoring_rights'],detector_reasons=p['detector']['reason_codes'],assessment='EARLY_ALERT_WITH_MEASURED_CONTEXT_OR_AUTHORITY_CHANGE',semantic_necessity='UNKNOWN; not independently labeled false-positive gold',evidence_boundary='Payload before current action; state delta after current action'))
    benchmark=load('BENCHMARK.json')
    completed=[s for s in benchmark['sessions'] if s['complete']]
    write('ALERT_REVIEW.json',dict(post_prediction_analysis_only=True,known_q42_segments_not_blind=True,completed_session_count=len(completed),completed_request_denominator=sum(s['requests'] for s in completed),completed_warning_counts={method:sum(len(s['methods'][method]['warning_ordinals']) for s in completed) for method in ('detector','baseline')},early_baseline_alerts=review,interpretation='Completion is not semantic false-positive gold. Every alert outside known segment is reviewed as an observation, not automatically called wrong. No warnings on all seven completed sessions in this replay.'))
    print(json.dumps(dict(resource_samples=270,batch_updates=count,reviewed_early_alerts=len(review),completed_sessions=len(completed))))
if __name__=='__main__': main()
