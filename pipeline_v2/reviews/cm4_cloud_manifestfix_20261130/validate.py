"""Read-only manifest path fix, real gen20 layout and no-provider failure audit."""
from hashlib import sha256
import json
from pathlib import Path
import tarfile

from pipeline_v2.experiments.cm4_modal_runtime import bundle
from pipeline_v2.experiments.cm4_modal_runtime.snapshots import data_binding
from . import cli

ROOT = Path(__file__).resolve().parents[3]
NEW = ROOT/'cache/cm4-modal-overlay-20261130-manifestfix'
OLD = ROOT/'cache/cm4-modal-overlay-20261130-full-resume'
BASE = ROOT/'cache/cm4-modal-bundle-20261129-131326'
FAILED = ROOT/'cache/cm4-cloud-full-resume-20261130'
RUN = ROOT/'cache/cm4-cloud-manifestfix-20261130'
REPORT = Path('G:/CodexData/codex-home/attachments/e95ca65a-3d45-46e4-a33a-919c62f99b22/Pasted text.txt')
FIX = 'pipeline_v2/experiments/cm4_modal_runtime/resume.py'


def validate():
    plan = cli.command('check', RUN)
    new, old = bundle.read_json(NEW/'manifest.json'), bundle.read_json(OLD/'manifest.json')
    assert bundle.digest(OLD/'manifest.json') == '6fbbc6ddbbfff9e3bd23a2ff5fb47849a59e650584176f1d6ad02e57a17250a4'
    changed = [name for name in set(old['files']) | set(new['files'])
        if old['files'].get(name) != new['files'].get(name)]
    assert changed == [FIX], changed
    for key in ('campaign', 'remaining_budgets', 'blocked_queries', 'retrieval', 'parent_spec', 'recorded_run'):
        assert new[key] == old[key], 'Lineage changed: '+key
    assert (NEW/'base-manifest.json').read_bytes() == (BASE/'manifest.json').read_bytes()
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
    inspection = bundle.read_json(FAILED/'source-inspection.json')
    meta = inspection['generation_metadata']
    # Check the real generation manifest, not a synthetic directory fixture.
    encoded = json.dumps(meta, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
    assert sha256(encoded).hexdigest() == inspection['sha256'] == cli.SOURCE_HASH
    assert meta['ordinal'] == 20 and len(meta['files']) == 74
    manifests = [name for name in meta['files'] if name.startswith('work/native/session/manifests/')]
    assert len(manifests) == 4
    assert not any(name.startswith('work/native/manifests/') for name in meta['files'])
    for name in manifests:
        request_id = Path(name).stem
        for suffix in ('attempt.json', 'submission.json', 'provider_result.json', 'capture.json', 'text.txt'):
            assert 'work/native/raw_requests/'+request_id+'/'+suffix in meta['files']
        for suffix in ('attempt.json', 'submission.json', 'provider_result.json', 'capture.json'):
            assert 'work/native/raw_requests/'+request_id+'/'+suffix+'.sha256.json' in meta['files']
    failure = bundle.read_json(FAILED/'collect-failure-0001.json')
    assert failure['receipt']['call_id'] == 'fc-01M8M4YBPZBHQ699KPH7NA0CCK'
    assert failure['receipt']['exception_type'] == 'FileNotFoundError'
    previous = bundle.read_json(ROOT/'cache/cm4-continuation-local2-20261129/local-preflight.json')
    for name, expected in previous['tracked_files'].items():
        assert bundle.digest(ROOT/name) == expected, 'Original history changed: '+name
    paths = [FAILED/name for name in ('source-inspection.json', 'full-launch.json', 'admission.json',
        'submission.json', 'collect-failure-0001.json')]
    return {'status': 'PASS_MANIFEST_PATH_FIX_LOCAL_HANDOFF', 'manifest_sha256': bundle.digest(NEW/'manifest.json'),
        'bundle_id': plan['bundle_id'], 'changed_since_failed_bundle': changed,
        'overlay_bytes': (NEW/'overlay.tar').stat().st_size,
        'upload_payload_bytes_excluding_reference': sum((NEW/name).stat().st_size for name in
            ('manifest.json', 'base-manifest.json', 'overlay.tar')),
        'reused_archive_bytes': archive.stat().st_size, 'archive_copied': False,
        'archive_content_rehashed': False, 'data_key': data_binding(new)['data_key'],
        'source_checkpoint_sha256': cli.SOURCE_HASH, 'source_files': len(meta['files']),
        'actual_source_session_manifests': manifests, 'source_events_required': 887,
        'source_raw_blob_validation': 'metadata paths verified; rawgen20 blobs still checked on CPU before providers',
        'failed_cpu_call': failure['receipt']['call_id'], 'failed_collect_seconds_ag_reported': 170.410,
        'failed_new_model_calls_ag_reported': 0, 'cpu_billing': None,
        'remaining_controller': 1105, 'remaining_embedding': 23, 'remaining_reranker': 24,
        'target_run_id': plan['target_run_id'], 'original_history_unchanged': True,
        'source_hashes': {p.relative_to(ROOT).as_posix(): bundle.digest(p) for p in paths},
        'ag_report_sha256': bundle.digest(REPORT), 'codex_remote_calls': 0,
        'new_provider_admission_present': (RUN/'admission.json').exists(),
        'actual_cloud_manifestfix_acceptance': 'NOT_RUN'}


if __name__ == '__main__':
    print(json.dumps(validate(), ensure_ascii=False, indent=2))
