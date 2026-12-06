"""Seal retirement locally; never create remote grants or call providers."""
from pathlib import Path
import json
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from .retirement import validate_evidence

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    evidence = validate_evidence(read_json(OUT / 'EVIDENCE.json'), ROOT)
    names = {p.relative_to(ROOT).as_posix() for p in OUT.rglob('*') if p.is_file()
             and p.name != 'READY.json' and '__pycache__' not in p.parts}
    names.update(evidence['local_artifact_pins'])
    guard = ROOT / 'pipeline_v2/reviews/cm4_need_diagnostic_guard_20261205/READY.json'
    names.add(guard.relative_to(ROOT).as_posix())
    names.update(read_json(guard)['artifact_pins'])
    names.update(['pipeline_v2/deployments/modal_cm4_runtime/configured_service.py',
                  'pipeline_v2/deployments/modal_cm4_runtime/configured_preprovider_recovery.py',
                  'pipeline_v2/experiments/cm4_modal_runtime/worker_restart.py'])
    ready = {'status': 'LOCAL_READY_FOR_AG_FULLCASE_RETIREMENT', 'run_id': evidence['run_id'],
             'artifact_pins': {n:digest(ROOT / n) for n in sorted(names)}, 'new_inference_calls': 0,
             'resume_authorized': False, 'scope': 'administrative INTERRUPTED archive, native markers, exact owner release'}
    write_once(OUT / 'READY.json', ready)
    print(json.dumps({'status': ready['status'], 'pins': len(names), 'provider_calls': 0}))


if __name__ == '__main__':
    main()
