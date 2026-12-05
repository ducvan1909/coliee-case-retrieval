"""AG-only backup of the already verified data snapshot and its provenance."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once
from pipeline_v2.experiments.cm4_modal_runtime.snapshots import data_binding
from .export_checkpoint import require_source_profile

ROOT=Path(__file__).resolve().parents[3]
RECEIPT=ROOT/'cache/cm4-cloud-native-smoke4-20261129/result.json'
EXPECTED_RECEIPT_SHA='c2256bb7895779e34475d5feeac41bfc40f953b1dba92a67c2eb8a3b3fd92384'
DEFAULT_OUTPUT=Path('cache/cm4-account-snapshot-20261130')


def receive_file(volume, remote_path, target, expected_hash, expected_bytes):
    """Resume by comparing the saved prefix with the immutable remote stream.

    SDK1.5.3 has no read offset here. Existing prefix bytes may cross the network
    again, but are never overwritten; only the missing suffix is appended.
    """
    target=Path(target)
    if target.is_symlink():raise ValueError('Snapshot path cannot be a symlink')
    old=target.stat().st_size if target.exists() else 0
    if old>expected_bytes:raise ValueError('Saved snapshot exceeds expected size; preserve it')
    if old==expected_bytes:
        if digest(target)!=expected_hash:raise ValueError('Saved full snapshot differs; preserve it')
        return {'existing_bytes':old,'appended_bytes':0,'network_payload_bytes':0}
    if not target.exists():
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb'):pass
    count=0;h=sha256()
    with target.open('rb') as prior,target.open('ab') as output:
        for chunk in volume.read_file(remote_path):
            if not isinstance(chunk,bytes):raise ValueError('Invalid snapshot stream chunk')
            if not chunk:continue
            if count+len(chunk)>expected_bytes:raise ValueError('Remote snapshot exceeds expected size')
            overlap=min(len(chunk),max(0,old-count))
            if overlap and prior.read(overlap)!=chunk[:overlap]:
                raise ValueError('Saved prefix differs; preserve without overwriting')
            if overlap<len(chunk):output.write(chunk[overlap:])
            count+=len(chunk);h.update(chunk)
    if count!=expected_bytes or h.hexdigest()!=expected_hash:
        raise ValueError('Snapshot stream incomplete or changed; preserve partial file')
    return {'existing_bytes':old,'appended_bytes':count-old,'network_payload_bytes':count}


def export(output,state,inputs,*,resume=False):
    output=Path(output)
    if output.is_symlink():raise ValueError('Snapshot output cannot be a symlink')
    if output.exists() and not resume:raise ValueError('Snapshot export exists; inspect or use explicit --resume')
    if resume and not output.is_dir():raise ValueError('Resume requires an existing export')
    if digest(RECEIPT)!=EXPECTED_RECEIPT_SHA:
        raise ValueError('Pinned local snapshot source receipt changed; no rebind')
    record=read_json(RECEIPT)['result']['snapshot_reuse']
    source=record['source_bundle_id']
    manifest_raw=b''.join(inputs.read_file('bundles/'+source+'/manifest.json'))
    proof_raw=b''.join(state.read_file('verified-snapshots/'+source+'/verified.json'))
    if sha256(manifest_raw).hexdigest()!=record['source_manifest_sha256'] or sha256(proof_raw).hexdigest()!=record['source_receipt_sha256']:
        raise ValueError('Original snapshot manifest/receipt differs')
    manifest,proof=json.loads(manifest_raw),json.loads(proof_raw)
    if (data_binding(manifest)['data_key']!=record['data_key'] or proof['snapshot_sha256']!=record['snapshot_sha256']
            or proof['bytes']!=record['snapshot_bytes'] or proof['manifest_sha256']!=record['source_manifest_sha256']
            or proof['verification']['status']!='PASS'):
        raise ValueError('Snapshot data/provenance binding differs')
    output.mkdir(parents=True,exist_ok=True)
    for name,raw in [('source-manifest.json',manifest_raw),('verified.json',proof_raw)]:
        path=output/name
        if path.exists():
            if path.is_symlink() or path.read_bytes()!=raw:raise ValueError('Existing snapshot metadata differs')
        else:
            with path.open('xb') as stream:stream.write(raw)
    index=len(list(output.glob('admission-*.json')))+1
    write_once(output/f'admission-{index:04d}.json',{'source_profile':'aitestvip1','snapshot':record,'source_mutations':0,'new_inference_calls':0})
    start=perf_counter()
    try:
        stats=receive_file(state,'verified-snapshots/'+source+'/collection.snapshot',output/'collection.snapshot',record['snapshot_sha256'],record['snapshot_bytes'])
    except BaseException as exc:
        write_once(output/f'failure-{index:04d}.json',{'error_type':type(exc).__name__,'message':str(exc),
            'elapsed_seconds':perf_counter()-start,'source_mutations':0,'new_inference_calls':0})
        raise
    result={'status':'EXPORTED_VERIFIED_SNAPSHOT_WITH_PROVENANCE','snapshot':record,**stats,
        'elapsed_seconds':perf_counter()-start,'source_mutations':0,'new_inference_calls':0,'cutover_authorized':False}
    write_once(output/f'result-{index:04d}.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    require_source_profile()
    import modal
    result=export(args.output,modal.Volume.from_name('coliee-cm4-runtime-state-v1'),
        modal.Volume.from_name('coliee-cm4-runtime-input-v1'),resume=args.resume)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
