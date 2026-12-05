"""Verify frozen local evidence and seal the AG handoff; no network calls."""
from hashlib import sha256
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PACKAGE = ROOT / 'cache/cm4-prepared/8f4baea773dfe2c99997fba6-1033aadb6851'


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    validation = read(HERE / 'adoption_validation.json')
    assert validation['status'] == 'PASS'
    for relative, expected in validation['source_hashes'].items():
        assert digest(ROOT / relative) == expected, relative
    complete = read(PACKAGE / 'complete.json')
    for relative, expected in complete['artifacts'].items():
        assert digest(PACKAGE / relative) == expected['sha256'], relative
    plan = read(PACKAGE / 'plan.json')
    assert plan['manifest_sha256'] == '696b5e6b7328ac4480567c2d31747f12fb430e5ef64bc5925fed0705a9f47ae6'
    assert plan['provider_request_caps'] == dict(controller=968, embedding=5, reranker=6)
    assert plan['stage'] == 'paid-run-adopt' and not plan['allowance_reset']
    assert len(plan['upload_items']) == 5 and plan['upload_bytes'] == 26661741
    assert plan['archive_upload_bytes'] == 0
    assert not (PACKAGE / 'execution/admission.json').exists()
    assert not (PACKAGE / 'execution/submission.json').exists()
    gate = read(HERE / 'actual_paid_recovery.json')
    assert gate['status'] == 'PASS_ACTUAL_PAID_RECEIPT_REAL_ENGINE'
    assert gate['new_model_calls'] == 0 and gate['action_executed_once']
    assert gate['remaining_controller_admissions'] == 968
    assert gate['historical_unknown95_preserved'] and gate['delta_restore_verified']
    evidence = {
        'status': 'READY_FOR_AG_PAID_ADOPTION',
        'date_asia_saigon': '2026-12-02',
        'package': str(PACKAGE),
        'control_bundle_id': plan['bundle_id'],
        'control_manifest_sha256': plan['manifest_sha256'],
        'execution_bundle_id': '6920525583f690949cdc44a9',
        'target_run_id': plan['target_run_id'],
        'stage': plan['stage'],
        'source_tip': gate['source_tip'],
        'paid_gpu_call_id': gate['same_call_id'],
        'provider_request_caps': plan['provider_request_caps'],
        'execution_scope_controller_calls_from_baseline95': 1014,
        'upload_files': len(plan['upload_items']),
        'upload_bytes': plan['upload_bytes'],
        'archive_upload_bytes': 0,
        'regression_tests': {'run': validation['tests_run'], 'failures': validation['failures'],
                             'errors': validation['errors'], 'skips': len(validation['skips'])},
        'preflight_evidence': {
            'kind': 'transcription_of_completed_handoff_preflight_tool_stdout',
            'status': 'PASS_REMOTE_PREFLIGHT',
            'run_id': plan['target_run_id'], 'workspace': 'vanmmm400', 'environment': 'main',
            'remote_mutations': 0, 'model_calls': 0,
            'ag_must_recheck_before_deploy': True,
        },
        'verification': {'production_matches_tested_hashes': True,
                         'package_complete_artifact_hashes_match': True},
        'artifact_hashes': {str(p.relative_to(ROOT)): digest(p) for p in (
            PACKAGE / 'plan.json', PACKAGE / 'launch.json', PACKAGE / 'complete.json',
            HERE / 'actual_paid_recovery.json', HERE / 'adoption_validation.json',
            HERE / 'identity_validation.json', HERE / 'AG_RUN_ADOPT.md')},
        'codex_deployed_uploaded_submitted': False,
        'new_provider_calls': 0, 'remote_mutations': 0,
        'remaining_validation': 'AG full cloud continuation and final semantic quality',
    }
    path = HERE / 'READY_FOR_AG_ADOPTION.json'
    if path.exists():
        assert read(path) == evidence, 'Do not overwrite a different ready artifact'
    else:
        path.write_text(json.dumps(evidence, ensure_ascii=False, sort_keys=True, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': evidence['status'], 'bundle_id': plan['bundle_id'],
                      'production_hashes_match': True, 'package_hashes_match': True,
                      'new_provider_calls': 0, 'remote_mutations': 0}, indent=2))


if __name__ == '__main__':
    main()
