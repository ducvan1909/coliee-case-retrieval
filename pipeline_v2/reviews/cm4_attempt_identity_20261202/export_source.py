"""Read-only export of the stopped B successor's sealed checkpoint and owners."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from hashlib import sha256
from pathlib import Path,PurePosixPath
import json
import shutil
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,read_json,digest
from pipeline_v2.experiments.cm4_modal_runtime.handoff_operator import client

SOURCE='cpu-survey-053591-B-continue-20261202-01'
PARENT='cpu-survey-053591-B-20261201-01'
BUNDLE='6920525583f690949cdc44a9fe045517d99e10922f1359d14e00cbc8e402460c'
CALL='fc-01M8TXPTT6X3YX76TCZ5HWPTCS'
OUT=ROOT/'cache/r142'
PREFIX='runs/'+SOURCE
MAX_BLOBS=2*1024**3
OWNER_KEYS=('global-cpu-owner','survey-ab-grant:survey-053591-20261201-01:B',
    'survey-b-resume-once:'+PARENT,
    'survey-b-resume:'+PARENT+':26533fc62f8f059037e39a89329ee6e9dbf9d913f65c4c35b1d831de3f80fbb4',
    'survey-b-resume-terminal:'+PARENT,
    'live-checkpoint-once:cpu-survey-053591-B-resume-20261201-01',
    'live-checkpoint:cpu-survey-053591-B-resume-20261201-01:5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7',
    'live-checkpoint-preexecution-retry-once:fc-01M8TQHZE99JFWHC7FEZ6AZ0HD',
    'live-checkpoint-preexecution-retry-once:fc-01M8TQHZE99JFWHC7FEZ6AZ0HD:source-tip:5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7')


def main():
    if (OUT/'export.json').exists():raise ValueError('Export already complete; preserve and audit it')
    modal=client({'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
    volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    before={key:owners.get(key)for key in OWNER_KEYS}
    if not before['global-cpu-owner']or before['global-cpu-owner'].get('run_id')!=PARENT:
        raise RuntimeError('Retained original B campaign owner differs; do not recreate it')
    graph=modal.FunctionCall.from_id(CALL).get_call_graph()
    def node(value):
        return {'input_id':value.input_id,'function_call_id':value.function_call_id,
            'task_id':value.task_id,'status':str(value.status),
            'children':[node(x)for x in value.children]}
    roots=[node(x)for x in graph]
    source_nodes=[x for x in roots if x['function_call_id']==CALL]
    if len(source_nodes)!=1 or source_nodes[0]['status']not in('1','2','3','4','5'):
        raise RuntimeError('Source saved call is not verified terminal')
    OUT.mkdir(parents=True,exist_ok=True)
    initial={'source_run_id':SOURCE,'source_bundle_sha256':BUNDLE,'call_id':CALL,
        'owners':before,'call_graph':roots,'new_model_calls':0,'remote_mutations':0}
    path=OUT/'inspection.json'
    if path.exists():
        if read_json(path)!=initial:raise ValueError('Source inspection changed; preserve prior evidence')
    else:write_once(path,initial)

    def read(path,cap):
        chunks=[];size=0
        for chunk in volume.read_file(path):
            size+=len(chunk)
            if size>cap:raise ValueError('Remote object exceeds bounded export')
            chunks.append(chunk)
        return b''.join(chunks)
    def names():
        result=sorted(PurePosixPath(x.path).name for x in volume.iterdir(PREFIX+'/generations'))
        jsons=[n for n in result if n.endswith('.json')]
        seals=[n for n in result if n.endswith('.sha256')]
        if (len(result)!=len(jsons)+len(seals)or len(jsons)!=len(seals)or not jsons
                or len(jsons)>10000 or jsons!=[f'{n:020d}.json'for n in range(1,len(jsons)+1)]
                or seals!=[n[:-5]+'.sha256'for n in jsons]):
            raise RuntimeError('Source checkpoint publication is incomplete or foreign')
        return jsons
    inventory=names();folder=OUT/'checkpoint/generations';folder.mkdir(parents=True,exist_ok=True)
    def generation(name):
        raw=read(PREFIX+'/generations/'+name,4*1024**2)
        sealraw=read(PREFIX+'/generations/'+name[:-5]+'.sha256',128)
        seal=sealraw.decode().strip()
        if sha256(raw).hexdigest()!=seal:raise ValueError('Source generation seal differs')
        return name,raw,sealraw,seal,json.loads(raw)
    with ThreadPoolExecutor(max_workers=4)as pool:
        metadata=list(pool.map(generation,inventory))
    previous=None;blobs={}
    for index,(name,raw,sealraw,h,value)in enumerate(metadata,1):
        if (value.get('ordinal')!=index or value.get('parent_sha256')!=previous
                or value.get('binding')!={'bundle_sha256':BUNDLE,'run_id':SOURCE}):
            raise ValueError('Source checkpoint chain/binding differs')
        previous=h
        if value.get('immutable_references'):raise ValueError('External reference closure needs explicit export')
        for n,data in ((name,raw),(name[:-5]+'.sha256',sealraw)):
            target=folder/n
            if target.exists():
                if target.read_bytes()!=data:raise ValueError('Existing generation differs')
            else:
                with target.open('xb')as stream:stream.write(data)
        descriptors=[*value.get('files',{}).values(),
            *(tail['blob']for tail in value.get('tails',{}).values())]
        for row in descriptors:
            h=row['sha256'];size=row['bytes']
            if (not isinstance(h,str)or len(h)!=64 or any(c not in'0123456789abcdef'for c in h)
                    or type(size)is not int or size<0 or (h in blobs and blobs[h]!=size)):
                raise ValueError('Foreign blob descriptor')
            blobs[h]=size
    total=sum(blobs.values());tip={'ordinal':len(metadata),'sha256':previous}
    write_once(OUT/'inventory.json',{'source_run_id':SOURCE,'tip':tip,'blobs':blobs,
        'unique_blob_bytes':total,'new_model_calls':0,'remote_mutations':0})if not(OUT/'inventory.json').exists()else None
    if total>MAX_BLOBS or shutil.disk_usage(OUT).free<2*total+128*1024**2:
        raise ValueError('Export inventory/disk bound exceeded; preserve metadata')
    print(json.dumps({'phase':'inventory','tip':tip,'blobs':len(blobs),'bytes':total}),flush=True)
    dest=OUT/'checkpoint/blobs';dest.mkdir(parents=True,exist_ok=True)
    def copy_blob(item):
        h,size=item;target=dest/h
        if target.exists():
            if target.stat().st_size!=size or digest(target)!=h:raise ValueError('Saved source blob differs')
            return
        raw=read(PREFIX+'/blobs/'+h,size)
        if len(raw)!=size or sha256(raw).hexdigest()!=h:raise ValueError('Source blob differs')
        with target.open('xb')as stream:stream.write(raw)
    with ThreadPoolExecutor(max_workers=4)as pool:
        futures=[pool.submit(copy_blob,item)for item in blobs.items()]
        for index,future in enumerate(as_completed(futures),1):
            future.result()
            if index%100==0 or index==len(futures):print(json.dumps({'phase':'blobs','completed':index,'total':len(futures)}),flush=True)
    if names()!=inventory or read(PREFIX+'/generations/'+inventory[-1][:-5]+'.sha256',128).decode().strip()!=previous:
        raise RuntimeError('Source checkpoint moved during export')
    if {key:owners.get(key)for key in OWNER_KEYS}!=before:raise RuntimeError('Source owners/grants changed')
    for name,source,expected in (
        ('source-manifest.json',ROOT/'cache/cm4-prepared/d70f011579431138b3a0f56b-887cc9818145/bundle/manifest.json',BUNDLE),
        ('source-config.json',ROOT/'cache/cm4-prepared/d70f011579431138b3a0f56b-887cc9818145/launch.json','9c72186687209ae0b0fba7d7594887d75c9d3a877965dcdb0c713d1df2c1c015')):
        if digest(source)!=expected:raise ValueError('Local original source input differs')
        target=OUT/name
        if target.exists():
            if target.read_bytes()!=source.read_bytes():raise ValueError('Copied source input differs')
        else:
            with target.open('xb')as stream:stream.write(source.read_bytes())
    value={'status':'EXPORTED_SEALED_SOURCE','source_run_id':SOURCE,'source_bundle_sha256':BUNDLE,
        'tip':tip,'generations':len(metadata),'blobs':len(blobs),'blob_bytes':total,
        'call_id':CALL,'new_model_calls':0,'remote_mutations':0}
    write_once(OUT/'export.json',value);print(json.dumps(value,indent=2))


if __name__=='__main__':main()
