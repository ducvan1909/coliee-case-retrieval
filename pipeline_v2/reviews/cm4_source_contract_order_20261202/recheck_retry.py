"""Read predecessor, grants and idle CPU again; no deployment or submission."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.handoff_operator import client,_missing_errors
from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_retry_service as service


def main():
    home=ROOT/'cache/lc412-retry';attestation=read_json(home/'predecessor-attestation.json')
    config=service.launch(service.OLD_MANIFEST,attestation['predecessor_launch']['source_contract'],attestation)
    modal=client({'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    def absent():
        try:list(volume.iterdir('runs/'+service.core.TARGET))
        except _missing_errors(modal):return True
        return False
    proof=service.inspect_predecessor(config,owners,target_absent=absent)
    if owners.get(service.FENCE)is not None or owners.get(service.grant_key(config['source_contract']))is not None:
        raise AssertionError('Retry already claimed; do not launch again')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    stats=function.get_current_stats()
    if stats.backlog or stats.num_running_inputs or stats.num_total_runners:raise AssertionError('CPU no longer idle')
    value={**proof,'scope':'real predecessor/service check; launch manifest placeholder only',
        'cpu_idle':True,'retry_fences_absent':True,'new_provider_calls':0,'remote_mutations':0}
    path=home/'service-predecessor-check.json'
    if path.exists():
        if read_json(path)!=value:raise AssertionError('Prior service proof differs')
    else:write_once(path,value)
    print(json.dumps(value,indent=2))


if __name__=='__main__':main()
