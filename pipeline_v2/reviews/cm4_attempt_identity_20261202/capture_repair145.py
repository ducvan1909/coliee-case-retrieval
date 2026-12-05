"""Read-only incremental export of the known lazy-call failure checkpoint."""
from hashlib import sha256
from pathlib import Path
import json
import shutil
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.experiments.cm4_modal_runtime.handoff_operator import client
from pipeline_v2.experiments.cm4_modal_runtime import paid_adoption as core
from pipeline_v2.deployments.modal_cm4_runtime import paid_adoption_service as service
from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import task_info
OUT=ROOT/'cache/r145'
CALL='fc-01M8VAB07MB4KFARJGK784WS35'
TASK='ta-01M8VAB1758Z8YT1K5T9KF0JKR'


def main():
    modal=client({'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
    state=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    grant=owners.get(service.FENCE)
    result=modal.FunctionCall.from_id(CALL).get(timeout=0)
    saved=read_json(ROOT/'cache/cm4-prepared/8f4baea773dfe2c99997fba6-1033aadb6851/execution/result.json')['result']
    assert result==saved
    info=task_info(TASK);assert info['finished_at']>0
    stats=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').get_current_stats()
    assert not(stats.backlog or stats.num_total_runners or stats.num_running_inputs)
    error=result['result']['error']
    assert error=={'type':'AttributeError','message':"Attempting to get object_id of unhydrated FunctionCall.from_id('fc-01M8TYQVXFN6WXT4GFC0TSMAD4')"}
    prefix='runs/'+core.RUN
    names={Path(x.path).name for x in state.iterdir(prefix+'/generations')}
    assert names=={f'{i:020d}.{ext}'for i in range(1,146)for ext in('json','sha256')}
    checkpoint=OUT/'checkpoint'
    if not checkpoint.exists():shutil.copytree(ROOT/'cache/r142/checkpoint',checkpoint)
    previous=core.TIP['sha256'];new_blobs={}
    for number in range(143,146):
        stem=f'{number:020d}'
        raw=b''.join(state.read_file(prefix+'/generations/'+stem+'.json'))
        seal=b''.join(state.read_file(prefix+'/generations/'+stem+'.sha256'))
        value=json.loads(raw);hashed=sha256(raw).hexdigest()
        assert seal.decode().strip()==hashed and value['parent_sha256']==previous
        assert value['binding']=={'bundle_sha256':core.EXECUTION_MANIFEST,'run_id':core.RUN}
        for ext,data in(('json',raw),('sha256',seal)):
            path=checkpoint/'generations'/f'{stem}.{ext}'
            if path.exists():assert path.read_bytes()==data
            else:path.write_bytes(data)
        for row in [*value.get('files',{}).values(),*(x['blob']for x in value.get('tails',{}).values())]:
            new_blobs[row['sha256']]=row['bytes']
        previous=hashed
    for hashed,size in new_blobs.items():
        path=checkpoint/'blobs'/hashed
        if not path.exists():
            data=b''.join(state.read_file(prefix+'/blobs/'+hashed))
            assert len(data)==size and sha256(data).hexdigest()==hashed
            path.write_bytes(data)
        assert digest(path)==hashed and path.stat().st_size==size
    assert owners.get(service.FENCE)==grant
    repair={'predecessor_call_id':CALL,'source_tip':{'ordinal':145,'sha256':previous},
            'predecessor_grant':grant,'task_id':TASK,'error':error}
    OUT.mkdir(exist_ok=True)
    for name,value in(('repair.json',repair),('terminal-result.json',result),('task.json',info)):
        if (OUT/name).exists():assert read_json(OUT/name)==value
        else:write_once(OUT/name,value)
    print(json.dumps({'status':'PASS_READONLY_REPAIR_SOURCE','source_tip':repair['source_tip'],
        'new_blobs_checked':len(new_blobs),'cpu_idle':True,'model_calls':0,'remote_mutations':0},indent=2))


if __name__=='__main__':main()
