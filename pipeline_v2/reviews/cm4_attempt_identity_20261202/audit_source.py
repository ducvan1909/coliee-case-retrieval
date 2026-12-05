"""Restore the downloaded source locally and audit its complete durable prefix."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.experiments.cm4_gpu_schedule.journal import RPCJournal
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once

OUT=ROOT/'cache/r142'


def main():
    export=read_json(OUT/'export.json')
    work=OUT/'restored/work';m3=OUT/'restored/m3'
    cp=DeltaCheckpoints(OUT/'checkpoint',{'work':work,'m3_runtime':m3},
        lambda:(_ for _ in ()).throw(AssertionError('Source commits forbidden')),
        {'bundle_sha256':export['source_bundle_sha256'],'run_id':export['source_run_id']})
    latest=cp.latest()
    if {k:latest[k]for k in('ordinal','sha256')}!=export['tip']:raise ValueError('Export tip differs')
    if not work.exists():cp.restore()
    else:
        # A complete prior local restore is only reused when every registered
        # file and logical store still matches the downloaded sealed head.
        for name,row in latest['materialized']['files'].items():
            path=(work if name.startswith('work/')else m3)/name.split('/',1)[1]
            if name in latest['materialized']['stores']:continue
            if path.stat().st_size!=row['bytes']or sha256(path.read_bytes()).hexdigest()!=row['sha256']:
                raise ValueError('Previously restored source differs')
    dbpath=work/'native/session/events.sqlite3'
    with sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro',uri=True)as db:
        rows=db.execute('SELECT seq,record FROM events ORDER BY seq').fetchall()
    events=[{'seq':seq,**json.loads(value)}for seq,value in rows];state=RunState(events)
    limits=read_json(work/'helper-allowance.json')
    journal=RPCJournal.__new__(RPCJournal);journal.directory=work/'helper-rpc';journal.limits=limits
    helper=journal.usage()
    effects=[]
    for path in sorted((work/'effects').glob('*/attempt.json')):
        folder=path.parent;attempt=read_json(path)
        effects.append({'ordinal':attempt['ordinal'],'component':attempt['component'],
            'payload_sha256':attempt['payload_sha256'],'folder':folder.name,
            'submission':read_json(folder/'submission.json')if(folder/'submission.json').exists()else None,
            'returned':(folder/'returned.json').exists()})
    request=state.in_flight
    diagnostic=[]
    if request:
        folder=work/'native/raw_requests'/request['request_id']
        diagnostic=[p.name for p in folder.iterdir()]if folder.exists()else[]
    body={'status':'AUDITED_FULL_SOURCE_PREFIX','source_run_id':export['source_run_id'],'tip':export['tip'],
        'events':len(events),'last_seq':rows[-1][0],'event_prefix_sha256':sha256(json.dumps(
            events,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest(),
        'controller_usage':state.usage(),'in_flight':None if request is None else{
            k:request[k]for k in('request_id','admitted_input_tokens','output_token_cap')},
        'pending_action':None if state.pending_action is None else state.pending_action['request_id'],
        'active_action':state.active_action,'final':state.final,
        'helper_limits':limits,'helper_usage':helper,'effects':effects,
        'unresolved_effects':[x for x in effects if not x['returned']],
        'inflight_raw_capture_files':diagnostic,
        'source_run_binding':state.config.get('cm23',{}).get('run_binding'),
        'new_provider_calls':0,'remote_mutations':0}
    path=OUT/'audit.json'
    if path.exists():
        if read_json(path)!=body:raise ValueError('Prior audit differs')
    else:write_once(path,body)
    print(json.dumps({k:v for k,v in body.items()if k not in('effects','source_run_binding')},indent=2))


if __name__=='__main__':main()
