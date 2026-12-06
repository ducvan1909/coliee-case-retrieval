"""Seal local acceptance after final tests; never prepares provider execution."""
from hashlib import sha256
import json
from pathlib import Path
import re

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    results = []
    artifacts = ['REPORT.md', 'SURVEY_PREFIX_VALIDATION.json', 'REVIEW_WIRE_REPLAY_FINAL.json',
                 'TOKEN_FEEDBACK_FINAL.json', 'ACTUAL_WORKER_0294375b1f36.json',
                 'TEST_CONFIGURED_COMBINED_INITIAL.log']
    for suite in ('cm4', 'configured', 'runtime'):
        name = 'TEST_' + suite.upper() + '_FINAL.log'
        log = (OUT / name).read_text(encoding='utf-8')
        count = int(re.search(r'Ran (\d+) tests? in ', log)[1])
        assert not re.search(r'^FAILED', log, re.M), name
        assert re.search(r'^OK(?:\s|$)', log, re.M), name
        skipped = re.search(r'^OK \(skipped=(\d+)\)', log, re.M)
        results.append({'suite': suite, 'tests_run': count,
                        'skipped': int(skipped[1]) if skipped else 0, 'status': 'PASS', 'log': name})
        artifacts.append(name)
    worker = read_json(OUT / 'ACTUAL_WORKER_0294375b1f36.json')
    current = {name: digest(ROOT / name) for name in sorted(source_closure(ROOT))}
    assert current == worker['source_code'], 'Production source changed after actual worker preparation'
    assert worker['provider_calls'] == 0 and worker['spec_version'] == 'cm4-configured-fresh-v3'
    assert worker['result']['prepared_input_tokens'] == 5462
    assert 'pipeline_v2/experiments/context_manager_v2/evidence_continuity.py' in current
    replay = read_json(OUT / 'REVIEW_WIRE_REPLAY_FINAL.json')
    token = read_json(OUT / 'TOKEN_FEEDBACK_FINAL.json')
    survey = read_json(OUT / 'SURVEY_PREFIX_VALIDATION.json')
    assert token['source_replay_sha256'] == digest(OUT / 'REVIEW_WIRE_REPLAY_FINAL.json')
    assert replay['new_model_calls'] == survey['provider_calls'] == token['provider_calls'] == 0
    for row in replay['results']:
        if row['policy'] == 'paired_source_v1':
            assert row['fits_8500'] and row['query_subject_visible'] and row['candidate_opening_visible']
    for link in re.findall(r'\[[^\]]+\]\(([^)]+)\)', (OUT / 'REPORT.md').read_text(encoding='utf-8')):
        if link == 'VALIDATION.json':
            continue  # This file is created only after every other check passes.
        assert (OUT / link).resolve().exists(), 'Missing report link: ' + link
    test_sources = [
        'pipeline_v2/experiments/context_manager_v2/tests/test_evidence_continuity.py',
        'pipeline_v2/tests/test_evidence_continuity_configured.py',
        'pipeline_v2/tests/test_shared_context_configured.py',
        'pipeline_v2/tests/test_configured_operator.py']
    docs = ['pipeline_v2/docs/CM4_AG_MONITORING.md', 'pipeline_v2/docs/CM4_AG_RUNBOOK.md',
            'pipeline_v2/configuration/README.md', 'pipeline_v2/docs/PROGRESS.md', 'CODEX_HANDOFF.md']
    scripts = [path.name for path in OUT.glob('*.py')]
    artifacts.extend(scripts)
    value = {'status': 'PASS_LOCAL_IMPLEMENTATION', 'date_local': '2026-12-05',
        'implemented_parts': [1, 2, 3, 4, 6], 'excluded_parts': [5],
        'tests': results, 'tests_run_total': sum(row['tests_run'] for row in results),
        'tests_skipped_total': sum(row['skipped'] for row in results),
        'provider_calls': 0, 'deployment_performed': False, 'inference_performed': False,
        'execution_package_prepared': False, 'legal_quality_claim': False,
        'configured_version': worker['spec_version'], 'loop_guard_mode': 'warn',
        'automatic_candidate_transition_added': False, 'model_output_fields_added': 0,
        'source_code_matches_actual_worker': True, 'source_code': current,
        'test_and_document_pins': {name: digest(ROOT / name) for name in test_sources + docs},
        'artifacts': {name: digest(OUT / name) for name in sorted(set(artifacts))},
        'review_replay': [{key: row[key] for key in ('request_ordinal', 'policy', 'input_tokens',
            'query_subject_visible', 'candidate_opening_visible')} for row in replay['results']],
        'retained_failed_attempts': {'combined_suite': 'TEST_CONFIGURED_COMBINED_INITIAL.log',
            'result': '117 tests, 1 snapshot-mock error in shared process; groups pass in separate processes',
            'production_change_for_fixture_error': False},
        'independent_final_review_completed': False,
        'limitations': ['No paid trajectory or semantic/F1 comparison',
                       'Tester hit usage limit; Main completed final verification',
                       'No git diff verification: checkout reports operation must be run in a work tree']}
    write_once(OUT / 'VALIDATION.json', value)
    print(json.dumps({key: value[key] for key in ('status', 'tests_run_total', 'tests_skipped_total',
                     'provider_calls', 'source_code_matches_actual_worker')}))


if __name__ == '__main__':
    main()
