"""Build local paid-run evidence from verified export and read-only RPC proof."""
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest


def main():
    home=ROOT/'cache/r142';work=home/'restored/work';m3=home/'restored/m3';m3.mkdir(exist_ok=True)
    proof=read_json(Path(__file__).resolve().parent/'worker-cause-metadata.json')
    inspection=read_json(home/'inspection.json');spec=read_json(work/'cloud-spec.json')
    rows=Ledger(work/'native/session').read();state=RunState(rows);request=state.in_flight
    effect='000128-0e3ede58c1395843';attempt=read_json(work/'effects'/effect/'attempt.json')
    submission=read_json(work/'effects'/effect/'submission.json')
    graph=[{'call_id':x['function_call_id'],'input_id':x['input_id'],'task_id':x['task_id'],
        'status':'FAILURE'if x['status']=='2'else x['status'],'children':x['children']}for x in proof['call_graph']]
    # task_info's reduced fields are exactly those rechecked by server claim.
    tasks={x['task_id']:{k:x[k]for k in('task_id','app_id','finished_at','status')}for x in proof['tasks']}
    snapshot={'workspace':'vanmmm400','environment':'main','function_id':'fu-jFvyrwfnzo3v2gMypEmJzj',
        'execution_manifest_sha256':digest(home/'source-manifest.json'),
        'execution_config_file_sha256':digest(home/'source-config.json'),'run_id':read_json(home/'export.json')['source_run_id'],
        'source_tip':read_json(home/'export.json')['tip'],'owners':inspection['owners'],'takeover_edges':{},
        'call_graph':graph,'tasks':tasks,'failure':read_json(home/'terminal-failure.json'),
        'paid_request':{'request_id':request['request_id'],'call_id':submission['call_id'],'effect':effect,
            'payload_sha256':attempt['payload_sha256'],'admission_sha256':fingerprint(request),
            'raw_sha256':digest(home/'paid-provider-result.json'),'returned_sha256':None},
        'source_usage':state.usage(),'source_helper_usage':live_checkpoint.SourceAuditRPCJournal(
            work/'helper-rpc',read_json(work/'helper-allowance.json')).usage(),
        'source_files':live_checkpoint.inventory(work),'source_m3_files':live_checkpoint.inventory(m3),
        'saved_paths':{**{k:spec[k]for k in('data_root','workdir','job_dir')},
            **{k:spec['live_checkpoint'][k]for k in('source_work','source_m3','source_manifest_path')}}}
    path=home/'adoption-snapshot.json'
    if path.exists():
        if read_json(path)!=snapshot:raise AssertionError('Prior snapshot differs')
    else:write_once(path,snapshot)
    print(json.dumps({'status':'BUILT_LOCAL_ADOPTION_SNAPSHOT','snapshot_sha256':fingerprint(snapshot),
        'requests':snapshot['source_usage']['requests'],'actions':snapshot['source_usage']['actions'],
        'paid_request':snapshot['paid_request'],'new_provider_calls':0},indent=2))


if __name__=='__main__':main()
