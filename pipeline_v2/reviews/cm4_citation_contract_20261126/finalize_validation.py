"""Verify existing local receipts and prepared namespaces; never send requests."""
from hashlib import sha256
import difflib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    from pipeline_v2.agent_harness.ledger import Ledger, RunState
    from pipeline_v2.experiments.context_manager_v2.engine import code_binding
    from pipeline_v2.experiments.cm4_citation_probe.core import load_prepared, summarize
    from pipeline_v2.experiments.cm4_review_replay.live import load_prepared as load_review

    groups = []
    for log, count in (('unit_final.log', 91), ('additional_regression.log', 36),
                       ('prompt_source_regression.log', 14), ('native_integration.log', 4)):
        text = (OUT / log).read_text(encoding='utf-8')
        assert re.search(rf'^Ran {count} tests in ', text, re.M), log
        assert text.rstrip().endswith('OK'), log
        groups.append({'log': log, 'tests': count, 'status': 'PASS',
                       'sha256': sha256((OUT / log).read_bytes()).hexdigest()})
    for receipt in ('unit_final.json', 'native_integration.json'):
        assert read(OUT / receipt)['exit_code'] == 0, receipt

    original = read(OUT / 'implementation_binding.json')
    current = ROOT / 'pipeline_v2/experiments/context_manager_v2'
    assert all(sha256((current / name).read_bytes()).hexdigest() == value
               for name, value in original.items()), 'Runtime changed after test binding'
    save('final_code_binding.json', code_binding())
    baseline = OUT / 'baseline_source'
    runtime = ROOT / 'pipeline_v2/experiments'
    pairs = [(p, runtime / p.relative_to(baseline)) for p in baseline.rglob('*.py')]
    pairs.append((None, runtime / 'context_manager_v2/citation_contract.py'))
    patch, changed, seen = [], [], set()
    for before, after in pairs:
        if not after.is_file() or after in seen:
            continue
        seen.add(after)
        old = before.read_text(encoding='utf-8').splitlines(True) if before else []
        new = after.read_text(encoding='utf-8').splitlines(True)
        delta = list(difflib.unified_diff(old, new, fromfile=str(before) if before else '/dev/null',
                                        tofile=str(after)))
        if delta:
            patch.extend(delta)
            changed.append({'file': str(after.relative_to(ROOT)),
                'added': sum(x.startswith('+') and not x.startswith('+++') for x in delta),
                'removed': sum(x.startswith('-') and not x.startswith('---') for x in delta)})
    (OUT / 'implementation.patch').write_text(''.join(patch), encoding='utf-8')
    save('changed_files.json', changed)

    probe_dir = ROOT / 'cache/cm4-citation-p0-preflight-20261126'
    plan = load_prepared(probe_dir)
    probe = summarize(probe_dir)
    assert plan['completed_decisions'] == 37 and len(plan['jobs']) == 74
    assert probe['finished_attempts'] == 0 and not probe['unresolved_admissions']
    assert not list(probe_dir.glob('requests/*/admission.json'))
    counts = read(probe_dir / 'preflight.json')
    review_dir = ROOT / 'cache/cm4-citation-review-021095-preflight-20261126'
    review_plan, _ = load_review(review_dir)
    state = RunState(Ledger(review_dir / 'session').read())
    assert state.usage()['requests'] == 0
    assert review_plan['decision_contract'] == 'citation_v1'
    review_preview = read(review_dir / 'preview.json')
    save('prepared_validation.json', {
        'status': 'PASS', 'new_provider_calls': 0,
        'probe': {'run_dir': str(probe_dir.relative_to(ROOT)), 'completed_decisions': 37,
                  'initial_submissions': 74, 'admissions': 0,
                  'input_min': counts['input_min'], 'input_max': counts['input_max'],
                  'sample_output_max': max(r['sample_output_tokens'] for r in counts['sample_output_counts']),
                  'plan_sha256': sha256((probe_dir / 'plan.json').read_bytes()).hexdigest()},
        'native': {'run_dir': str(review_dir.relative_to(ROOT)), 'provider_requests': 0,
                   'input_tokens': review_preview['input_tokens'],
                   **{k: review_plan[k] for k in ('decision_contract', 'imported_permits',
                       'imported_pairs', 'imported_unique_cases', 'imported_passage_hits')},
                   'plan_sha256': sha256((review_dir / 'plan.json').read_bytes()).hexdigest()},
        'checks': 'Plan/code/request/source hashes and historical payload/admission/manifest pins verified locally.',
        'deployment_metadata': 'not_verified; AG must check active profile before send'})

    replay = read(OUT / 'full_event_differential.json')
    assert replay['status'] == 'PASS' and replay['events'] == 3451
    assert replay['native_guard_observations'] == 832
    diagnostic = ROOT / 'pipeline_v2/reviews/cm4_decision_diagnostic_20261126/index.json'
    assert sha256(diagnostic.read_bytes()).hexdigest() == '2461f5064582985451cc9bf5e6971fe4c702d673c08c1f5ffd4d53a6adf2eb37'
    save('review_status.json', {'implementation_delegated': True, 'independent_tester_delegated': True,
        'independent_final_review': 'not_completed_model_usage_limit',
        'completion': 'Main completed remaining code review, tests and documentation; no model substitution.'})
    save('validation.json', {'status': 'LOCAL_PASS_ACTUAL_MODEL_PENDING', 'tests': sum(g['tests'] for g in groups),
        'failures': 0, 'errors': 0, 'skipped': 0, 'groups': groups,
        'runtime_binding_stable': True, 'legacy_replay_events': 3451, 'legacy_guard_outcomes': 832,
        'original_diagnostic_index_unchanged': True,
        'new_provider_calls': 0, 'remote_decoder_compile': 'not_run', 'send_parity': 'not_run',
        'semantic_acceptance': 'not_run', 'multi_query_comparison': 'not_run',
        'independent_final_review': 'not_completed_model_usage_limit',
        'scope': 'Local scripted protocol/replay/preflight; no quality or F1 claim.'})
    print('PASS: 145 tests, 3451 replay events, prepared seals, zero provider calls')


if __name__ == '__main__':
    main()
