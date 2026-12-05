"""Read task termination metadata and saved call graph; never spawn or mutate Modal."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

DIRECTORY=Path(__file__).resolve().parent
TASKS=('ta-01M8TXPVGS9QG6X0VPBZG1C3RR','ta-01M8TYRD8GVECFZSV5WRWC6B1R')
CALL='fc-01M8TXPTT6X3YX76TCZ5HWPTCS'


async def task_info():
    from modal.client import _Client
    from modal_proto import api_pb2
    client=await _Client.from_env()
    rows=[]
    for task in TASKS:
        response=await client.stub.TaskGetInfo(api_pb2.TaskGetInfoRequest(task_id=task))
        value=response.info
        if value.id!=task:raise ValueError('Foreign task metadata')
        result=value.result
        row={'task_id':value.id,'app_id':response.app_id,
             'started_at':value.started_at,'finished_at':value.finished_at,
             'status':api_pb2.GenericResult.GenericStatus.Name(result.status),
             'exitcode':result.exitcode,'exception':result.exception,
             'traceback':result.traceback,'propagation_reason':result.propagation_reason}
        for key in ('started_at','finished_at'):
            row[key+'_local']=datetime.fromtimestamp(row[key],timezone(timedelta(hours=7))).isoformat() if row[key] else None
        rows.append(row)
    return rows


def main():
    import modal
    output=DIRECTORY/'worker-cause-metadata.json'
    if output.exists():raise ValueError('Preserve existing metadata')
    workspace=modal.Workspace.from_context().hydrate().name
    if workspace!='vanmmm400':raise ValueError('Unexpected Modal workspace')
    # Use the SDK's managed loop: public Modal calls above initialize its
    # cached client there, so asyncio.run() would cross event loops.
    from modal._utils.async_utils import synchronizer
    rows=synchronizer.create_blocking(task_info)()
    def node(value):
        return {'input_id':value.input_id,'function_call_id':value.function_call_id,
                'task_id':value.task_id,'status':str(value.status),
                'function_name':value.function_name,'module_name':value.module_name,
                'children':[node(item)for item in value.children]}
    graph=[node(item)for item in modal.FunctionCall.from_id(CALL).get_call_graph()]
    data={'workspace':workspace,'call_id':CALL,'tasks':rows,'call_graph':graph,
          'remote_mutations':0,'new_model_calls':0}
    # Only the captured metadata is written, into a new local file.
    with output.open('x',encoding='utf-8')as stream:
        json.dump(data,stream,ensure_ascii=False,indent=2)
        stream.write('\n')
    print(json.dumps({'tasks':rows,'call_graph_roots':len(graph),
                      'new_model_calls':0,'remote_mutations':0},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
