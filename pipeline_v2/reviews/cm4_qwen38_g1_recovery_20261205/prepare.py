"""Seal a five-probe G1 successor locally; never modify the failed run."""
from copy import deepcopy
from pathlib import Path
import json

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import controller_smoke as smoke
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_modal_runtime.schema_probe import only_action

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
OLD = ROOT / 'pipeline_v2/reviews/cm4_qwen38_g1_20261205'
IDS = ('identity-cites-B', 'identity-cites-other', 'identity-unresolved', 'direct-cites-other', 'direct-unresolved')


def main():
    old_plan = read_json(OLD / 'G1_PLAN.json')
    journal = ROOT / 'cache/cm4-g1-executions' / old_plan['run_id']
    smoke.validate_plan(old_plan, ROOT)
    prior = smoke.summarize(old_plan, journal)
    if (prior['generation_success'], prior['invalid_calls'], prior['unknown_calls'],
            prior['generation_admissions']) != (8, 1, 0, 9):
        raise RuntimeError('Expected the verified failed G1 prefix; no replacement of unknown calls')
    pins = {p.relative_to(ROOT).as_posix(): digest(p)
            for p in sorted(journal.rglob('*')) if p.is_file()}
    pins.update({p.relative_to(ROOT).as_posix(): digest(p)
                 for p in sorted(OLD.rglob('*')) if p.is_file()})
    proof = {'predecessor_run_id': old_plan['run_id'],
             'predecessor_plan_sha256': fingerprint(old_plan),
             'artifact_pins': pins, 'summary': prior,
             'scope': list(IDS), 'allowance_reset': False,
             'reuse_successful_generation_calls': 7,
             'passed_probe_recheck_calls': 1, 'failed_probe_replacement_calls': 1,
             'previously_unstarted_calls': 3}
    plan = deepcopy(old_plan)
    plan['run_id'] = 'g1-qwen38-ducvan122006-20261205-02'
    plan['probes'] = []
    provenance = []
    for original in old_plan['probes']:
        if original['id'] not in IDS:
            continue
        probe = deepcopy(original)
        relation = probe['id'].split('-', 1)[1].replace('-', '_')
        probe['schema'] = only_action(original['schema'], 'conclude_candidate', relation)
        plan['probes'].append(probe)
        provenance.append({'id': probe['id'], 'prior_schema_sha256': fingerprint(original['schema']),
                           'schema_sha256': fingerprint(probe['schema']),
                           'rendered_prompt_sha256': fingerprint(probe['rendered_prompt']),
                           'prompt_and_input_tokens_unchanged': True,
                           'source': 'immutable predecessor probe; only decoder branch constraints repaired',
                           'semantic_claim': False})
    plan['max_generation_calls'] = len(plan['probes'])
    if tuple(p['id'] for p in plan['probes']) != IDS:
        raise RuntimeError('Unexpected successor scope')
    smoke.validate_plan(plan, ROOT)
    budget = {'max_runtime_inspection_calls': 1, 'max_generation_calls': 5,
              'max_generation_input_tokens': sum(p['expected_input_tokens'] for p in plan['probes']),
              'max_generation_output_tokens': sum(p['max_output_tokens'] for p in plan['probes']),
              'max_retries': 0, 'historical_generation_cost_floor': {
                  k: prior[k] for k in ('generation_admissions', 'invalid_calls', 'known_input_tokens',
                                        'known_output_tokens', 'known_provider_seconds')},
              'historical_runtime_calls': 1, 'cumulative_max_runtime_calls': 2,
              'cumulative_max_generation_calls': 14, 'case_admissions': 0,
              'deploy_calls': 0, 'E1_E2_authorized': False,
              'gpu_billed_seconds': None, 'money_cost': None}
    for name, value in [('PREDECESSOR.json', proof), ('G1_PLAN.json', plan),
                        ('INPUT_MANIFEST.json', {'probes': provenance}), ('COST_BUDGET.json', budget)]:
        write_once(OUT / name, value)
    print(json.dumps({'mode': 'LOCAL_PREPARATION', 'model_calls': 0, **budget}))


if __name__ == '__main__':
    main()
