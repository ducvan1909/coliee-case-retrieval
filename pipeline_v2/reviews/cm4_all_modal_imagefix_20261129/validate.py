"""Check the small update and immutable base descriptors; never read/copy 12 GB tar."""
from hashlib import sha256
import json
from pathlib import Path
import tarfile

from pipeline_v2.experiments.cm4_modal_runtime.bundle import archive_source, digest, read_json
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_image_graph import verify_graph

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
UPDATE = ROOT/'cache/cm4-modal-overlay-20261129-imagefix'
CHANGED = {'pipeline_v2/deployments/modal_cm4_runtime/app.py',
           'pipeline_v2/experiments/cm4_modal_runtime/bundle.py',
           'pipeline_v2/experiments/cm4_modal_runtime/cli.py'}


def main():
    before = read_json(OUT/'before.json')
    base = Path(before['base_directory'])
    manifest = read_json(UPDATE/'manifest.json')
    old = read_json(base/'manifest.json')
    layer = manifest['layer']
    assert digest(base/'manifest.json') == before['base_manifest_sha256'] == layer['base_manifest_sha256']
    assert digest(UPDATE/'base-manifest.json') == before['base_manifest_sha256']
    archive = archive_source(UPDATE)
    assert archive == base/'bundle.tar'
    assert (archive.stat().st_size, archive.stat().st_mtime_ns) == (
        before['base_archive_bytes'], before['base_archive_mtime_ns'])
    assert not (UPDATE/'bundle.tar').exists()
    assert {p.name for p in base.iterdir()} == {'bundle.tar', 'manifest.json'}
    assert set(layer['overlay_files']) == CHANGED
    assert set(manifest['files']) == set(old['files'])
    for name, record in manifest['files'].items():
        if name not in CHANGED:
            assert record == old['files'][name], name
    ignored = {'files', 'code', 'total_bytes', 'file_count', 'layer'}
    assert {k:v for k,v in manifest.items() if k not in ignored} == {k:v for k,v in old.items() if k not in ignored}
    for name, expected in manifest['code'].items():
        assert digest(ROOT/name) == expected, name
    assert digest(UPDATE/'overlay.tar') == layer['overlay_sha256']
    with tarfile.open(UPDATE/'overlay.tar', 'r:') as tar:
        seen = set()
        for member in tar:
            assert member.isfile() and member.name in CHANGED and member.name not in seen
            seen.add(member.name)
            with tar.extractfile(member) as stream:
                raw = stream.read()
            assert {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()} == manifest['files'][member.name]
        assert seen == CHANGED
    from pipeline_v2.deployments.modal_cm4_runtime.app import image
    graph = verify_graph(image)
    value = {'status': 'PASS_IMAGE_ORDER_AND_LAYERED_UPDATE', 'codex_provider_calls': 0,
             'codex_uploads': 0, 'codex_deployments': 0, 'sdk_image_graph': graph,
             'update_directory': str(UPDATE), 'manifest_sha256': digest(UPDATE/'manifest.json'),
             'bundle_id': digest(UPDATE/'manifest.json')[:24],
             'overlay_bytes': (UPDATE/'overlay.tar').stat().st_size,
             'update_total_local_bytes': sum(p.stat().st_size for p in UPDATE.iterdir() if p.is_file()),
             'changed_files': sorted(CHANGED), 'reused_archive_bytes': archive.stat().st_size,
             'base_archive_stat_unchanged': True, 'base_archive_copied': False,
             'base_archive_hash': 'NOT_RECOMPUTED; full file verification required during cloud extraction',
             'inherited_data_hashes': 'inherited from original manifest, not freshly rehashed locally',
             'actual_cloud_image_build': 'NOT_RUN_AFTER_FIX', 'actual_cloud_replay': 'NOT_RUN',
             'campaign_unchanged': True, 'old_unknowns_retained': True}
    (OUT/'validation.json').write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(value, ensure_ascii=False))


if __name__ == '__main__':
    main()
