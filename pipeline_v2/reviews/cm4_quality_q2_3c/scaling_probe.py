"""Synthetic host-reader scaling only; never creates campaign/native admissions."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns,perf_counter_ns
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.compact_profile_telemetry import collect
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.reviews.cm4_quality_q2_3b.engine_fixture import make_engine,open_review
from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import transport
from pipeline_v2.reviews.cm4_quality_q2_3c.operational_audit import percentile
from pipeline_v2.reviews.cm4_quality_q2_3c.configuration_probe import writecsv


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--main-root',type=Path,required=True);args=ap.parse_args()
    rows=[]
    with TemporaryDirectory(prefix='q23c-reader-scaling-') as directory:
        root=Path(directory);engine,tools,_=make_engine(root/'engine',mode='CORE');open_review(engine,tools)
        local=transport(root/'transport',args.main_root);engine.input_policy=InputPolicy(local,instruction_profile='phase_instructions_v1',decision_contract='citation_v1',citation_prompt_version='citation_v2')
        prepared=engine.prepare(admit=True);original=engine.state().requests[prepared['request_id']]
        for count in (1,10,100):
            requests={}
            for index in range(count):
                request_id=sha256(('synthetic-scaling-'+str(index)).encode()).hexdigest()
                manifest=deepcopy(prepared['manifest']);manifest['request_id']=request_id
                manifest['compact_case_profile_observation']['request_id']=request_id
                relative='manifests/scaling-'+request_id+'.json'
                target=engine.directory/relative;target.parent.mkdir(exist_ok=True)
                target.write_text(json.dumps(manifest),encoding='utf-8')
                request=deepcopy(original);request.update(request_id=request_id,cm_manifest_path=relative,cm_manifest_sha256=fingerprint(manifest))
                requests[request_id]=request
            proxy=SimpleNamespace(state=lambda:SimpleNamespace(requests=requests,receipts={}),_manifest=engine._manifest)
            samples=[]
            for _ in range(5):
                cpu,wall=process_time_ns(),perf_counter_ns();result=collect(proxy)
                samples.append(((process_time_ns()-cpu)/1e6,(perf_counter_ns()-wall)/1e6))
                assert result['admitted_requests']==count and result['included_requests']==count
            rows.append(dict(history_rows=count,samples=5,cpu_p50_ms=percentile([v[0] for v in samples],.5),
                cpu_p95_ms=percentile([v[0] for v in samples],.95),wall_p50_ms=percentile([v[1] for v in samples],.5),
                wall_p95_ms=percentile([v[1] for v in samples],.95),classification='SIMULATED_READER_HISTORY_NO_PHYSICAL_ATTEMPTS',
                provider_calls=0,native_admissions_added_by_scaling=0))
    writecsv(HERE/'PERFORMANCE_SCALING.csv',rows);print(json.dumps(rows))


if __name__=='__main__':main()
