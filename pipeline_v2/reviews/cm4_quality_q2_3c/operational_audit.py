"""Q2.3b API vs Q2.3c config adapter/body/count/telemetry, all synthetic and local."""
import argparse
from copy import deepcopy
from hashlib import sha256
import importlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns,process_time_ns
import types
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];sys.path.insert(0,str(ROOT))
BASE='5bcc30c8adf4070f0f5e7729fdef32bb1af0dbb8'
PRODUCTION=(
 'pipeline_v2/experiments/cm4_local_runtime/__main__.py','pipeline_v2/experiments/cm4_local_runtime/plan.py',
 'pipeline_v2/experiments/cm4_local_runtime/runner.py','pipeline_v2/experiments/cm4_local_runtime/train_run.py',
 'pipeline_v2/experiments/cm4_modal_runtime/configured.py','pipeline_v2/experiments/cm4_modal_runtime/worker.py',
 'pipeline_v2/experiments/cm4_modal_runtime/compact_profile_telemetry.py',
 'pipeline_v2/experiments/context_manager_v2/engine.py','pipeline_v2/experiments/context_manager_v2/case_profile_projection.py')


def current_hashes():return {p:sha256((ROOT/p).read_bytes()).hexdigest() for p in PRODUCTION}


def load_base():
    package='pipeline_v2.experiments.context_manager_v2';parent=importlib.import_module(package);hashes={}
    for name in ('prompt_profiles','model_view','case_profile_projection','engine'):
        path='pipeline_v2/experiments/context_manager_v2/'+name+'.py'
        raw=subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT)
        module=types.ModuleType(package+'.'+name);module.__file__=str(ROOT/path);module.__package__=package
        sys.modules[module.__name__]=module;setattr(parent,name,module)
        exec(compile(raw,str(ROOT/path),'exec'),module.__dict__);hashes[path]=sha256(raw).hexdigest()
    return hashes


def percentile(values,p):
    values=sorted(values);x=(len(values)-1)*p;a=int(x);b=min(a+1,len(values)-1)
    return values[a]+(values[b]-values[a])*(x-a)


def worker(variant,mode,main_root,repeats):
    start_hashes=current_hashes()
    reference=load_base() if variant=='BASE' else {}
    from pipeline_v2.agent_harness.contracts import encode,fingerprint
    from pipeline_v2.experiments.cm4_local_runtime import plan
    from pipeline_v2.experiments.cm4_modal_runtime.compact_profile_telemetry import collect, write_snapshot, read_snapshot
    from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
    from pipeline_v2.reviews.cm4_quality_q2_3b.engine_fixture import make_engine,open_review
    from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import transport,provider_body
    from pipeline_v2.reviews.cm4_quality_q2_3b.benchmark import ram
    from pipeline_v2.reviews.cm4_quality_q2_3c.configuration_probe import entry_for
    timing=[]
    with TemporaryDirectory(prefix='q23c-local-audit-') as directory:
        root=Path(directory);(root/'entry.json').write_text(json.dumps(entry_for(mode)),encoding='utf-8')
        option=plan.profile_option(plan._entry(root,'entry.json'))
        engine,tools,_=make_engine(root/'engine',mode=option['mode'] if option else None)
        open_review(engine,tools)
        local=transport(root/'provider',main_root)
        engine.input_policy=InputPolicy(local,instruction_profile='phase_instructions_v1',decision_contract='citation_v1',citation_prompt_version='citation_v2')
        count={'calls':0};original=local._count_prompt
        def counting(prompt):count['calls']+=1;return original(prompt)
        local._count_prompt=counting
        snapshots=[];previews=[]
        for _ in range(2):
            before=count['calls'];previews.append(engine.prepare(admit=False));snapshots.append(count['calls']-before)
        assert previews[0]['payload']==previews[1]['payload']
        before_requests=engine.state().usage()['requests']
        def measured(operation,fn):
            values=[]
            for _ in range(repeats):
                c,w=process_time_ns(),perf_counter_ns();fn();values.append(((process_time_ns()-c)/1e6,(perf_counter_ns()-w)/1e6))
            working,peak=ram()
            timing.append(dict(variant=variant,mode=mode,operation=operation,samples=repeats,
                cpu_p50_ms=percentile([x[0] for x in values],.5),cpu_p95_ms=percentile([x[0] for x in values],.95),cpu_total_ms=sum(x[0] for x in values),
                wall_p50_ms=percentile([x[1] for x in values],.5),wall_p95_ms=percentile([x[1] for x in values],.95),wall_total_ms=sum(x[1] for x in values),
                working_set_bytes=working,process_peak_bytes=peak,provider_calls=0))
        measured('prepare_preview',lambda:engine.prepare(admit=False))
        assert engine.state().usage()['requests']==before_requests
        before=count['calls'];admitted=engine.prepare(admit=True);snapshots.append(count['calls']-before)
        assert engine.state().usage()['requests']==before_requests+1
        body,tokens=provider_body(admitted,local)
        manifest=admitted['manifest'];request_id=admitted['request_id']
        # Durable pre-POST records and responses are synthetic fixtures, never POSTs.
        for index in range(3):
            folder=local.directory/(request_id if index==0 else request_id+'-retry'+str(index));folder.mkdir(parents=True)
            attempt=dict(version='openrouter-attempt-v1',request_id=request_id,retry_index=index,body=body,
                body_sha256=fingerprint(body),payload_sha256=manifest['payload_sha256'],schema_sha256=manifest['schema_sha256'],
                transport_fingerprint=fingerprint(local.api),local_estimated_input_tokens=tokens)
            (folder/'attempt.json').write_text(json.dumps(attempt),encoding='utf-8')
            if index<2:
                response={'status_code':503 if index==0 else 200,'http_elapsed_ms':1.0,
                    'body':json.dumps({'error':{'code':503}} if index==0 else {'usage':{'prompt_tokens':tokens,'completion_tokens':16}})}
                (folder/'response.json').write_text(json.dumps(response),encoding='utf-8')
        before=count['calls'];summary=collect(engine,local);collect_calls=count['calls']-before
        assert collect_calls==0
        row=next(r for r in summary['requests'] if r['request_id']==request_id)
        assert len(row['attempts'])==3 and sum(a['submission']=='response_observed' for a in row['attempts'])==2
        assert sum(a['submission']=='UNKNOWN' for a in row['attempts'])==1
        assert summary['admitted_requests']==before_requests+1
        assert summary['included_requests']==int(variant=='CURRENT' and option is not None)
        for secret in ('Ana Ruiz','Mira Chen','2024 FC 17','case_profile_hint','source_hash'):
            assert secret not in json.dumps(summary)
        for key in ('compact_case_profile_observation','additional_input_tokens','eligible_requests','cpu_ms','wall_ms'):
            assert key not in json.dumps(body)
        measured('collect_admitted_telemetry',lambda:collect(engine,local))
        snapshot_path=root/'COMPACT_PROFILE_TELEMETRY.json'
        measured('collect_and_persist_snapshot',lambda:write_snapshot(snapshot_path,collect(engine,local)))
        assert read_snapshot(snapshot_path)==summary
        restored,_,_=make_engine(root/'engine',mode=option['mode'] if option else None,tools=tools)
        restored.input_policy=engine.input_policy
        restored_summary=collect(restored,local)
        assert restored_summary['admitted_requests']==summary['admitted_requests']
        assert restored_summary['included_requests']==summary['included_requests']
        model=dict(provider_sha256=sha256(encode(body)).hexdigest(),payload_sha256=manifest['payload_sha256'],
            schema_sha256=manifest['schema_sha256'],frozen_spec_sha256=fingerprint(manifest['cm_prompt_spec']),
            evidence_sha256=fingerprint(manifest['excerpts']),aliases_sha256=fingerprint(manifest['wire_aliases']),
            coverage_sha256=fingerprint(manifest['coverage']),input_tokens=tokens,request_id=request_id,
            full_tokenize_calls_per_prepare=snapshots,telemetry_full_tokenize_calls=collect_calls)
        assert current_hashes()==start_hashes,'Production changed during measurement; rerun frozen tree'
        return dict(variant=variant,mode=mode,reference_modules=reference,current_checkout_sha256=start_hashes,model=model,telemetry=summary,
            local_admissions_for_final_request=1,prepare_only_admissions=0,restore_equal_counts=True,
            performance=timing,classification='SYNTHETIC_CONFIG_ADAPTER_AND_REAL_ENGINE; FACTORY_CHAIN_CHECKED_BY_INDEPENDENT_TESTS',provider_calls=0)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--main-root',type=Path,required=True)
    ap.add_argument('--worker',choices=('BASE','CURRENT'));ap.add_argument('--mode',choices=('MISSING','OFF','CORE','CORE_WITH_JUDGES'))
    ap.add_argument('--repeats',type=int,default=5);args=ap.parse_args()
    if args.worker:
        print(json.dumps(worker(args.worker,args.mode,args.main_root,args.repeats)));return
    from pipeline_v2.reviews.cm4_quality_q2_3c.configuration_probe import writecsv
    captures=[];checks=[];performance=[]
    for mode in ('MISSING','OFF','CORE','CORE_WITH_JUDGES'):
        pair=[]
        for variant in ('BASE','CURRENT'):
            raw=subprocess.check_output([sys.executable,'-B',str(Path(__file__).resolve()),'--main-root',str(args.main_root),
                '--worker',variant,'--mode',mode,'--repeats',str(args.repeats)],cwd=ROOT)
            value=json.loads(raw);captures.append(value);pair.append(value);performance+=value['performance']
        equal=pair[0]['model']==pair[1]['model'];assert equal,(mode,pair[0]['model'],pair[1]['model'])
        checks.append(dict(mode=mode,provider_body_equals_q23b_api=equal,request_fingerprint_equal=equal,evidence_menu_schema_equal=equal,
            prepare_only_admissions=0,final_admissions=1,telemetry_extra_tokenizations=0,restored_counts_equal=True,
            physical_attempt_fixture_records=3,response_observed=2,submission_unknown=1,provider_calls=0))
    writecsv(HERE/'MOCK_RESULTS.csv',checks);writecsv(HERE/'PERFORMANCE.csv',performance)
    (HERE/'OPERATIONAL_PROOF.json').write_text(json.dumps(dict(base=BASE,captures=captures,provider_calls=0),indent=2)+'\n',encoding='utf-8')
    print(json.dumps(checks))


if __name__=='__main__':main()
