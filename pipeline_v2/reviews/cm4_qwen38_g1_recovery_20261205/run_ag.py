"""Five-probe G1 successor; AG executes, --dry-run performs no RPC."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path

from jsonschema import ValidationError
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime import controller_smoke as smoke
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
OLD = ROOT / 'pipeline_v2/reviews/cm4_qwen38_g1_20261205'


def verify_predecessor(proof, root=ROOT):
    for name, pin in proof['artifact_pins'].items():
        if digest(root / name) != pin:
            raise RuntimeError('Predecessor artifact changed: ' + name)
    plan = read_json(root / OLD.relative_to(ROOT) / 'G1_PLAN.json')
    if fingerprint(plan) != proof['predecessor_plan_sha256']:
        raise RuntimeError('Predecessor plan differs')
    journal = root / 'cache/cm4-g1-executions' / plan['run_id']
    current_names = {p.relative_to(root).as_posix() for p in journal.rglob('*') if p.is_file()}
    frozen_names = {name for name in proof['artifact_pins']
                    if name.startswith(journal.relative_to(root).as_posix() + '/')}
    if current_names != frozen_names or smoke.summarize(plan, journal) != proof['summary']:
        raise RuntimeError('Predecessor journal changed; do not reset or replay it')
    seen = set()
    for row in proof['summary']['rows']:
        folder = journal / 'effects' / row['id']
        if row['status'] == 'not_started':
            if folder.exists() and any(folder.iterdir()):
                raise RuntimeError('Unstarted predecessor effect contains artifacts')
            continue
        admission = read_json(folder / 'admission.json')
        submission = read_json(folder / 'submission.json')
        receipt = read_json(folder / 'receipt.json')
        raw = read_json(folder / 'raw.json')
        kind = row['kind']
        probe = next((p for p in plan['probes'] if p['id'] == row['id']), None)
        args = [] if kind == 'inspect_runtime' else [probe['rendered_prompt'], probe['schema'], probe['max_output_tokens']]
        expected = {'plan_sha256': fingerprint(plan),
                    'request_id': fingerprint([smoke.VERSION, fingerprint(plan), row['id'], kind, args]),
                    'effect_id': row['id'], 'kind': kind, 'args': args,
                    'function_id': plan['configuration']['target']['function_ids']['controller']}
        if any(admission.get(k) != v for k, v in expected.items()):
            raise RuntimeError('Predecessor effect request differs')
        if (submission['request_id'] != admission['request_id'] or
                receipt['request_id'] != admission['request_id'] or
                receipt['call_id'] != submission['call_id'] or
                receipt['raw_sha256'] != fingerprint(raw) or submission['call_id'] in seen):
            raise RuntimeError('Predecessor receipt/call binding differs')
        seen.add(submission['call_id'])
        if row['status'] == 'invalid' and row['id'] != 'identity-cites-other':
            raise RuntimeError('Unexpected invalid predecessor effect')
        try:
            if kind == 'inspect_runtime':
                smoke.validate_runtime(plan, raw)
            else:
                smoke.validate_generation(plan, probe, raw)
        except ValidationError:
            if row['status'] != 'invalid':
                raise
        else:
            if row['status'] != 'success':
                raise RuntimeError('Predecessor invalid output no longer reproduces')
    # These passed checks were after-run local checks in the AG report.
    from pipeline_v2.experiments.context_manager_v2.source_gate import validate_query_budget
    query = json.loads(read_json(journal / 'effects/retrieval-query/raw.json')['text'])['retrieval_query']
    validate_query_budget(query)
    if len(query.split()) < 2:
        raise RuntimeError('Predecessor query postcheck failed')
    escaped = json.loads(read_json(journal / 'effects/json-string-escaping/raw.json')['text'])
    if escaped != {'retrieval_query': 'Décary: "notice"\nA fair opportunity to answer.'}:
        raise RuntimeError('Predecessor string postcheck failed')
    return plan, journal


def verify_remote_predecessor(plan, journal, owners):
    admission = read_json(journal / 'admission.json')
    grant = {**admission, 'max_generation_calls': plan['max_generation_calls'], 'max_runtime_calls': 1,
             'configuration_sha256': fingerprint(plan['configuration']), 'allowance_reset': False}
    prefix = smoke.FENCE_PREFIX + plan['run_id']
    if owners.get(prefix) != grant:
        raise RuntimeError('Predecessor remote grant differs; never recreate it')
    if owners.get('global-cpu-owner') is not None:
        raise RuntimeError('CPU owner active; do not overlap G1')
    for row in smoke.summarize(plan, journal)['rows']:
        expected = (smoke._effect_fence(plan, read_json(journal / 'effects' / row['id'] / 'admission.json'))
                    if row['admitted'] else None)
        if owners.get(prefix + ':effect:' + row['id']) != expected:
            raise RuntimeError('Predecessor effect fence differs: ' + row['id'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args(argv)
    ready = read_json(OUT / 'READY.json')
    if ready.get('status') != 'LOCAL_READY_FOR_AG_G1_SUCCESSOR':
        raise RuntimeError('Successor not locally accepted')
    for name, pin in ready['artifact_pins'].items():
        if digest(ROOT / name) != pin:
            raise RuntimeError('Successor artifact changed: ' + name)
    proof = read_json(OUT / 'PREDECESSOR.json')
    plan = read_json(OUT / 'G1_PLAN.json')
    cfg = load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env')
    actual, expected = cfg.snapshot(), deepcopy(plan['configuration'])
    for snapshot in (actual, expected):
        snapshot['target'].pop('function_ids')
    if actual != expected:
        raise RuntimeError('Local configuration differs from the pinned deployment')
    child = cfg.environment(os.environ)
    if child.get('MODAL_PROFILE') != plan['profile']:
        raise RuntimeError('Select the sealed SDK profile')
    for key in ('MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET'):
        if key not in child:
            os.environ.pop(key, None)
    for key in ('MODAL_PROFILE', 'MODAL_ENVIRONMENT'):
        os.environ[key] = child[key]
    # The transport imports Modal: establish auth before any validation imports it.
    old_plan, old_journal = verify_predecessor(proof)
    smoke.validate_plan(plan, ROOT)
    directory = ROOT / 'cache/cm4-g1-executions' / plan['run_id']
    print(json.dumps({'mode': 'DRY_RUN' if args.dry_run else 'G1_SUCCESSOR_ONLY',
                      'run_id': plan['run_id'], 'budget': read_json(OUT / 'COST_BUDGET.json'),
                      'journal': str(directory)}), flush=True)
    if args.dry_run:
        return
    try:
        owners = smoke._default_owners(plan)
        verify_remote_predecessor(old_plan, old_journal, owners)
        def methods(p):
            # Recheck the immutable local prefix and fences after successor grant,
            # immediately before the runner can spawn its first new effect.
            verify_predecessor(proof)
            verify_remote_predecessor(old_plan, old_journal, owners)
            return smoke._default_methods(p)
        result = smoke.run(plan, directory, owners=owners, method_factory=methods, root=ROOT)
        if result['status'] != 'PASS_G1_PROTOCOL':
            raise RuntimeError('Successor incomplete; preserve journal')
        verify_predecessor(proof)
        verify_remote_predecessor(old_plan, old_journal, owners)
        prior = proof['summary']
        accepted = {'status': 'PASS_G1_PROTOCOL_WITH_PRESERVED_PREFIX',
                    'predecessor_run_id': old_plan['run_id'], 'successor_run_id': plan['run_id'],
                    'predecessor_plan_sha256': fingerprint(old_plan), 'successor_plan_sha256': fingerprint(plan),
                    'reused_passed_probes': 7, 'new_passed_probes': 5, 'protocol_probes_covered': 12,
                    'historical_invalid_calls': 1, 'E1_E2_authorized': False, 'model_quality_claim': False,
                    'case_decisions_committed': 0, 'cumulative_runtime_calls': 2,
                    'historical_cost_floor': {k: prior[k] for k in ('known_input_tokens', 'known_output_tokens', 'known_provider_seconds')},
                    'successor': result,
                    'cumulative_known_cost_floor': {k: prior[k] + result[k] for k in
                        ('known_input_tokens', 'known_output_tokens', 'known_provider_seconds')},
                    'gpu_billed_seconds': None, 'allocated_idle_seconds': None, 'money_cost': None}
        accepted_path = directory / 'G1_ACCEPTED.json'
        if accepted_path.exists():
            if read_json(accepted_path) != accepted:
                raise RuntimeError('Existing successor acceptance differs')
        else:
            write_once(accepted_path, accepted)
        print(json.dumps(accepted), flush=True)
    except BaseException as exc:
        diagnostic = (directory if (directory / 'admission.json').exists() else
                      ROOT / 'cache/cm4-g1-preflight-errors' / plan['run_id'])
        diagnostic.mkdir(parents=True, exist_ok=True)
        index = len(list(diagnostic.glob('AG-error-*.json'))) + 1
        write_once(diagnostic / f'AG-error-{index:04d}.json', {
            'error_type': type(exc).__name__, 'message': str(exc),
            'resend_authorized': False, 'E1_E2_authorized': False})
        raise


if __name__ == '__main__':
    main()
