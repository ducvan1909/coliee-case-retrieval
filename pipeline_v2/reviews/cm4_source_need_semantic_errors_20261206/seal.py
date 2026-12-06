"""Local acceptance of source-grounded historical-error probes; zero RPC."""
from pathlib import Path
import json
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from pipeline_v2.experiments.cm4_source_need_decision import experiment

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    plan=experiment.validate_plan(read_json(OUT/'PLAN.json'),ROOT)
    audit=read_json(OUT/'DECODER_AUDIT.json')
    if audit['plan_sha256']!=fingerprint(plan)or audit['cases']!=384 or audit['mismatches']!=0:
        raise RuntimeError('Final native decoder evidence differs')
    validation=read_json(OUT/'VALIDATION.json')
    if validation['packet_tests_passed']!=4:raise RuntimeError('Source packet tests incomplete')
    names={p.relative_to(ROOT).as_posix()for p in OUT.iterdir()if p.is_file()and p.name!='READY.json'}
    names.update(plan['code_pins']['experiment_files'])
    names.update(n for n in plan['code_pins']['native_engine_binding']if(ROOT/n).is_file())
    names.update(p['source_path']for p in plan['packets'])
    names.update(['pipeline_v2/reviews/cm4_survey_semantic_20261125/decisions.json',
                  'pipeline_v2/reviews/cm4_survey_semantic_20261125/REPORT.md',
                  'pipeline_v2/docs/CM4_AG_MONITORING.md'])
    names.update(p.relative_to(ROOT).as_posix()for p in(ROOT/'pipeline_v2/configuration').glob('*.py'))
    ready={'status':'LOCAL_READY_FOR_AG_SOURCE_NEED_POLICY','run_id':plan['run_id'],
        'artifact_pins':{n:digest(ROOT/n)for n in sorted(names)},'plan_sha256':fingerprint(plan),
        'historical_exact_request_replay':False,'current_qwen38_failure_reproduced':False,
        'stage2_calls':0,'provider_calls_by_codex':0,'semantic_quality':'NOT_ASSESSED'}
    write_once(OUT/'READY.json',ready)
    print(json.dumps({'status':ready['status'],'pins':len(names),'provider_calls':0}),flush=True)


if __name__=='__main__':main()
