"""Read-only Modal checkpoint export, pinned to the failed v5 run; no effects."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import modal

RUN='cpu-fresh-053591-query-token448-20261204-01'
BUNDLE='ea28fe3a43c24dc8d0895d52b9fbc187394a528f488679cb28e417843b76ef48'
OUT=Path(__file__).resolve().parent


def main():
    volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    base='runs/'+RUN;folder=OUT/'source-checkpoint';folder.mkdir(exist_ok=True)
    def fetch(name):
        path=folder/name
        if path.exists():return path.read_bytes()
        raw=b''.join(volume.read_file(base+'/'+name));path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb')as stream:stream.write(raw)
        return raw
    def generation(n):
        name='generations/'+f'{n:020d}';raw=fetch(name+'.json');seal=fetch(name+'.sha256').decode().strip()
        if sha256(raw).hexdigest()!=seal:raise ValueError('Generation seal differs')
        record=json.loads(raw)
        if record.get('binding')!={'bundle_sha256':BUNDLE,'run_id':RUN}:raise ValueError('Source binding changed')
        return record
    with ThreadPoolExecutor(max_workers=8)as pool:records=list(pool.map(generation,range(1,359)))
    blobs={}
    def walk(value):
        if isinstance(value,dict):
            if set(value)=={'sha256','bytes'}:blobs[value['sha256']]=value['bytes']
            for child in value.values():walk(child)
        elif isinstance(value,list):
            for child in value:walk(child)
    for record in records:walk(record)
    print(json.dumps({'generations':len(records),'blobs':len(blobs),'bytes':sum(blobs.values())}),flush=True)
    def blob(pair):
        key,size=pair;raw=fetch('blobs/'+key)
        if len(raw)!=size or sha256(raw).hexdigest()!=key:raise ValueError('Source blob differs')
    with ThreadPoolExecutor(max_workers=8)as pool:list(pool.map(blob,blobs.items()))
    from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
    destination=OUT/'restored';cp=DeltaCheckpoints(folder,{'work':destination/'work','m3_runtime':destination/'m3_runtime'},lambda:None,
        {'bundle_sha256':BUNDLE,'run_id':RUN})
    cp.restore()
    print(json.dumps({'status':'RESTORED_READ_ONLY_EXPORT','head':cp.head,'provider_requests':0}),flush=True)


if __name__=='__main__':main()
