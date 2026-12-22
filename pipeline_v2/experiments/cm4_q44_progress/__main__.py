"""Offline replay CLI; benchmark labels are consulted only after predictions."""
import argparse,collections,ctypes,hashlib,json,statistics,time
from pathlib import Path
from .detector import Detector,ActionBaseline,adapt

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path): return json.loads(path.read_text(encoding='utf8'))
def write(path,value): path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf8',newline='\n')
def rss():
    try:
        from ctypes import wintypes
        class Counters(ctypes.Structure):
            _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ['peak','working','quotaPeakPaged','quotaPaged','quotaPeakNonPaged','quotaNonPaged','pagefile','peakPagefile']]
        counter=Counters();counter.cb=ctypes.sizeof(counter)
        kernel=ctypes.WinDLL('kernel32');kernel.GetCurrentProcess.restype=wintypes.HANDLE
        api=ctypes.WinDLL('psapi').GetProcessMemoryInfo;api.argtypes=[wintypes.HANDLE,ctypes.c_void_p,wintypes.DWORD]
        if not api(kernel.GetCurrentProcess(),ctypes.byref(counter),counter.cb):return None
        return counter.working
    except (AttributeError,OSError): return None

def validate(root):
    lock=root/'OUTPUT_LOCK.json'
    if sha(lock)!='da7832dcd8ba171a99d25a3c0a25e6abf7b7419fd17b44edad31b478c66fc002':raise ValueError('Q4.2 output lock mismatch')
    for line in (root/'CHECKSUMS.sha256').read_text(encoding='utf8').splitlines():
        h,name=line.split('  ',1)
        if Path(name).name!=name or sha(root/name)!=h:raise ValueError('Q4.2 checksum mismatch: '+name)
    for name,h in read(lock)['files_sha256'].items():
        if sha(root/name)!=h:raise ValueError('Q4.2 locked file mismatch')
    return {p.name:sha(p) for p in root.iterdir() if p.is_file()}

def replay(rows,threshold=3,baseline_threshold=None):
    detector=Detector(threshold);baseline=ActionBaseline(threshold if baseline_threshold is None else baseline_threshold)
    return [dict(detector=detector.update(adapt(r)),baseline=baseline.update(adapt(r))) for r in rows]

def score(rows,predictions,sessions):
    # Known diagnostic labels live ONLY in this scorer, never in detector/adaptor.
    labels=[('024310.txt','BASELINE',38,50),('024310.txt','CONTEXT',11,17),('016438.txt','CONTEXT',28,33)]
    result={'known_labels_not_blind':True,'segments':[],'sessions':[],'proven_savings_usd':None}
    for query,variant,start,end in labels:
        scoped=[(r,p) for r,p in zip(rows,predictions) if r['query_case_id']==query and r['variant']==variant]
        segment=dict(query_case_id=query,variant=variant,start=start,end=end,request_count=end-start+1,methods={})
        for method in ('detector','baseline'):
            alarms=[r['ordinal'] for r,p in scoped if p[method]['warning']]
            inside=[n for n in alarms if start<=n<=end];first=min(inside) if inside else None
            segment['methods'][method]=dict(first_session_warning=min(alarms) if alarms else None,first_segment_warning=first,delay_steps=first-start if first else None,missed=first is None,pre_segment_warnings=[n for n in alarms if n<start],warning_ordinals=inside,observed_cost_inclusive_usd=sum(r['cost_usd'] for r,p in scoped if first<=r['ordinal']<=end) if first is not None else None,observed_cost_exclusive_usd=sum(r['cost_usd'] for r,p in scoped if first<r['ordinal']<=end) if first is not None else None,cost_scope='observed charge only; inclusive/exclusive warning request, through known segment end; not savings')
        result['segments'].append(segment)
    for session in sessions:
        sid=session['session_id'];scoped=[(r,p) for r,p in zip(rows,predictions) if r['session_id']==sid]
        result['sessions'].append(dict(session_id=sid,query_case_id=session['query_case_id'],variant=session['variant'],complete=session['complete'],requests=len(scoped),methods={m:dict(warning_ordinals=[r['ordinal'] for r,p in scoped if p[m]['warning']],interpretation='Needs individual evidence review; completion alone is not false-positive gold') for m in ('detector','baseline')}))
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--input',type=Path,default=Path('pipeline_v2/reviews/cm4_q42_review_loop_audit'));parser.add_argument('--output',type=Path,default=Path('pipeline_v2/reviews/cm4_q44_progress'));args=parser.parse_args()
    if args.output.resolve()==args.input.resolve() or args.input.resolve() in args.output.resolve().parents: raise ValueError('Output must not modify locked input tree')
    started=time.perf_counter_ns();hashes=validate(args.input)
    config=read(args.output/'CONFIG.json');rows=[json.loads(line) for line in (args.input/'TIMELINE.jsonl').read_text(encoding='utf8').splitlines()];load_ns=time.perf_counter_ns()-started
    detector=Detector(config['threshold']);baseline=ActionBaseline(config['baseline_threshold']);predictions=[];metrics=[]
    for row in rows:
        t=time.perf_counter_ns();observation=adapt(row);adapter_ns=time.perf_counter_ns()-t
        t=time.perf_counter_ns();c=time.process_time_ns();decision=detector.update(observation);cpu=time.process_time_ns()-c;wall=time.perf_counter_ns()-t
        t=time.perf_counter_ns();simple=baseline.update(observation);simple_ns=time.perf_counter_ns()-t
        predictions.append(dict(attempt_id=row['attempt_id'],native_request_id=row['native_request_id'],query_case_id=row['query_case_id'],variant=row['variant'],detector=decision,baseline=simple))
        metrics.append(dict(session_id=row['session_id'],ordinal=row['ordinal'],detector_cpu_ns=cpu,detector_wall_ns=wall,adapter_wall_ns=adapter_ns,baseline_wall_ns=simple_ns,process_working_set_bytes=rss(),ram_scope='whole-process working set, not detector allocation; sampled after step'))
    for name,data in [('PREDICTIONS.jsonl',predictions),('METRICS.jsonl',metrics)]: (args.output/name).write_text(''.join(json.dumps(v,sort_keys=True)+'\n' for v in data),encoding='utf8',newline='\n')
    benchmark=score(rows,predictions,read(args.input/'SESSIONS.json'));write(args.output/'BENCHMARK.json',benchmark)
    prefix_ok=all(replay(rows[:n],config['threshold'],config['baseline_threshold'])==[{k:p[k] for k in ('detector','baseline')} for p in predictions[:n]] for n in range(1,len(rows)+1))
    write(args.output/'VALIDATION.json',dict(prefix_invariance_all_prefixes=prefix_ok,prefixes_checked=len(rows),attempts=len(rows),sessions=len({r['session_id'] for r in rows}),configuration_sha256=sha(args.output/'CONFIG.json'),detector_sha256=sha(Path(__file__).with_name('detector.py')),input_sha256=hashes,load_validate_parse_wall_ns=load_ns,detector_total_cpu_ns=sum(m['detector_cpu_ns'] for m in metrics),detector_median_wall_ns=statistics.median(m['detector_wall_ns'] for m in metrics),detector_max_wall_ns=max(m['detector_wall_ns'] for m in metrics),measurement_note='timings nondeterministic, isolated from decision stream; OS process working set sampled separately'))
    assert prefix_ok
    print(json.dumps(dict(attempts=len(rows),prefix_invariance=prefix_ok,segment_results=benchmark['segments']),indent=2))
if __name__=='__main__': main()
