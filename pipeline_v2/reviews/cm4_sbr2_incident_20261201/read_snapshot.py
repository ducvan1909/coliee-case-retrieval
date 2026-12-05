"""Bounded read-only forensic samples; does not restore, resubmit or change owners."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import base64
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
HERE=Path(__file__).resolve().parent
from pipeline_v2.reviews.cm4_pre_effect_continuation_20261130.run import client
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once

RUN='cpu-survey-053591-B-resume-20261201-01'
BUNDLE='982e108606aa4f65c34ffdb7f173f0cedea4fdaddddb9d60a32a185667e3aeeb'
ORDINALS=(53,54,410,411,412)


def main():
    if (HERE/'snapshot.json').exists():raise ValueError('Preserve saved snapshot')
    modal=client();volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    def read(path,cap=8*1024*1024):
        parts=[];size=0
        for part in volume.read_file(path):
            size+=len(part)
            if size>cap:raise ValueError('Snapshot sample exceeds bounded read')
            parts.append(part)
        return b''.join(parts)
    def generation(n):
        name=f'{n:020d}'
        with ThreadPoolExecutor(max_workers=2)as pair:
            a=pair.submit(read,'runs/'+RUN+'/generations/'+name+'.json')
            b=pair.submit(read,'runs/'+RUN+'/generations/'+name+'.sha256',128)
            raw,seal=a.result(),b.result().decode().strip()
        if sha256(raw).hexdigest()!=seal:raise ValueError('Generation seal differs')
        value=json.loads(raw)
        if value['ordinal']!=n or value['binding']!={'bundle_sha256':BUNDLE,'run_id':RUN}:
            raise ValueError('Foreign generation')
        return n,seal,value
    with ThreadPoolExecutor(max_workers=4)as pool:generations=list(pool.map(generation,ORDINALS))
    output={'run_id':RUN,'generations':{},'events':{},'artifacts':{},'remote_mutations':0,'model_calls':0,
        'full_chain_restored':False,'read_scope':'selected generations and their controller SQL tails/effect82 files only'}
    descriptors={}
    for ordinal,seal,value in generations:
        output['generations'][str(ordinal)]={'sha256':seal,'metadata':value}
        for name,tail in value.get('tails',{}).items():
            if name=='work/native/session/events.sqlite3':descriptors[tail['blob']['sha256']]=('tail',tail['blob'])
        for name,desc in value.get('files',{}).items():
            if '/effects/000082-'in name:descriptors[desc['sha256']]=(name,desc)
    def blob(item):
        h,(kind,desc)=item;raw=read('runs/'+RUN+'/blobs/'+h)
        if len(raw)!=desc['bytes']or sha256(raw).hexdigest()!=h:raise ValueError('Blob differs')
        return h,kind,json.loads(raw)
    with ThreadPoolExecutor(max_workers=4)as pool:
        for h,kind,value in pool.map(blob,descriptors.items()):
            if kind=='tail':
                for seq,packed in value:
                    raw=base64.b64decode(packed['bytes'])if'bytes'in packed else packed['text']
                    event=json.loads(raw);output['events'][str(seq)]={'seq':seq,**event}
            else:output['artifacts'][kind]={'blob_sha256':h,'value':value}
    write_once(HERE/'snapshot.json',output)
    print(json.dumps({'status':'READ_ONLY_SAMPLES_VERIFIED','generations':list(output['generations']),
        'event_seqs':sorted(output['events'],key=int),'artifacts':list(output['artifacts']),
        'model_calls':0,'full_chain_restored':False}))


if __name__=='__main__':main()
