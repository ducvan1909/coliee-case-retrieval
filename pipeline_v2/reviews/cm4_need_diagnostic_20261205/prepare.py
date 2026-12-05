"""Freeze the diagnostic using the current configuration and verified deployment IDs."""
from copy import deepcopy
from pathlib import Path
import json

from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_need_diagnostic import core

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
RUN_ID = 'needdiag-qwen38-053591-20261205-01'


def main():
    cfg = load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env').snapshot()
    prior_path = ROOT / 'pipeline_v2/reviews/cm4_qwen38_g1_20261205/G1_PLAN.json'
    prior = read_json(prior_path)
    expected = deepcopy(prior['configuration'])
    current_without_ids, expected_without_ids = deepcopy(cfg), deepcopy(expected)
    current_without_ids['target'].pop('function_ids')
    expected_without_ids['target'].pop('function_ids')
    if current_without_ids != expected_without_ids:
        raise RuntimeError('Current configuration differs from verified Qwen3.8 deployment; do not silently retarget')
    if cfg['models']['controller']['model'] != 'Qwen/Qwen3.8-27B-FP8':
        raise RuntimeError('Qwen3.8 required')
    if digest(ROOT / 'pipeline_v2/deployments/configured_controller/app.py') != prior['controller_source_sha256']:
        raise RuntimeError('Deployed controller source pin differs')
    cfg['target']['function_ids'] = expected['target']['function_ids']
    write_once(OUT / 'CONFIGURATION.json', cfg)
    write_once(OUT / 'CONFIGURATION_ORIGIN.json', {
        'deployment_plan': prior_path.relative_to(ROOT).as_posix(),
        'deployment_plan_sha256': digest(prior_path),
        'current_configuration_matches_except_unbound_function_ids': True,
        'runtime_live_verification': 'AG must inspect exact runtime before generation',
        'provider_calls_during_preparation': 0})
    packets = read_json(OUT / 'packets.json')
    plan = core.prepare(ROOT, packets, cfg, RUN_ID, OUT, repeats=2)
    print(json.dumps({'status': 'LOCAL_PREPARED', 'run_id': RUN_ID,
                      'plan_sha256': digest(OUT / 'PLAN.json'),
                      'controller_calls_max': len(plan['effects']), 'provider_calls': 0}))


if __name__ == '__main__':
    main()
