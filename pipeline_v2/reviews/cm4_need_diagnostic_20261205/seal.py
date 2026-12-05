"""Accept the locally checked package; does not grant or execute provider effects."""
from pathlib import Path
import json

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_need_diagnostic.core import validate_plan

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    plan = validate_plan(read_json(OUT / 'PLAN.json'), ROOT)
    decoder = read_json(OUT / 'DECODER_AUDIT.json')
    dense = read_json(OUT / 'OFFLINE_DENSE_VALIDATION.json')
    tests = read_json(OUT / 'VALIDATION.json')
    if (decoder['plan_sha256'] != fingerprint(plan) or decoder['cases'] != 96
            or decoder['mismatches'] != 0 or dense['status'] != 'PASS'
            or dense['historical_top100_case_agreements'] != 100
            or tests['unit_tests_passed'] != 19 or tests['unit_tests_failed'] != 0):
        raise RuntimeError('Required local validation differs')
    names = {p.relative_to(ROOT).as_posix() for p in OUT.iterdir() if p.is_file() and p.name != 'READY.json'}
    names.update(plan['code_pins'])
    names.update(p.relative_to(ROOT).as_posix() for p in
                 (ROOT / 'pipeline_v2/experiments/cm4_need_diagnostic/tests').glob('*.py'))
    names.add(plan['packets'][0]['source_path'])
    ready = {'status': 'LOCAL_READY_FOR_AG_DIAGNOSTIC', 'run_id': plan['run_id'],
             'plan_file_sha256': digest(OUT / 'PLAN.json'), 'plan_fingerprint': fingerprint(plan),
             'artifact_pins': {name: digest(ROOT / name) for name in sorted(names)},
             'provider_calls_by_codex': 0, 'semantic_quality': 'NOT_ASSESSED',
             'runtime_live_check': 'required before AG generation',
             'execution_instructions': 'AG_RUN.md', 'native_pipeline_replay': False}
    write_once(OUT / 'READY.json', ready)
    print(json.dumps({'status': ready['status'], 'artifact_pins': len(ready['artifact_pins']),
                      'provider_calls': 0}))


if __name__ == '__main__':
    main()
