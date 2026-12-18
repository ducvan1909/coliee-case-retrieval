"""Synthetic approved-shape adapter test. Never accepts an operational capture.

Four fixed SHA anchors and the independent inventory identity anchor are patched inside this process for synthetic inputs.
The 726-file/457368030-byte checks and legacy audit/validators remain active.
No execute/collect call occurs; all real transport methods are forbidden.
"""
import argparse,json,sqlite3,tempfile
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank import replacement as b
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read,logical_id
from pipeline_v2.experiments.cm4_controlled_rerank.legacy_snapshot import digest,file_inventory,old_signature
from pipeline_v2.experiments.cm4_controlled_rerank.transport import RealTransport
from pipeline_v2.reviews.cm4_quality_r2_7e.make_fixture import write,legacy_identity
from pipeline_v2.reviews.cm4_quality_r2_7e1.fixture import create_fixture

def validate(root):
    root=Path(root).resolve()
    if root.exists():raise ValueError('Fresh synthetic directory required')
    create_fixture(root)
    parent=root/'parent';bundle_path=parent/'b2_bundle.json'
    if not bundle_path.exists():
        # Fixture capture names are explicit metadata, not operational discovery.
        capture=read(root/'capture.json');bundle_path=parent/capture['bundle']
    bundle=read(bundle_path);assert bundle['mode']=='mock'
    bundle['mode']='real'
    for arm in bundle['arms']:arm['token_status']='VERIFIED'
    # This fixture was manufactured locally, not converted operational data.
    if bundle_path.name!='b2_bundle.json':
        bundle_path.unlink();bundle_path=parent/'b2_bundle.json'
    write(bundle_path,bundle)
    arms={logical_id(a,bundle['scorer']):a for a in bundle['arms']}
    measurement=parent/'measurement';db=sqlite3.connect(measurement/'journal.sqlite3')
    try:
        for attempt,logical in db.execute("SELECT id,logical FROM attempts WHERE state='SUCCESS'").fetchall():
            receipt_path=measurement/'attempts'/attempt/'raw_receipt.json'
            receipt=read(receipt_path);receipt.update(mode='real',gpu='L4');write(receipt_path,receipt)
            db.execute('UPDATE attempts SET receipt_sha=? WHERE id=?',(digest(receipt_path),attempt))
        db.execute('UPDATE manifest SET value=?',(json.dumps(legacy_identity(bundle)),))
        for logical, in db.execute('SELECT logical FROM aliases').fetchall():
            db.execute('UPDATE aliases SET signature=? WHERE logical=?',(old_signature(arms[logical],bundle),logical))
        db.commit()
    finally:db.close()
    files=file_inventory(parent)
    while len(files)<725:
        p=parent/'fixture_padding'/str(len(files));p.parent.mkdir(exist_ok=True);p.write_bytes(b'fixture')
        files[p.relative_to(parent).as_posix()]=digest(p)
    if len(files)!=725:raise ValueError('Unexpected synthetic file count')
    size=sum((parent/n).stat().st_size for n in files)
    padding=parent/'fixture_padding'/'synthetic_zeros.bin'
    with padding.open('xb') as stream:stream.truncate(457368030-size)
    files=file_inventory(parent)
    assert len(files)==726
    manifest=root/'synthetic_manifest.json';checkpoint=root/'synthetic_checkpoint.json'
    write(manifest,dict(source_commit=b.APPROVED['parent_commit'],file_count=726,total_bytes=457368030,
        generated_utc='2026-01-01T00:00:00Z',files=[dict(relpath=n,size=(parent/n).stat().st_size,mtime_utc='2026-01-01T00:00:00Z',sha256=h) for n,h in files.items()]))
    write(checkpoint,{'source_measurement_untouched':True})
    config=dict(snapshot=str(parent),inventory=str(root/'inventory.json'),replacement_b=dict(mode='real',reconciliation='NOT_USED_FOR_AUDIT',snapshot_manifest=str(manifest),checkpoint=str(checkpoint)))
    anchors=dict(manifest_sha256=digest(manifest),checkpoint_sha256=digest(checkpoint),bundle_sha256=digest(bundle_path),intent_sha256=digest(measurement/'attempts'/b.APPROVED['attempt_id']/'intent.json'))
    before=file_inventory(parent)
    synthetic_scopes=read(root/'inventory.json')['scopes']
    fields=('run_id','query_case_id','search_query_id','need_id')
    expected_inventory={'scopes':sorted(synthetic_scopes,key=lambda row:tuple(row[k] for k in fields))}
    def fixture_fingerprint(value):
        if value==expected_inventory:return '2554255173f3bafddd47558c88e9d2f1132f6cdd07111dbee4adca3918159f61'
        return fingerprint(value)
    with patch.dict(b.APPROVED,anchors),patch.object(b,'fingerprint',side_effect=fixture_fingerprint),patch.object(RealTransport,'submit',side_effect=AssertionError('Forbidden real submit')),patch.object(RealTransport,'collect',side_effect=AssertionError('Forbidden real collect')):
        state=b.real_audit(config)
        assert state['counts']==dict(success=100,aliases=23,unresolved=1,pending=29)
        assert state['bundle']['mode']=='real'
        assert file_inventory(parent)==before
        # Extra file must fail before opening copied journals.
        extra=parent/'unlisted';extra.write_bytes(b'x')
        try:
            try:b.real_audit(config)
            except ValueError:pass
            else:raise AssertionError('Extra file accepted')
        finally:extra.unlink()
    assert file_inventory(parent)==before
    return dict(status='SYNTHETIC_ADAPTER_PASS',files=726,total_bytes=457368030,counts=state['counts'],parent_bytes_unchanged=True,real_transport_calls=0,patched_synthetic_sha_and_inventory_identity_anchors=True,extra_file_rejected=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--fresh-root',type=Path,required=True);args=parser.parse_args()
    print(json.dumps(validate(args.fresh_root),indent=2))
if __name__=='__main__':main()
