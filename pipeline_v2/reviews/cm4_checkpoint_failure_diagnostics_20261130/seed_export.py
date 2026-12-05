"""Offline prefill of the gen88 backup from hash-verified existing local files.

Never changes historical exports; AG subsequently downloads only missing files
with the existing exporter --resume. No SDK import or remote operation.
"""
from hashlib import sha256
import json
from pathlib import Path
import shutil

from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,write_once
from pipeline_v2.reviews.cm4_account_submission_unknown_20261130.export_checkpoint import SOURCE,DEFAULT_OUTPUT


def load_inventory(folder,subdir,expected_sha):
    folder=Path(folder);raw=(folder/'generation.json').read_bytes()
    if sha256(raw).hexdigest()!=expected_sha or (folder/'generation.sha256').read_text().strip()!=expected_sha:
        raise ValueError('Local inventory pin differs')
    meta=json.loads(raw);base=folder/subdir
    if base.is_symlink():raise ValueError('Local reuse root is a symlink')
    return raw,meta,base


def seed(output,target_folder,candidates,*,target_sha=SOURCE.generation_sha256,generation=88):
    output=Path(output)
    if output.exists()or output.is_symlink():raise ValueError('Fresh prefill directory required; preserve existing export')
    raw,meta,_=load_inventory(target_folder,'selected',target_sha)
    lookup={}
    for folder,subdir,pinned in candidates:
        _,inventory,base=load_inventory(folder,subdir,pinned)
        for name,info in inventory['files'].items():
            path=contained(base,name)
            if path.is_file():lookup.setdefault((info['sha256'],info['bytes']),path)
    # Resolve all paths before copying. No hardlinks to historical evidence.
    targets={n:contained(output/'restored',n)for n in meta['files']}
    output.mkdir(parents=True)
    (output/'generation.json').write_bytes(raw)
    (output/'generation.sha256').write_text(target_sha,encoding='ascii')
    write_once(output/'prefill-admission.json',{'source_generation_sha256':target_sha,'new_remote_calls':0,
        'historical_exports_mutated':False,'resend_authorized':False})
    copied=byte_count=0;verified=set()
    for name,info in meta['files'].items():
        source=lookup.get((info['sha256'],info['bytes']))
        if source is None:continue
        if source not in verified:
            if source.stat().st_size!=info['bytes']or digest(source)!=info['sha256']:
                raise ValueError('Historical local reuse file differs; preserve all evidence')
            verified.add(source)
        target=targets[name];target.parent.mkdir(parents=True,exist_ok=True)
        with source.open('rb')as src,target.open('xb')as dst:shutil.copyfileobj(src,dst)
        if target.stat().st_size!=info['bytes']or digest(target)!=info['sha256']:
            raise ValueError('Copied backup file differs')
        copied+=1;byte_count+=info['bytes']
    result={'status':f'PREFILLED_LOCAL_GEN{generation}_BACKUP_REMOTE_REMAINDER_PENDING',
        'copied_files':copied,'copied_bytes':byte_count,'missing_files':len(meta['files'])-copied,
        'missing_bytes':sum(v['bytes']for v in meta['files'].values())-byte_count,
        'source_generation_sha256':target_sha,'new_remote_calls':0,'historical_exports_mutated':False,
        'full_export_verified':False,'resend_authorized':False}
    write_once(output/'prefill-result.json',result)
    return result


if __name__=='__main__':
    quick=Path('cache/cm4-account-unknown-quick-20261130')
    print(json.dumps(seed(DEFAULT_OUTPUT,quick,[
        (quick,'selected',SOURCE.generation_sha256),
        (Path('cache/cm4-account-source-gen300-20261130'),'restored',
         'b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014')]),indent=2))
