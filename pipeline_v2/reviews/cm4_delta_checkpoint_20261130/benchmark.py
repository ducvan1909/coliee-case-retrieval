"""Same-event V1/V2 local checkpoint comparison using real gen88 records.

Only temporary copies are written. No Modal/model/Qdrant/network calls.
"""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from time import perf_counter

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.deployments.modal_cm4_runtime.checkpoints import Checkpoints
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,digest
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot

ROOT=Path(__file__).resolve().parents[3]
SOURCE=ROOT/'cache/cm4-account-unknown-gen88-20261130/restored/work/native/session/events.sqlite3'
SOURCE_SHA='3715a3745a4314bc8aaf3d9277fe3861f6ccd5fd6b46f3eb2e9f35b3ef677676'


def connect(path):return sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)


def make_db(path,rows,schema):
    path.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(path))as db,db:
        db.executescript(schema);db.executemany('INSERT INTO events(seq,record)VALUES(?,?)',rows)


def canonical(rows):
    h=sha256(b'[')
    for index,(seq,raw)in enumerate(rows):
        if index:h.update(b',')
        h.update(encode({'seq':seq,**json.loads(raw)}))
    h.update(b']');return h.hexdigest()


def run():
    require=digest(SOURCE)==SOURCE_SHA
    if not require:raise ValueError('Real gen88 source changed')
    with closing(connect(SOURCE))as db:
        rows=db.execute('SELECT seq,record FROM events ORDER BY seq').fetchall()
        schema=';\n'.join(r[0]for r in db.execute("SELECT sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type DESC,name"))+';'
    # Table must precede triggers regardless of sqlite_master query ordering.
    with closing(connect(SOURCE))as db:
        definitions=db.execute("SELECT type,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'").fetchall()
        schema=';\n'.join(v for kind,v in definitions if kind=='table')+';'+ ';\n'.join(v for kind,v in definitions if kind!='table')+';'
    measurements=[]
    for label,requested in [('beginning',100),('middle',850),('end',1690)]:
        admission=next(seq for seq,raw in rows if seq>=requested and json.loads(raw)['kind']=='request_admitted')
        end=next((seq-1 for seq,raw in rows if seq>admission and json.loads(raw)['kind']=='request_admitted'),1696)
        before=[r for r in rows if r[0]<admission];after=[r for r in rows if admission<=r[0]<=end]
        with TemporaryDirectory(dir=ROOT/'cache',prefix='delta-bench-')as directory:
            temp=Path(directory);runs={};timings={};metrics={};base_times={}
            for name,cls in [('full_v1',Checkpoints),('delta_v2',DeltaCheckpoints)]:
                work=temp/name/'work';path=work/'native/session/events.sqlite3';make_db(path,before,schema)
                cp=cls(temp/name/'state',{'work':work},lambda:None,{'run_id':'benchmark','bundle_sha256':'a'*64})
                started=perf_counter();cp.write('base');base_times[name]=perf_counter()-started
                with closing(sqlite3.connect(path))as db,db:db.executemany('INSERT INTO events(seq,record)VALUES(?,?)',after)
                per=[];m=[]
                for stage in ('provider_attempt:controller','provider_submitted','provider_returned'):
                    artifact=work/'effects'/f"{stage.replace(':','-')}.json";artifact.parent.mkdir(exist_ok=True)
                    artifact.write_bytes(encode({'stage':stage,'request_id':json.loads(after[0][1])['request_id']}))
                    changes={'files':['work/effects/'+artifact.name],'databases':[],'stores':[],'writer_quiescent':True}
                    started=perf_counter()
                    cp.write(stage,changes)if name=='delta_v2'else cp.write(stage)
                    per.append(perf_counter()-started)
                    if name=='delta_v2':m.append(dict(cp.last_stats))
                restore=temp/name/'restored';reader=cls(temp/name/'state',{'work':restore},lambda:None,cp.binding)
                started=perf_counter();reader.restore();restore_seconds=perf_counter()-started
                with closing(connect(restore/'native/session/events.sqlite3'))as db:
                    restored=db.execute('SELECT seq,record FROM events ORDER BY seq').fetchall()
                if restored!=before+after:raise ValueError('Restored raw SQL records differ')
                timings[name]=per;metrics[name]={'restore_seconds':restore_seconds,'barriers':m,
                    'checkpoint_blob_bytes':sum(p.stat().st_size for p in (temp/name/'state/blobs').iterdir()),
                    'base_DB_bytes':path.stat().st_size,'restored_records_identical':True}
            measurements.append({'position':label,'base_last_seq':admission-1,'end_seq':end,
                'new_events':len(after),'raw_new_event_bytes':sum(len(r[1])for r in after),'base_seconds':base_times,
                'barrier_seconds':timings,'metrics':metrics,'canonical_prefix_sha256':canonical(before+after)})
            print(json.dumps({'position':label,'v1_seconds':timings['full_v1'],'delta_seconds':timings['delta_v2'],
                'new_bytes':sum(len(r[1])for r in after)},ensure_ascii=False),flush=True)
    # Full1696-event state and incremental projection use exactly the same rows;
    # storage layer never supplies invented model receipts or changes events.
    events=[{'seq':seq,**json.loads(raw)}for seq,raw in rows]
    state=RunState(events);runtime=RuntimeSnapshot(None)
    for event in events:runtime._apply(event,already_applied=False)
    if runtime.state.usage()!=state.usage()or runtime.state.final!=state.final or runtime.prefix_sha256!=canonical(rows):
        raise ValueError('Full/incremental replay parity differs')
    if digest(SOURCE)!=SOURCE_SHA:raise ValueError('Original source DB mutated')
    return {'status':'PASS_REAL_EVENT_PREFIX_STORAGE_PARITY_AND_LOCAL_CHECKPOINT_BENCHMARK',
        'source_sha256':SOURCE_SHA,'source_events':1696,'same_raw_rows_and_canonical_event_hash':True,
        'full_incremental_usage_final_prefix_parity':True,'prediction':state.final['prediction'],
        'positions':measurements,'network_commit_measured':False,'GPU_or_model_calls':0,'source_mutated':False,
        'limits':'3 barriers per position, synthetic small effect marker files; local disk/no-op commit, not cloud p95 or billing.',
        'semantic_gold_evaluation':False}


if __name__=='__main__':
    result=run();write_once(Path(__file__).with_name('benchmark.json'),result)
    print(result['status'])
