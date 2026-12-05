"""Read-only final bundle/lineage validation; no cloud calls or invented gen20 hash."""
from hashlib import sha256
import json
from pathlib import Path
import tarfile

from pipeline_v2.experiments.cm4_modal_runtime import bundle
from pipeline_v2.experiments.cm4_modal_runtime.snapshots import data_binding
from .cli import check, SCOPE

ROOT = Path(__file__).resolve().parents[3]
NEW = ROOT/'cache/cm4-modal-overlay-20261130-full-resume'
OLD = ROOT/'cache/cm4-modal-overlay-20261129-mountfix'
BASE = ROOT/'cache/cm4-modal-bundle-20261129-131326'
RUN = ROOT/'cache/cm4-cloud-full-resume-20261130'
EXPECTED_HASH = '6fbbc6ddbbfff9e3bd23a2ff5fb47849a59e650584176f1d6ad02e57a17250a4'
EXPECTED_DELTA = {
    'pipeline_v2/deployments/modal_cm4_runtime/app.py',
    'pipeline_v2/deployments/modal_cm4_runtime/resume_service.py',
    'pipeline_v2/experiments/cm4_modal_runtime/cache_bridge.py',
    'pipeline_v2/experiments/cm4_modal_runtime/cloud_wave.py',
    'pipeline_v2/experiments/cm4_modal_runtime/native.py',
    'pipeline_v2/experiments/cm4_modal_runtime/resume.py',
    'pipeline_v2/experiments/cm4_modal_runtime/runtime.py',
    'pipeline_v2/experiments/cm4_modal_runtime/worker.py'}


def validate():
    plan = check(RUN)
    assert plan['scope'] == SCOPE
    assert plan['manifest_sha256'] == EXPECTED_HASH == bundle.digest(NEW/'manifest.json')
    new, old = bundle.read_json(NEW/'manifest.json'), bundle.read_json(OLD/'manifest.json')
    changed = {name for name in set(new['files']) | set(old['files'])
               if new['files'].get(name) != old['files'].get(name)}
    assert changed == EXPECTED_DELTA, sorted(changed)
    for key in ('campaign', 'remaining_budgets', 'blocked_queries', 'retrieval', 'parent_spec', 'recorded_run'):
        assert new[key] == old[key], 'Original manifest lineage changed: '+key
    assert (NEW/'base-manifest.json').read_bytes() == (BASE/'manifest.json').read_bytes()
    assert bundle.digest(BASE/'manifest.json') == '7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
    archive = bundle.archive_source(NEW)
    assert archive == BASE/'bundle.tar' and archive.stat().st_size == 12428840960
    assert not (NEW/'bundle.tar').exists()
    assert data_binding(new)['data_key'] == data_binding(old)['data_key']
    assert bundle.digest(NEW/'overlay.tar') == new['layer']['overlay_sha256']
    with tarfile.open(NEW/'overlay.tar', 'r:') as tar:
        members = tar.getmembers()
        assert len(members) == len(new['layer']['overlay_files'])
        assert {m.name for m in members} == set(new['layer']['overlay_files'])
        for member in members:
            assert member.isfile()
            raw = tar.extractfile(member).read()
            assert sha256(raw).hexdigest() == new['files'][member.name]['sha256']
            assert raw == (ROOT/member.name).read_bytes()
    previous = bundle.read_json(ROOT/'cache/cm4-continuation-local2-20261129/local-preflight.json')
    for name, expected in previous['tracked_files'].items():
        assert bundle.digest(ROOT/name) == expected, 'Original source/history changed: '+name
    contract = plan['source_contract_template']
    assert contract['source_checkpoint_sha256'] is None, 'Template must not claim remote gen20 was inspected locally'
    usage, caps = contract['source_usage'], contract['source_controller_budget']
    remaining = {'requests': caps['max_requests']-usage['requests'], 'actions': caps['max_actions']-usage['actions'],
        'input_tokens': caps['max_input_tokens']-usage['charged_input_tokens'],
        'total_tokens': caps['max_total_tokens']-usage['charged_input_tokens']-usage['charged_output_tokens']}
    assert remaining == {'requests': 1105, 'actions': 1105, 'input_tokens': 9789679, 'total_tokens': 11010994}
    paths = [RUN/'plan-template.json', ROOT/'cache/cm4-cloud-native-smoke4-20261129/result.json',
        ROOT/'cache/cm4-cloud-native-smoke4-20261129/admission.json',
        ROOT/'cache/cm4-cloud-native-smoke4-20261129/submission.json']
    return {'status': 'PASS_FULL_RESUME_LOCAL_HANDOFF', 'manifest_sha256': EXPECTED_HASH,
        'bundle_id': EXPECTED_HASH[:24], 'changed_since_smoke': sorted(changed),
        'overlay_bytes': (NEW/'overlay.tar').stat().st_size,
        'upload_payload_bytes_excluding_reference': sum((NEW/name).stat().st_size for name in
            ('manifest.json', 'base-manifest.json', 'overlay.tar')),
        'reused_archive_bytes': archive.stat().st_size, 'archive_copied': False,
        'archive_content_rehashed': False, 'data_key': data_binding(new)['data_key'],
        'data_integrity_scope': 'Inherited data hashes; every cloud extracted file must still verify',
        'source_run_id': contract['source_run_id'], 'source_event_count_required': 887,
        'source_generation_required': 20, 'source_checkpoint_sha256': None,
        'source_checkpoint_status': 'AG read-only bind-source then full blob/887events proof in same successor invocation required',
        'remaining_controller': remaining, 'scope': SCOPE, 'successor_run_id': plan['target_run_id'],
        'campaign_known_floor_at_resume': contract['source_campaign_known_cost_floor'],
        'old_unknowns_preserved': True, 'original_artifacts_unchanged': True,
        'dispatch_provider_admission_present': (RUN/'admission.json').exists(),
        'source_hashes': {path.relative_to(ROOT).as_posix(): bundle.digest(path) for path in paths},
        'codex_provider_calls': 0, 'codex_remote_uploads': 0, 'codex_deployments': 0,
        'semantic_quality_assessed': False, 'actual_cloud_full_run': 'NOT_RUN'}


if __name__ == '__main__':
    print(json.dumps(validate(), ensure_ascii=False, indent=2))
