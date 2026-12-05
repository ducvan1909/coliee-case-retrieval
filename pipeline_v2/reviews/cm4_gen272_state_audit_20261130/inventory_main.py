"""Read-only gen272 inventory/seal verification independent of ledger audit."""
import json
from pathlib import Path
from time import perf_counter
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,write_once

ROOT=Path(__file__).resolve().parents[3]
FOLDER=ROOT/'cache/g272'
PIN='9038e29d47d93866b277ad6ba9ae31b1b9c460b7612d9cb2ab606791e05f7b11'


def verify():
    start=perf_counter();meta=json.loads((FOLDER/'generation.json').read_bytes())
    receipt=json.loads((FOLDER/'resume-result-0001.json').read_bytes())
    if not(digest(FOLDER/'generation.json')==(FOLDER/'generation.sha256').read_text().strip()==PIN==receipt['generation_sha256']
            and receipt['status']=='EXPORTED_SEALED_GEN272_ALL_FILES' and receipt['latest_verified_at_start_and_end']
            and meta['ordinal']==272 and meta['binding']=={'run_id':'cpu-pre-effect-20261130-01',
                'bundle_sha256':'c80a9a091efc3d15d0c695c95db091343a3827feb5fa0e627d9fc95201dcf6f6'}):
        raise ValueError('Gen272 metadata/receipt binding differs')
    total=seals=0
    for name,info in meta['files'].items():
        path=contained(FOLDER/'restored',name)
        if not(path.is_file() and path.stat().st_size==info['bytes'] and digest(path)==info['sha256']):
            raise ValueError('Inventory differs: '+name)
        total+=info['bytes']
        if name.endswith('.sha256.json'):
            target=name[:-12]
            if target not in meta['files'] or json.loads(path.read_bytes())!={'sha256':digest(contained(FOLDER/'restored',target))}:
                raise ValueError('JSON seal differs: '+name)
            seals+=1
        elif name.endswith('.sha256'):
            base=name[:-7]
            candidates=[n for n in (base,base+'.json') if n in meta['files']]
            if len(candidates)!=1 or path.read_text().strip()!=digest(contained(FOLDER/'restored',candidates[0])):
                raise ValueError('Text seal target ambiguous/differs: '+name)
            seals+=1
    actual={p.relative_to(FOLDER/'restored').as_posix() for p in (FOLDER/'restored').rglob('*') if p.is_file()}
    if actual!=set(meta['files']) or len(actual)!=7046 or total!=2010031338:
        raise ValueError('Inventory counts/bytes/extra differs')
    return {'status':'PASS_LOCAL_GEN272_ALL_FILES_AND_CONVENTIONAL_SEALS','files':len(actual),'bytes':total,
        'conventional_seals':seals,'generation_sha256':PIN,'source_db_sha256':digest(FOLDER/'restored/work/native/session/events.sqlite3'),
        'elapsed_seconds':perf_counter()-start,'bad':[],'extra':[],'source_modified':False,'new_remote_calls':0}


if __name__=='__main__':
    value=verify();write_once(Path(__file__).with_name('inventory-main.json'),value);print(json.dumps(value))
