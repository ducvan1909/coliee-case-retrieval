"""Read and seal copies of saved retrieval artifacts; zero provider execution."""
import os, json
from pathlib import Path
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
OUT=Path(__file__).resolve().parent/'retrieval'
BASE='runs/cpu-fresh-053591-20261201-01/'
def main():
    os.environ['MODAL_PROFILE']='vanmmm400';os.environ['MODAL_ENVIRONMENT']='main'
    import modal
    v=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    OUT.mkdir(parents=True,exist_ok=True)
    desc=OUT/'descriptors.json'
    if desc.exists(): files=json.loads(desc.read_bytes())
    else:
        def get(i):return json.loads(b''.join(v.read_file(BASE+f'generations/{i:020d}.json')))
        files={}
        with ThreadPoolExecutor(max_workers=24) as ex:
            for r in ex.map(get,range(100,301)):
                for n,d in r.get('files',{}).items():
                    if '/waves/' in n and n.endswith(('/prepared.json','/result.json','/hybrid.json')):
                        files[n]=d
        desc.write_text(json.dumps(files,indent=2),encoding='utf-8')
    def fetch(item):
        n,d=item;p=OUT/n.split('/')[-2]/n.split('/')[-1];p.parent.mkdir(exist_ok=True)
        b=p.read_bytes() if p.exists() else b''.join(v.read_file(BASE+'blobs/'+d['sha256']))
        assert sha256(b).hexdigest()==d['sha256'] and len(b)==d['bytes']
        if not p.exists():p.write_bytes(b)
        return n
    with ThreadPoolExecutor(max_workers=16) as ex:names=list(ex.map(fetch,files.items()))
    print('VERIFIED',len(names),'FILES',flush=True)
if __name__=='__main__':main()
