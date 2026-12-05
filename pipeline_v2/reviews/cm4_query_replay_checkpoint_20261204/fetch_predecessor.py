"""Read-only export of the failed pre-generation replay, no remote writes."""
import json
from hashlib import sha256
from pathlib import Path
import modal
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.deployments.modal_cm4_runtime import query_replay_service as prior

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
CALL='fc-01M90204CR89Y0J40PGG1PTWQK'
TASK='ta-01M90206R6AE5XYDBREQJDH5JR'


def main():
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    volume=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    keys=['global-cpu-owner',prior.FENCE,'independent-case-terminal:'+prior.RUN,
          prior.core.OLD_GRANT,prior.prior.FENCE+':terminal']
    snapshot={'owners':{k:owners.get(k)for k in keys},'task':worker_restart.task_info(TASK)}
    if not snapshot['task'].get('finished_at'):raise RuntimeError('Predecessor task still active; no retry proof')
    def row(v):return {'call_id':v.function_call_id,'input_id':v.input_id,'task_id':v.task_id,
        'status':getattr(v.status,'name',str(v.status)),'children':[row(x)for x in v.children]}
    call=modal.FunctionCall.from_id(CALL)
    snapshot['graph']=[row(v)for v in call.get_call_graph()]
    try:call.get(timeout=0)
    except Exception as exc:snapshot['failure']={'type':type(exc).__name__,'message':str(exc)}
    else:raise RuntimeError('Failed predecessor unexpectedly returned a result')
    prefix='runs/'+prior.RUN+'/'
    entries=[e for e in volume.iterdir(prefix,recursive=True)if str(getattr(e.type,'name',e.type))=='FILE']
    snapshot['paths']=sorted(e.path.lstrip('/').removeprefix(prefix)for e in entries)
    snapshot['files']={}
    base=OUT/'predecessor-state'
    for name in snapshot['paths']:
        raw=b''.join(volume.read_file(prefix+name))
        if len(raw)>8*1024**2:raise RuntimeError('Unexpected large pre-execution file')
        p=base/name;p.parent.mkdir(parents=True,exist_ok=True)
        if p.exists():
            if p.read_bytes()!=raw:raise RuntimeError('Local frozen export changed')
        else:p.write_bytes(raw)
        snapshot['files'][name]={'sha256':sha256(raw).hexdigest(),'bytes':len(raw)}
    snapshot['call_id']=CALL
    snapshot['source_launch']=read_json(ROOT/'cache/cm4-prepared/4fe090a7fe8923eb56224e91-bfbe52a4fb22/launch.json')
    (OUT/'predecessor-proof.json').write_text(json.dumps(snapshot,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'task':snapshot['task'],'graph':snapshot['graph'],'files':len(snapshot['paths']),
        'failure':snapshot['failure'],'provider_calls':0,'remote_writes':0},indent=2))


if __name__=='__main__':main()
