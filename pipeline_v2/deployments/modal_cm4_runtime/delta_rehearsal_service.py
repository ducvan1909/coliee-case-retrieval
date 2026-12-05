"""CPU-only delta persist/restore on actual sealed gen88 events; no solver."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import uuid

from .delta_checkpoints import DeltaCheckpoints
from .checkpoints import digest
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,write_once
from pipeline_v2.experiments.cm4_modal_runtime import pre_effect

RUN='cpu-delta-rehearsal-20261130-01'


def execute_rehearsal(bundle_id,run_id,*,manifest_path,manifest,owners,commit,scratch_factory,state_root=Path('/state')):
    if run_id!=RUN:raise ValueError('Exact zero-provider rehearsal namespace required')
    # Verify the mounted deployment implementation, not an unverified import.
    root=Path(__file__).resolve().parents[3]
    for name,h in manifest['code'].items():
        if digest(contained(root,name))!=h:raise RuntimeError('CPU rehearsal deployment code differs: '+name)
    owner={'run_id':run_id,'stage':'delta-rehearsal','bundle_id':bundle_id,'nonce':uuid.uuid4().hex}
    if not owners.put('global-cpu-owner',owner,skip_if_exists=True):raise RuntimeError('CPU owner already held')
    success=False
    try:
        source=Path(state_root)/'runs'/pre_effect.RUN
        meta_path=source/'generations/00000000000000000088.json'
        if digest(meta_path)!=pre_effect.GEN or meta_path.with_suffix('.sha256').read_text().strip()!=pre_effect.GEN:
            raise RuntimeError('Source gen88 pin differs')
        meta=json.loads(meta_path.read_bytes());record=meta['files']['work/native/session/events.sqlite3']
        db_path=source/'blobs'/record['sha256']
        if record['sha256']!=pre_effect.DB or digest(db_path)!=pre_effect.DB:raise RuntimeError('Actual source DB differs')
        with closing(sqlite3.connect(db_path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True))as db:
            rows=db.execute('SELECT seq,record FROM events ORDER BY seq').fetchall()
            definitions=db.execute("SELECT type,sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'").fetchall()
        if len(rows)!=1696:raise RuntimeError('Unexpected source event count')
        target=Path(state_root)/'runs'/run_id
        if target.exists()and any(target.iterdir()):raise RuntimeError('Rehearsal already exists; do not relaunch')
        with scratch_factory(run_id)as temporary:
            scratch=Path(temporary);work=scratch/'work';db_path=work/'native/session/events.sqlite3';db_path.parent.mkdir(parents=True)
            schema=';'.join(sql for kind,sql in definitions if kind=='table')+';'+ ';'.join(sql for kind,sql in definitions if kind!='table')+';'
            with closing(sqlite3.connect(db_path))as db,db:
                db.executescript(schema);db.executemany('INSERT INTO events(seq,record)VALUES(?,?)',rows[:1689])
            cp=DeltaCheckpoints(target,{'work':work},commit,{'run_id':run_id,'bundle_sha256':digest(manifest_path)})
            measurements=[cp.write('rehearsal_base')]
            with closing(sqlite3.connect(db_path))as db,db:db.executemany('INSERT INTO events(seq,record)VALUES(?,?)',rows[1689:])
            for name in ('attempt','submitted','returned'):
                path=work/'fixtures'/(name+'.json');write_once(path,{'kind':'CPU_ONLY_FIXTURE','actual_model_call':False})
                measurements.append(cp.write('rehearsal_'+name,{'files':['work/fixtures/'+path.name],
                    'databases':[],'stores':[],'writer_quiescent':True}))
            restored=scratch/'restored'
            reader=DeltaCheckpoints(target,{'work':restored},lambda:None,cp.binding);reader.restore()
            with closing(sqlite3.connect(restored/'native/session/events.sqlite3'))as db:
                actual=db.execute('SELECT seq,record FROM events ORDER BY seq').fetchall()
            if actual!=rows:raise RuntimeError('Cloud delta restore changed actual records')
            state=RunState([{'seq':seq,**json.loads(raw)}for seq,raw in actual])
            value={'status':'PASS_CPU_DELTA_PERSIST_RESTORE_ACTUAL1696_EVENTS','bundle_id':bundle_id,'run_id':run_id,
                'source_generation_sha256':pre_effect.GEN,'source_db_sha256':pre_effect.DB,'events':1696,
                'usage':state.usage(),'prediction':state.final['prediction'],'raw_rows_exact':True,
                'checkpoints':measurements,'new_model_calls':0,'new_solver_function_inputs':0,
                'CPU_function_inputs':1,'billing_known':False,'semantics_assessed':False,
                'not_assessed':'Actual preemption/restart across two containers; model inference; GPU utilization.'}
            write_once(target/'rehearsal-result.json',value);commit()
        success=True;return value
    finally:
        if success:
            if owners.get('global-cpu-owner')!=owner:raise RuntimeError('Rehearsal owner changed')
            owners.pop('global-cpu-owner')
