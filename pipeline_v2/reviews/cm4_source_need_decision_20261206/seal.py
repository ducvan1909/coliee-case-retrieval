"""Seal the locally verified source-need policy package; no provider execution."""
from pathlib import Path
import json
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from pipeline_v2.experiments.cm4_source_need_decision import experiment

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    plan=experiment.validate_plan(read_json(OUT/'PLAN.json'),ROOT)
    audit=read_json(OUT/'DECODER_AUDIT.json');validation=read_json(OUT/'VALIDATION.json')
    if audit['plan_sha256']!=fingerprint(plan) or audit['mismatches']!=0 or audit['cases']!=384:
        raise RuntimeError('Decoder evidence differs from final plan')
    if validation['new_tests_passed']!=20 or validation['regression_tests_passed']!=17:
        raise RuntimeError('Local validation incomplete')
    names={p.relative_to(ROOT).as_posix() for p in OUT.iterdir() if p.is_file() and p.name!='READY.json'}
    names.update(plan['code_pins']['experiment_files'])
    binding=plan['code_pins']['native_engine_binding']
    names.update(name for name in binding if (ROOT/name).is_file())
    names.update(p.relative_to(ROOT).as_posix() for p in (ROOT/'pipeline_v2/experiments/cm4_source_need_decision/tests').glob('*.py'))
    names.update(p['source_path'] for p in plan['packets'])
    names.add('pipeline_v2/docs/plan/CM4_SOURCE_NEED_DECISION_POLICY_20261206.md')
    names.add('pipeline_v2/docs/CM4_AG_MONITORING.md')
    names.update(p.relative_to(ROOT).as_posix() for p in (ROOT/'pipeline_v2/configuration').glob('*.py'))
    ready={'status':'LOCAL_READY_FOR_AG_SOURCE_NEED_POLICY','run_id':plan['run_id'],
        'artifact_pins':{name:digest(ROOT/name) for name in sorted(names)},
        'plan_sha256':fingerprint(plan),'stage2_calls':0,'query_case_context_retrieval':'DEFERRED',
        'provider_calls_by_codex':0,'semantic_quality':'NOT_ASSESSED'}
    write_once(OUT/'READY.json',ready)
    print(json.dumps({'status':ready['status'],'pins':len(names),'provider_calls':0}))


if __name__=='__main__':main()
