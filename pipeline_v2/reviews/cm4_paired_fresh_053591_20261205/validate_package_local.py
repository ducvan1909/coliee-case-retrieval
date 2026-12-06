"""Local acceptance/seal for one fresh AG package. No provider or deploy calls."""
from pathlib import Path
import json
import re
import socket
import subprocess
import sys
from time import perf_counter
from unittest.mock import patch

from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from . import package

OUT, ROOT = package.OUT, package.ROOT


def main():
    plan = package.inspect(OUT, ROOT)
    assert load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env').snapshot() == plan['configuration']
    native = read_json(OUT / 'ACTUAL_NATIVE_PREFLIGHT.json')
    assert native['status'] == 'PASS_ACTUAL_CONFIGURED_V3_NATIVE_WORKER_PREPARE'
    assert native['manifest_sha256'] == plan['manifest']['sha256'] and native['provider_calls'] == 0
    manifest = read_json(ROOT / plan['manifest']['path'])
    assert native['source_code'] == manifest['code']
    assert native['attestation']['engine_policy'] == 'paired_source_v1'
    assert native['attestation']['writer_policy'] == 'writer_source_v1'
    local = read_json(ROOT / plan['local_spec']['path'])
    for key, expected in [('cycle_limit', 3), ('no_progress_limit', 6), ('loop_guard_mode', 'warn')]:
        assert local['options'].get(key, expected) == expected
    assert local['runtime_profile']['shortlist']['review_hit_limit'] == 10
    assert local['runtime_profile']['shortlist']['rerank_pool_limit'] == 50
    assert local['runtime_profile']['retrieval_policy'] == 'retrieval_query_plus_attributed_source_v3'
    assert [local['options'][key] for key in ('survey_pack_mode', 'survey_boundary_policy')] == ['multi_span_v1', 'sentence_v1']
    review = read_json(OUT / 'INDEPENDENT_REVIEW.json')
    for name, pin in review['approved_source_pins'].items():
        assert digest(OUT / name) == pin, 'Source changed after independent review: ' + name
        assert plan['source_pins'][(OUT / name).relative_to(ROOT).as_posix()] == pin
    assert not (OUT / 'execution').exists(), 'Local checks must not admit/submit the new run'
    with patch.object(package.base, 'client', side_effect=AssertionError('No Modal RPC')), \
         patch.object(socket.socket, 'connect', side_effect=AssertionError('No network')):
        dry = package.start(OUT, ROOT, dry_run=True)
    assert dry['network_requests'] == dry['provider_calls'] == dry['deploy_calls'] == 0
    write_once(OUT / 'DRY_RUN.json', dry)
    command = [sys.executable, '-B', '-m', 'unittest',
        'pipeline_v2.tests.test_paired_fresh_handoff',
        'pipeline_v2.tests.test_configured_operator',
        'pipeline_v2.tests.test_configured_cloud_gate', '-q']
    started = perf_counter()
    log = OUT / 'FINAL_TESTS.log'
    with log.open('x', encoding='utf-8') as stream:
        result = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    output = log.read_text(encoding='utf-8')
    assert result.returncode == 0, 'Keep failed tests log; do not seal READY'
    count = int(re.search(r'Ran (\d+) tests? in ', output)[1])
    assert re.search(r'^OK(?:\s|$)', output, re.M)
    for doc in ('REPORT.md', 'AG_RUN.md'):
        for link in re.findall(r'\[[^\]]+\]\(([^)]+)\)', (OUT / doc).read_text(encoding='utf-8')):
            if link in ('READY.json', 'VALIDATION.json'):
                continue
            assert (OUT / link).resolve().exists(), 'Missing document link: ' + link
    files = ['PREPARATION.json', 'ACTUAL_NATIVE_PREFLIGHT.json', 'INDEPENDENT_REVIEW.json',
             'REPORT.md', 'AG_RUN.md', 'DRY_RUN.json', 'FINAL_TESTS.log',
             'validate_worker_local.py', 'validate_package_local.py']
    pins = {**plan['source_pins'], **plan['proof_pins']}
    for item in [plan['manifest'], plan['base_manifest'], plan['deployment_snapshot'], *plan['upload_items']]:
        pins[item['path']] = item['sha256']
    for name in files:
        pins[(OUT / name).relative_to(ROOT).as_posix()] = digest(OUT / name)
    validation = {'status': 'PASS_LOCAL_FRESH_AG_HANDOFF', 'run_id': package.RUN, 'query_case': package.QUERY,
        'manifest_sha256': plan['manifest']['sha256'], 'configured_version': package.CONFIGURED,
        'source_code': manifest['code'], 'artifact_pins': pins,
        'tests': {'command': command, 'exit_code': result.returncode, 'tests_run': count,
                  'elapsed_seconds': perf_counter() - started, 'log': 'FINAL_TESTS.log'},
        'actual_native_worker_prepare': True, 'prepared_input_tokens': native['attestation']['prepared_tokens'],
        'provider_calls': 0, 'network_requests': 0, 'deploy_calls': 0,
        'fresh_before_survey': True, 'historical_state_imported': False,
        'archive_reuse': plan['archive_reuse'], 'upload_bytes': plan['upload_bytes'],
        'budgets': plan['budgets'], 'monitor_policy': plan['monitor_policy'],
        'runtime_auto_candidate_transition': False,
        'independent_review_hashes_match_preparation': True,
        'remote_owner_checked_by_Codex': False, 'remote_owner_must_be_idle_before_execute': True,
        'unknown_children_possible_after_cancel': True,
        'live_monitoring_latency_and_coverage_tested': False,
        'legal_quality_claim': False}
    write_once(OUT / 'VALIDATION.json', validation)
    pins[(OUT / 'VALIDATION.json').relative_to(ROOT).as_posix()] = digest(OUT / 'VALIDATION.json')
    ready = {'status': 'LOCAL_READY_FOR_AG_PAIRED_FRESH_CASE', 'run_id': package.RUN,
        'query_case': package.QUERY, 'configured_version': package.CONFIGURED,
        'manifest_sha256': plan['manifest']['sha256'], 'artifact_pins': pins,
        'actual_native_worker_prepare': True, 'provider_calls_by_Codex': 0, 'deploy_calls_by_Codex': 0,
        'AG_scope': 'one fresh query case; CPU deploy only; submit once; full logs and bounded loop supervision',
        'owner_release_authorized_by_this_package': False,
        'automatic_candidate_transition': False, 'quality_upgrade_claim': False}
    write_once(OUT / 'READY.json', ready)
    print(json.dumps({'status': ready['status'], 'run_id': package.RUN, 'tests_run': count,
                      'pins': len(pins), 'provider_calls': 0, 'upload_bytes': plan['upload_bytes']}))


if __name__ == '__main__':
    main()
