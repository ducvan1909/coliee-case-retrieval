"""Bind completed local checks and fresh preflight; never call a provider."""
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_citation_p2 import live
from .finalize_preflight import ROOT, OUT, RUN, read, save, verify_history


def main():
    suite = read(OUT / 'local_validation.json')
    token = read(OUT / 'token_preflight.json')
    assert suite['passed'] and suite['tests'] == 128
    assert not suite['errors'] and not suite['failures'] and not suite['skipped']
    assert suite['code_binding_stable'] and suite['code_binding'] == live.binding()
    plan, _ = live.load_prepared(RUN)
    assert plan['code_binding'] == suite['code_binding']
    previous = read(ROOT / 'cache/cm4-citation-p2-native-small-20261126/plan.json')['code_binding']
    def changes(old, new, prefix=''):
        if isinstance(old, dict) and isinstance(new, dict):
            return [item for key in old.keys() | new.keys()
                    for item in changes(old.get(key), new.get(key), prefix + '/' + key)]
        return [] if old == new else [prefix]
    changed_binding_paths = sorted(changes(previous, plan['code_binding']))
    expected = sorted('/native/native_cm4/pipeline_v2/experiments/context_manager_v2/' + name
                      for name in ('engine.py', 'prompt_profiles.py', 'passage_review.py', 'citation_navigation.py'))
    assert changed_binding_paths == expected
    inspection = live.inspect(RUN)
    assert inspection['provider_requests'] == 0 and not inspection['in_flight']
    assert not inspection['pending_action'] and not inspection['active_action']
    assert token['input_max'] <= 8500 and token['final_output_sample_max'] <= 1024
    assert token['phase_payloads'] == 60 and token['final_payloads'] == 14
    restart_log = OUT / 'restart_test_alias_map.log'
    raw_log = restart_log.read_bytes()
    text = raw_log.decode('utf-8')
    assert 'Ran 1 test in 99.244s' in text and text.rstrip().endswith('OK')
    assert 'test_literal_read_survives_restart' not in (OUT / 'local_tests.log').read_text(encoding='utf-8')
    save('restart_validation.json', {
        'tests': 1, 'passed': True, 'errors': 0, 'failures': 0, 'seconds': 99.244,
        'included_in_128_suite': False, 'log': restart_log.name,
        'log_sha256': sha256(raw_log).hexdigest(), 'new_provider_calls': 0,
        'checks': ['pending requested span before receipt', 'preview does not mark canonical ref delivered',
                   'restart preserves target/draft', 'receipt transitions to received',
                   'reading creates no citation edge']})
    history_count = verify_history()
    reviewer = read(OUT / 'independent_review.json')
    reviewer['final_restart_gate'] = 'PASS_1_separate_test_receipt_cross_checked'
    reviewer['final_receipts_cross_checked'] = True
    save('independent_review.json', reviewer)
    paths = [ROOT / 'pipeline_v2/experiments/context_manager_v2' / name
             for name in ('prompt_profiles.py', 'passage_review.py', 'citation_navigation.py', 'engine.py')]
    paths.append(ROOT / 'pipeline_v2/experiments/cm4_citation_p2/tests/test_phase_evidence.py')
    save('final_acceptance.json', {
        'status': 'READY_FOR_AG_NOT_SEMANTIC_ACCEPTED', 'suite_passed': 128,
        'separate_restart_passed': 1, 'distinct_local_checks': 129,
        'independent_regressions_passed_not_added_to_total': 36,
        'code_binding_matches_tests_and_prepared': True,
        'changed_binding_paths_since_P2': changed_binding_paths,
        'other_native_host_evidence_modules_unchanged': True,
        'source_hashes': {str(p.relative_to(ROOT)): sha256(p.read_bytes()).hexdigest() for p in paths},
        'token_payloads': 60, 'token_input_range': [token['input_min'], token['input_max']],
        'final_payloads': 14, 'output_sample_max': token['final_output_sample_max'],
        'inspection': inspection, 'historical_namespaces_byte_unchanged': history_count,
        'new_provider_calls': 0, 'actual_model_and_remote_decoder': 'AG_required',
        'semantic_acceptance': 'not_established', 'full_290': 'held'})
    print(json.dumps({'status': 'PASS', 'distinct_local_checks': 129,
                      'provider_requests': inspection['provider_requests'],
                      'historical_namespaces_unchanged': history_count}))


if __name__ == '__main__': main()
