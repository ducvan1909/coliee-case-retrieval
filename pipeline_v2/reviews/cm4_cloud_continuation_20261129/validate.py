"""Cheap read-only handoff check; never rehash/repack the 12 GB base archive."""
from hashlib import sha256
import json
from pathlib import Path
import tarfile

from pipeline_v2.experiments.cm4_modal_runtime import bundle
from pipeline_v2.experiments.cm4_modal_runtime.snapshots import data_binding

ROOT = Path(__file__).resolve().parents[3]
BUNDLE = ROOT/'cache/cm4-modal-overlay-20261129-continuation2'
BASE = ROOT/'cache/cm4-modal-bundle-20261129-131326'
OLD = ROOT/'cache/cm4-modal-overlay-20261129-diskfix'
PREVIEW = ROOT/'cache/cm4-continuation-local2-20261129/local-preflight.json'


def validate():
    manifest_path = BUNDLE/'manifest.json'
    manifest = bundle.read_json(manifest_path)
    original = bundle.read_json(BASE/'manifest.json')
    assert bundle.digest(BASE/'manifest.json') == '7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
    assert (BUNDLE/'base-manifest.json').read_bytes() == (BASE/'manifest.json').read_bytes()
    archive = bundle.archive_source(BUNDLE)
    assert archive == BASE/'bundle.tar' and archive.stat().st_size == 12428840960
    assert not (BUNDLE/'bundle.tar').exists()
    assert bundle.digest(BUNDLE/'overlay.tar') == manifest['layer']['overlay_sha256']
    changed = manifest['layer']['overlay_files']
    with tarfile.open(BUNDLE/'overlay.tar', 'r:') as tar:
        members = tar.getmembers()
        assert len(members) == len(changed) and {x.name for x in members} == set(changed)
        for member in members:
            assert member.isfile() and member.name.endswith('.py')
            raw = tar.extractfile(member).read()
            assert sha256(raw).hexdigest() == manifest['files'][member.name]['sha256']
            assert raw == (ROOT/member.name).read_bytes()
    for name, expected in manifest['code'].items():
        assert bundle.digest(ROOT/name) == expected, 'Code changed after prepare: '+name
    for key in ('campaign', 'remaining_budgets', 'blocked_queries', 'retrieval', 'parent_spec', 'recorded_run'):
        assert manifest[key] == original[key], 'Lineage changed: '+key
    data_key = data_binding(manifest)['data_key']
    assert data_key == data_binding(bundle.read_json(OLD/'manifest.json'))['data_key']
    assert data_key == '9de317a25978d2e085185e043d8aa02e9c78c00cf0203140582ef297c768324e'
    preview = bundle.read_json(PREVIEW)
    assert preview['status'] == 'PASS_LOCAL_REAL_CONTINUATION_PREPARATION'
    assert preview['manifest_sha256'] == bundle.digest(manifest_path)
    assert preview['provider_calls'] == preview['network_calls'] == 0
    assert preview['original_hashes_unchanged'] and not preview['unexpected_entry_attempts']
    for name, expected in preview['tracked_files'].items():
        assert bundle.digest(ROOT/name) == expected, 'Historical artifact changed: '+name
    result = preview['native_result']
    assert result['fresh_case_restart'] is False and result['inherited_parent_state'] is True
    assert result['cache']['ready_items'] == 4 and result['cache']['current_missing_items'] == 16
    assert result['cache']['blocked_items'] == 1 and result['cache']['cache_reads'] == 0
    assert result['controller_baseline']['requests'] == 220 and result['controller_baseline']['actions'] == 215
    assert result['controller_ceiling']['max_requests'] == 1329 and result['controller_ceiling']['max_actions'] == 1324
    assert 0 < result['prepared_input_tokens'] <= 8500
    return {'status': 'PASS_CONTINUATION_HANDOFF', 'manifest_sha256': bundle.digest(manifest_path),
            'bundle_id': bundle.digest(manifest_path)[:24], 'data_key': data_key,
            'changed_files': changed, 'overlay_bytes': (BUNDLE/'overlay.tar').stat().st_size,
            'upload_payload_bytes_excluding_reference': sum((BUNDLE/n).stat().st_size for n in
                ('manifest.json', 'base-manifest.json', 'overlay.tar')),
            'reused_archive_bytes': archive.stat().st_size, 'archive_copied': False,
            'archive_content_rehashed': False, 'data_integrity_scope': 'Inherited hashes; full cloud extraction verifies all files',
            'local_preview_seconds': preview['elapsed_seconds'], 'prepared_input_tokens': result['prepared_input_tokens'],
            'provider_calls': 0, 'remote_deployments': 0, 'remote_uploads': 0,
            'gpu_scheduler_remote_acceptance': 'NOT_RUN', 'semantic_quality_assessed': False}


if __name__ == '__main__':
    print(json.dumps(validate(), ensure_ascii=False, indent=2))
