"""Synthetic information availability and local resource measurements, no verdicts."""
import argparse
from collections import defaultdict
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import tracemalloc

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import build_profile
from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.modal_qwen import PAYLOAD_HEADER
from pipeline_v2.reviews.cm4_quality_q2_3a.prototype import (
    SourceBinding,SelectionContext,project_profile,render,VARIANTS,PROFILE_NONE)
from pipeline_v2.reviews.cm4_quality_q2_3a.historical_benchmark import (
    writecsv,percentile,local_transport,FORMATS,section_for)
from pipeline_v2.reviews.cm4_quality_q2_3a.fixture_adapter import make_fixture
from pipeline_v2.reviews.cm4_quality_q2_3a.offline_adapter import fit_prepared
from pipeline_v2.reviews.cm4_quality_q2_3a.fixtures import UTILITY_CASES
from pipeline_v2.reviews.cm4_quality_q2_3a.utility_inputs import UTILITY_INPUTS,intent_fields

def projection_for(text,role,cid,variant,intent):
    raw=text.encode('utf-8');digest=sha256(raw).hexdigest();version='q23a-utility-v1'
    host=build_profile(cid,role,version,digest,raw)
    return project_profile(host,raw,SourceBinding(cid,role,version,digest),variant,
        selection=SelectionContext(intent_fields(intent))).dto

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    ap.add_argument('--repeats',type=int,default=20)
    args=ap.parse_args()
    transport,_=local_transport(args.main_root)
    annotations={c.name:c for c in UTILITY_CASES}
    # Source adapter change corrected a year-only fixture before any scoring;
    # no date is invented from a year to make extraction work.
    freeze=dict(synthetic_only=True,stage='before utility evaluation',
        note='Year-only source preserved; no invented month/day. No utility results inspected before this freeze.',
        inputs={n:sha256((HERE/n).read_bytes()).hexdigest() for n in ('fixtures.py','utility_inputs.py')})
    (HERE/'FIXTURE_FREEZE.json').write_text(json.dumps(freeze,indent=2)+'\n',encoding='utf-8')
    rows=[];examples=[]
    for source in UTILITY_INPUTS:
        # Selector receives request_intent, never the annotation below.
        for variant in VARIANTS:
            q=projection_for(source.query_source,'query case','123456.txt',variant,source.request_intent)
            candidates=[projection_for(raw,'candidate case',f'{654320+i:06d}.txt',variant,source.request_intent)
                        for i,raw in enumerate(source.candidate_sources)]
            annotation=annotations[source.name]
            expected=set()
            for cue in annotation.distinguishing_cues:
                if 'caption' in cue or 'case name' in cue:expected.add('case_name')
                if 'decision date' in cue:expected.add('decision_date')
                if 'court' in cue:expected.add('court')
                if 'neutral citation' in cue:expected.add('neutral_citation')
            observed=[]
            for slot,c in enumerate(candidates,1):
                fields={f.name for f in c.fields} if c else set()
                observed.append({f.name:tuple((v.text,v.certainty) for v in f.values) for f in c.fields} if c else {})
                for format in FORMATS:
                    section=section_for({'query case':q,'candidate case':c},format)
                    literal=json.dumps(section,ensure_ascii=False,separators=(',',':')) if isinstance(section,dict) else section or ''
                    rows.append(dict(fixture=source.name,variant=variant,format=format,candidate_slot=slot,
                        expected_information_fields='|'.join(sorted(expected)),projected_fields='|'.join(sorted(fields)),
                        distinguishing_fields_present=len(expected&fields),distinguishing_fields_total=len(expected),
                        conflicts_visible=int(bool(c and any(f.conflict for f in c.fields))),
                        inferred_values_visible=sum(v.certainty=='inferred' for f in c.fields for v in f.values) if c else 0,
                        profile_tokens=len(transport._tokenizer.encode(literal,add_special_tokens=False).ids),
                        query_profile_copies=int(q is not None),candidate_profile_copies=int(c is not None),
                        remaining_risk=' | '.join(annotation.ambiguity_to_preserve),
                        interpretation='SYNTHETIC_INFORMATION_AVAILABILITY_NOT_REVIEW_PRECISION_OR_IDENTITY'))
                    if source.name=='near-duplicate-candidates-with-counterevidence' and slot==2 and variant!='PROFILE_NONE':
                        examples.append(dict(variant=variant,format=format,text=literal))
            # This is a lexical observation-set difference, not an identity test.
            for r in rows[-len(candidates)*len(FORMATS):]:
                r['candidate_observation_sets_differ']=int(len(observed)>1 and observed[0]!=observed[1])
    writecsv(HERE/'FIELD_UTILITY.csv',rows)
    (HERE/'RENDER_EXAMPLES.json').write_text(json.dumps(examples,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    performance=[];preservation=[]
    with TemporaryDirectory(prefix='q23a-offline-fixture-') as directory:
        engine,prepared,inputs=make_fixture(directory,main_root=args.main_root)
        for variant in VARIANTS:
            operations={
                'projection':lambda:[project_profile(i.host,i.raw,i.binding,variant,selection=i.selection) for i in inputs],
                'tokenizer':lambda:transport._count_prompt(prepared['manifest']['cm_prompt_spec']['instructions']+PAYLOAD_HEADER+encode(prepared['payload']).decode('utf-8')),
                'fit_provider':lambda:fit_prepared(engine,prepared,inputs,variant),
            }
            for operation,fn in operations.items():
                fn();samples=[]
                for _ in range(args.repeats):
                    c,w=process_time_ns(),perf_counter_ns();fn()
                    samples.append(((process_time_ns()-c)/1e6,(perf_counter_ns()-w)/1e6))
                tracemalloc.start();fn();peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop()
                performance.append(dict(variant=variant,operation=operation,samples=args.repeats,
                    cpu_p50_ms=percentile([r[0] for r in samples],.5),cpu_p95_ms=percentile([r[0] for r in samples],.95),
                    cpu_max_ms=max(r[0] for r in samples),cpu_total_ms=sum(r[0] for r in samples),
                    wall_p50_ms=percentile([r[1] for r in samples],.5),wall_p95_ms=percentile([r[1] for r in samples],.95),
                    wall_max_ms=max(r[1] for r in samples),wall_total_ms=sum(r[1] for r in samples),
                    peak_python_bytes=peak,scope='SYNTHETIC_PREPARED_WIRE_LOCAL_ONLY',
                    note='peak separately measured; Rust/native tokenizer allocations excluded; Windows CPU timer quantized'))
            result=fit_prepared(engine,prepared,inputs,variant)
            preservation.append(dict(scope='SYNTHETIC_REAL_FITTER_FORMATTER',variant=variant,
                result=result['variant'],reason=result['reason'],fallback_none=int(result['fallback']),
                mandatory_evidence_changed=int(result['evidence_changed']),new_receipts=0,new_requests=0))
            # Force a tight budget after baseline freeze; identity hints must
            # disappear before any baseline evidence or tool changes.
            engine.harness.budget.max_payload_tokens=prepared['manifest']['cm_prompt_spec']['input_tokens']
            tight=fit_prepared(engine,prepared,inputs,variant)
            preservation.append(dict(scope='SYNTHETIC_TIGHT_FINAL_FIT',variant=variant,
                result=tight['variant'],reason=tight['reason'],fallback_none=int(tight['fallback']),
                mandatory_evidence_changed=int(tight['evidence_changed']),new_receipts=0,new_requests=0))
            engine.harness.budget.max_payload_tokens=8500
    writecsv(HERE/'PERFORMANCE.csv',performance)
    writecsv(HERE/'FIXTURE_EVIDENCE_PRESERVATION.csv',preservation)
    print(json.dumps(dict(utility_sources=len(UTILITY_INPUTS),utility_rows=len(rows),performance_cells=len(performance),
        network_calls=0,new_model_requests=0)))

if __name__=='__main__':main()
