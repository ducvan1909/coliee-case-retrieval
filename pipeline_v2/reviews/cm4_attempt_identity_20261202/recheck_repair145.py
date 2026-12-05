"""Read-only preflight of the repair config before final package exists."""
from pathlib import Path
from hashlib import sha256
import json
import sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.handoff_operator import client
from pipeline_v2.deployments.modal_cm4_runtime import paid_adoption_service as service


def main():
    config=read_json(ROOT/'cache/repair145/template.json')
    modal=client({'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
    volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    def tip():
        path='runs/'+config['target_run_id']+'/generations/00000000000000000145'
        raw=b''.join(volume.read_file(path+'.json'))
        seal=b''.join(volume.read_file(path+'.sha256')).decode().strip()
        assert sha256(raw).hexdigest()==seal
        return {'ordinal':145,'sha256':seal}
    proof=service.inspect_predecessor(config,owners,load_tip=tip)
    assert owners.get(service.adoption_fence(config))is None
    value={'status':proof['status'],'source_tip':tip(),'model_calls':0,'remote_mutations':0,
        'scope':'repair template, before package; default live predecessor validator'}
    path=ROOT/'cache/repair145/live-predecessor-check.json'
    if path.exists():assert read_json(path)==value
    else:write_once(path,value)
    print(json.dumps(value,indent=2))


if __name__=='__main__':main()
