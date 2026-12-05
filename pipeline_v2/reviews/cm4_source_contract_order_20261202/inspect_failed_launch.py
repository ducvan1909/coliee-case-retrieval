"""Read-only terminal predecessor proof before preparing one finite retry."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.experiments.cm4_modal_runtime.handoff_operator import client
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
from pipeline_v2.deployments.modal_cm4_runtime import live_checkpoint_service as service

PACKAGE=ROOT/'cache/cm4-prepared/a2c06ca12d4870c03e123e63-652d3e13ec68'
OUT=ROOT/'cache/lc412-retry'


def main():
    OUT.mkdir(exist_ok=True)
    modal=client({'profile':'vanmmm400','workspace':'vanmmm400','environment':'main'})
    config=read_json(PACKAGE/'launch.json');sub=read_json(PACKAGE/'execution/submission.json')
    owners=modal.Dict.from_name('coliee-cm4-runtime-owners-v1',environment_name='main')
    state=modal.Volume.from_name('coliee-cm4-runtime-state-v1',environment_name='main')
    keys=[*config['source_contract']['source_grants'],service.FENCE,service.grant_key(config['source_contract'])]
    before={key:owners.get(key)for key in keys}
    grant=before[service.FENCE]
    if not grant or grant!=before[keys[-1]]:raise AssertionError('Old successor grants missing/different')
    wr=grant['worker_restart']
    if wr['function_call_id']!=sub['call_id']:raise AssertionError('Predecessor grant call differs')
    call=modal.FunctionCall.from_id(sub['call_id'])
    try:call.get(timeout=0)
    except Exception as exc:
        failure={'error_type':type(exc).__name__,'message':str(exc)}
        if 'Live checkpoint: source changed after contract was pinned'not in str(exc):raise
    else:raise AssertionError('Expected terminal source-audit failure')
    def node(row):return {'function_call_id':row.function_call_id,'input_id':row.input_id,
        'task_id':row.task_id,'status':str(row.status),'children':[node(x)for x in row.children]}
    graph=[node(x)for x in call.get_call_graph()]
    tasks={};edges={};task=wr['initial_task_id'];seen=set()
    while task:
        if task in seen:raise AssertionError('Old takeover cycle')
        seen.add(task);info=worker_restart.task_info(task)
        if info['finished_at']<=0:raise AssertionError('Old worker not terminal')
        tasks[task]=info;key=service.FENCE+':restart-after:'+task;edge=owners.get(key)
        if edge is None:break
        edges[key]=edge;task=edge['task_id']
    try:list(state.iterdir('runs/'+config['target_run_id']))
    except (FileNotFoundError,modal.exception.NotFoundError):absent=True
    else:raise AssertionError('Target run path exists; cannot prepare pre-execution retry')
    function=modal.Function.from_name('coliee-cm4-full-runtime-v1','execute',environment_name='main').hydrate()
    stats=function.get_current_stats()
    if stats.backlog or stats.num_total_runners or stats.num_running_inputs:
        raise AssertionError('CPU is not idle')
    if {key:owners.get(key)for key in keys}!=before:raise AssertionError('Owner snapshot moved')
    value={'version':'cm4-failed-launch-inspection-v1','call_id':sub['call_id'],
        'input_id':wr['input_id'],'manifest_sha256':config['manifest_sha256'],
        'config_sha256':digest(PACKAGE/'launch.json'),'source_contract':config['source_contract'],
        'target_run_id':config['target_run_id'],'owners':before,'restart_edges':edges,
        'tasks':tasks,'failure':failure,'call_graph':graph,'target_path_absent':absent,
        'cpu_stats':{'backlog':stats.backlog,'num_total_runners':stats.num_total_runners,
            'num_running_inputs':stats.num_running_inputs},'new_provider_calls':0,'remote_mutations':0}
    output=OUT/'predecessor-inspection.json'
    if output.exists():
        if read_json(output)!=value:raise AssertionError('Prior proof differs; preserve it')
    else:write_once(output,value)
    print(json.dumps({k:value[k]for k in('call_id','input_id','failure','tasks','target_path_absent',
        'cpu_stats','new_provider_calls','remote_mutations')},indent=2))


if __name__=='__main__':main()
