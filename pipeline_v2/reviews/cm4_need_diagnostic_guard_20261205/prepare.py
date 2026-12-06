"""Seal the wrapper-only successor locally, preserving the original plan/READY."""
from pathlib import Path
import json

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_need_diagnostic import core

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
ORIGINAL = ROOT / 'pipeline_v2/reviews/cm4_need_diagnostic_20261205'


def main():
    original = read_json(ORIGINAL / 'READY.json')
    if original['status'] != 'LOCAL_READY_FOR_AG_DIAGNOSTIC':
        raise RuntimeError('Original diagnostic READY differs')
    for name, pin in original['artifact_pins'].items():
        if digest(ROOT / name) != pin:
            raise RuntimeError('Original sealed artifact changed: ' + name)
    plan = core.validate_plan(read_json(ORIGINAL / 'PLAN.json'), ROOT)
    names = list(original['artifact_pins']) + [(ORIGINAL / 'READY.json').relative_to(ROOT).as_posix()]
    names += [p.relative_to(ROOT).as_posix() for p in OUT.rglob('*') if p.is_file() and p.name != 'READY.json'
              and '__pycache__' not in p.parts]
    ready = {'status': 'LOCAL_READY_FOR_AG_DIAGNOSTIC_OWNER_GUARD', 'run_id': plan['run_id'],
             'original_plan_sha256': digest(ORIGINAL / 'PLAN.json'),
             'original_ready_sha256': digest(ORIGINAL / 'READY.json'),
             'artifact_pins': {name: digest(ROOT / name) for name in sorted(set(names))},
             'scope': 'wrapper-only owner preflight and preadmission error routing',
             'provider_calls_during_preparation': 0, 'new_allowance': False, 'owner_reset': False}
    write_once(OUT / 'READY.json', ready)
    print(json.dumps({'status': ready['status'], 'provider_calls': 0, 'artifact_count': len(ready['artifact_pins'])}))


if __name__ == '__main__':
    main()
