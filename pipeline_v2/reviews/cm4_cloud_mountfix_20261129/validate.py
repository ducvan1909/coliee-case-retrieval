"""Read-only mount fix binding, history and failed-run receipt audit."""
from hashlib import sha256
import json
from pathlib import Path
import tarfile

from pipeline_v2.experiments.cm4_modal_runtime import bundle
from pipeline_v2.experiments.cm4_modal_runtime.snapshots import data_binding

ROOT = Path(__file__).resolve().parents[3]
NEW = ROOT/'cache/cm4-modal-overlay-20261129-mountfix'
OLD = ROOT/'cache/cm4-modal-overlay-20261129-continuation2'
BASE = ROOT/'cache/cm4-modal-bundle-20261129-131326'
LAUNCH = ROOT/'cache/cm4-modal-launch-cont-20261129-192937'
SOURCE = Path('G:/CodexData/codex-home/attachments/51414a81-58c4-4d82-9b0d-912685cd2a4e/Pasted text.txt')
SNAPSHOTS = 'pipeline_v2/experiments/cm4_modal_runtime/snapshots.py'


def validate():
    new, old = bundle.read_json(NEW/'manifest.json'), bundle.read_json(OLD/'manifest.json')
    assert bundle.digest(OLD/'manifest.json') == '61edec936aeced3ff9aad1c92b0fd9a73d2aca8fe93049305dd6e3580df3e4df'
    changed = [name for name in set(new['files']) | set(old['files'])
               if new['files'].get(name) != old['files'].get(name)]
    assert changed == [SNAPSHOTS], changed
    for key in ('campaign', 'remaining_budgets', 'blocked_queries', 'retrieval', 'parent_spec', 'recorded_run'):
        assert new[key] == old[key], key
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
    for name, expected in new['code'].items():
        assert bundle.digest(ROOT/name) == expected, 'Code changed after prepare: '+name
    preview = bundle.read_json(ROOT/'cache/cm4-continuation-local2-20261129/local-preflight.json')
    assert preview['manifest_sha256'] == bundle.digest(OLD/'manifest.json')
    assert preview['status'] == 'PASS_LOCAL_REAL_CONTINUATION_PREPARATION'
    for name, expected in preview['tracked_files'].items():
        assert bundle.digest(ROOT/name) == expected, 'History changed: '+name
    receipt_paths = [LAUNCH/name for name in ('admission.json', 'submission.json', 'collect-failure-0001.json')]
    admission, submission, failure = map(bundle.read_json, receipt_paths)
    assert admission['gpu_provider_calls_authorized'] == 0
    assert submission['call_id'] == failure['call_id'] == 'fc-01M8KMGJTV3V0HEYNP7Y3R2JN1'
    assert failure['receipt']['exception_type'] == 'SnapshotReuseError'
    assert failure['cpu_usage'] is None
    return {'status': 'PASS_MOUNT_FIX_LOCAL_BINDING', 'manifest_sha256': bundle.digest(NEW/'manifest.json'),
        'bundle_id': bundle.digest(NEW/'manifest.json')[:24], 'changed_since_continuation2': changed,
        'data_key': data_binding(new)['data_key'], 'overlay_bytes': (NEW/'overlay.tar').stat().st_size,
        'upload_payload_bytes_excluding_reference': sum((NEW/name).stat().st_size for name in
            ('manifest.json', 'base-manifest.json', 'overlay.tar')),
        'reused_archive_bytes': archive.stat().st_size, 'archive_copied': False,
        'base_data_hashes': 'inherited; full cloud extraction still required',
        'historical_artifacts_unchanged': True, 'previous_prepare_input_tokens': 4169,
        'previous_prepare_scope': 'continuation2; not rerun for snapshot-only delta',
        'failed_cpu_call': submission['call_id'], 'failed_cpu_usage': None,
        'source_hashes': {str(p.relative_to(ROOT)): bundle.digest(p) for p in receipt_paths},
        'ag_report_sha256': bundle.digest(SOURCE),
        'codex_provider_calls': 0, 'codex_deployments': 0, 'codex_uploads': 0,
        'real_symlink_tests_on_windows': '2 skipped: WinError1314; platform-flag/descendant regressions pass',
        'actual_cloud_mount_fix_acceptance': 'NOT_RUN'}


if __name__ == '__main__':
    print(json.dumps(validate(), ensure_ascii=False, indent=2))
