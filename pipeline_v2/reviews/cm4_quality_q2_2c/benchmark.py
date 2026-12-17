"""CPU/wall/Python peak and Windows process RAM for archived Q2.2c stages."""
import argparse
from collections import defaultdict
import ctypes
import csv
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from time import perf_counter_ns,process_time_ns
import tracemalloc
from replay import HERE,ROOT,PACKAGE,load,rows
from compare import writecsv
from check_inputs import verify

def percentile(values,p):
    v=sorted(values);x=(len(v)-1)*p;a=int(x);b=min(a+1,len(v)-1)
    return v[a]+(v[b]-v[a])*(x-a)

def process_ram():
    """Process working set and lifetime peak; not per-call allocation peaks."""
    if sys.platform!='win32':return None,None
    try:
        from ctypes import wintypes
        class PMC(ctypes.Structure):
            _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[
                (n,ctypes.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage',
                'QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
        counters=PMC();counters.cb=ctypes.sizeof(counters)
        kernel=ctypes.windll.kernel32;kernel.GetCurrentProcess.restype=wintypes.HANDLE
        call=ctypes.windll.psapi.GetProcessMemoryInfo
        call.argtypes=[wintypes.HANDLE,ctypes.POINTER(PMC),wintypes.DWORD]
        if not call(kernel.GetCurrentProcess(),ctypes.byref(counters),counters.cb):return None,None
        return counters.WorkingSetSize,counters.PeakWorkingSetSize
    except (OSError,AttributeError):return None,None

def union_size(spans):
    total=end=0
    for a,b in sorted(spans):
        total+=max(0,b-max(a,end));end=max(end,b)
    return total

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    ap.add_argument('--stage',required=True)
    ap.add_argument('--passes',type=int,default=3)
    ap.add_argument('--memory',choices=('all','reuse','none'),default='reuse')
    args=ap.parse_args();verify(args.main_root)
    stage=HERE/'stages'/args.stage
    rules=load(PACKAGE+'.case_identity_rules',stage/'case_identity_rules.py')
    cip=load(PACKAGE+'._q22c_perf_profile',stage/'case_identity_profile.py')
    from pipeline_v2.experiments.context_manager_v2 import whole_case_source_index as idx
    cases=[]
    for cohort,folder in (('old120','cm4_profile_reference_offline_20261216'),('new120','cm4_profile_reference_q22b_20261217')):
        for item in rows(args.main_root/'pipeline_v2/reviews'/folder/'SAMPLE_INVENTORY.csv'):
            raw=(args.main_root/'data/task1_train_files_2026/cases'/item['case_id']).read_bytes()
            if sha256(raw).hexdigest()!=item['source_hash']:raise ValueError('Raw source changed')
            cases.append((cohort,item,raw))
    samples=defaultdict(list);peaks=defaultdict(list);coverage=[];ram0,_=process_ram()
    def run_case(cohort,item,raw,*,timing=False,memory=False):
        cid,version,digest=item['case_id'],item['source_version'],item['source_hash']
        def measured(operation,role,fn):
            trace=memory and (args.memory=='all' or operation=='reuse')
            if trace:tracemalloc.start()
            c,w=process_time_ns(),perf_counter_ns();result=fn()
            elapsed=((process_time_ns()-c)/1e6,(perf_counter_ns()-w)/1e6)
            key=(cohort,item['eval_split'],operation,role)
            if timing:samples[key].append(elapsed)
            if trace:
                peaks[key].append(tracemalloc.get_traced_memory()[1]);tracemalloc.stop()
            return result
        index=measured('index','shared source',lambda:idx.build_index(cid,version,digest,raw))
        for role in ('query case','candidate case'):
            if not memory or args.memory=='all':
                measured('fresh',role,lambda:cip.build_profile(cid,role,version,digest,raw))
            measured('reuse',role,lambda:cip.build_profile(cid,role,version,digest,raw,index=index))
        return index
    for cohort,item,raw in cases[:5]:run_case(cohort,item,raw)
    for repetition in range(args.passes):
        for cohort,item,raw in cases:run_case(cohort,item,raw,timing=True)
        print(f'{args.stage} timing pass {repetition+1}/{args.passes} done',flush=True)
    if args.memory!='none':
        for i,(cohort,item,raw) in enumerate(cases,1):
            run_case(cohort,item,raw,memory=True)
            if i%40==0:print(f'{args.stage} memory cases {i}/{len(cases)}',flush=True)
    for cohort,item,raw in cases:
        index=idx.build_index(item['case_id'],item['source_version'],item['source_hash'],raw)
        regions=rules.profile_source_regions(raw,index)
        coverage.append(dict(stage=args.stage,cohort=cohort,split=item['eval_split'],case_id=item['case_id'],source_bytes=len(raw),
            selected_unique_bytes=union_size([(a,b) for _,a,b in regions]),
            regions=json.dumps(regions),source_sha256=item['source_hash']))
    ram1,ram_peak=process_ram()
    output=[]
    for (cohort,split,operation,role),values in sorted(samples.items()):
        key=cohort,split,operation,role
        selected=[r for r in coverage if r['cohort']==cohort and r['split']==split]
        output.append(dict(stage=args.stage,cohort=cohort,split=split,operation=operation,source_role=role,samples=len(values),
            cpu_p50_ms=percentile([r[0] for r in values],.5),cpu_p95_ms=percentile([r[0] for r in values],.95),
            cpu_max_ms=max(r[0] for r in values),cpu_total_ms=sum(r[0] for r in values),
            wall_p50_ms=percentile([r[1] for r in values],.5),wall_p95_ms=percentile([r[1] for r in values],.95),
            wall_max_ms=max(r[1] for r in values),wall_total_ms=sum(r[1] for r in values),
            peak_python_bytes=max(peaks[key]) if peaks[key] else '',
            stage_process_peak_working_set_bytes=ram_peak if ram_peak is not None else '',
            ram_scope='STAGE_PROCESS_LIFETIME;not_per_operation',python_peak_scope='operation_per_case;separate_pass',
            source_bytes_per_pass=sum(r['source_bytes'] for r in selected),selected_unique_bytes_per_pass=sum(r['selected_unique_bytes'] for r in selected),
            note='fresh includes index; reuse excludes construction but validates source; CPU Windows quantized; timings exclude tracemalloc'))
    writecsv(stage/'PERFORMANCE.csv',output);writecsv(stage/'SOURCE_COVERAGE.csv',coverage)
    meta=dict(stage=args.stage,python=platform.python_version(),platform=platform.platform(),cases=len(cases),passes=args.passes,memory=args.memory,
        source_roles=['query case','candidate case'],working_set_start=ram0,working_set_end=ram1,process_peak_working_set=ram_peak,
        code_sha256={n:sha256((stage/n).read_bytes()).hexdigest() for n in ('case_identity_profile.py','case_identity_rules.py')})
    (stage/'PERFORMANCE_META.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(meta))

if __name__=='__main__':main()
