"""Read-only preflight of terminal paid writer, original tip and paid GPU raw."""
from pathlib import Path
from hashlib import sha256
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime import paid_adoption as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.handoff_operator import client
from pipeline_v2.deployments.modal_cm4_runtime import paid_adoption_service as service


def main():
    modal=client({'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
    home=ROOT/'cache/adopt142';contract=read_json(home/'adoption-contract.json')
    config=core.launch(core.EXECUTION_MANIFEST,contract)
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    def tip():
        base='runs/'+core.RUN+'/generations'
        names={Path(x.path).name for x in volume.iterdir(base)}
        expected={f'{i:020d}.{suffix}'for i in range(1,143)for suffix in('json','sha256')}
        if names!=expected:raise AssertionError('Paid generation publication changed')
        raw=b''.join(volume.read_file(base+'/00000000000000000142.json'))
        seal=b''.join(volume.read_file(base+'/00000000000000000142.sha256')).decode().strip()
        if sha256(raw).hexdigest()!=seal:raise AssertionError('Paid source seal differs')
        return {'ordinal':142,'sha256':seal}
    before={key:owners.get(key)for key in contract['snapshot']['owners']}
    proof=service.inspect_predecessor(config,owners,load_tip=tip)
    if owners.get(service.FENCE)is not None:raise AssertionError('Adoption already claimed; do not submit')
    cpu=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    stats=cpu.get_current_stats()
    if stats.backlog or stats.num_total_runners or stats.num_running_inputs:raise AssertionError('CPU not idle')
    if before!={key:owners.get(key)for key in before}:raise AssertionError('Paid owner/grants moved')
    value={'status':proof['status'],'adoption_lineage':proof['lineage'],'cpu_idle':True,
        'adoption_fence_absent':True,'source_tip':tip(),'new_provider_calls':0,'remote_mutations':0,
        'scope':'Actual default predecessor/task/GPU result validator; control manifest placeholder'}
    path=home/'service-predecessor-check.json'
    if path.exists():
        if read_json(path)!=value:raise AssertionError('Prior service proof differs')
    else:write_once(path,value)
    print(json.dumps({k:value[k]for k in('status','source_tip','cpu_idle','adoption_fence_absent',
        'new_provider_calls','remote_mutations')},indent=2))


if __name__=='__main__':main()
