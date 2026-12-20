"""Offline hard-exit matrix over an explicitly synthetic, pristine pilot."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
from pipeline_v2.experiments.cm4_r32_multiworker.controller import Pilot, Worker, read


def clone_fixture(source, target):
    manifest=read(source/'MANIFEST.json')
    if manifest.get('profile')!='TEST_NATIVE' or manifest.get('fixture_only') is not True:
        raise ValueError('Only explicit synthetic fixtures may be cloned')
    with sqlite3.connect(source/'registry.sqlite3') as db:
        if db.execute('SELECT count(*) FROM attempts').fetchone()[0]:
            raise ValueError('Clone requires pristine fixture with no admitted requests')
    shutil.copytree(source,target)
    manifest['physical_root']=str(target.resolve())
    (target/'MANIFEST.json').write_text(json.dumps(manifest,sort_keys=True),encoding='utf-8')
    digest=hashlib.sha256((target/'MANIFEST.json').read_bytes()).hexdigest()
    with sqlite3.connect(target/'registry.sqlite3') as db:
        db.execute('UPDATE meta SET value=? WHERE key="manifest_sha256"',(digest,))
    for path in target.glob('PREFLIGHT*.json'):
        value=read(path);value['manifest_sha256']=digest
        path.write_text(json.dumps(value,sort_keys=True),encoding='utf-8')
    return target


def worker_for(root, session):
    manifest=read(root/'MANIFEST.json');view=manifest['runtime_views'][session['runtime']]
    plan=read(root/'sessions'/session['session_id']/'PLAN.json')
    return Worker(view['executing_root'],view['assets_root'],session['runtime'],plan['manifest']['code'])


def http_count(root):
    return sum(len(p.read_text(encoding='utf-8').splitlines()) for p in root.glob('sessions/*/HTTP_FIXTURE.jsonl'))


def run(source, output):
    source=Path(source).resolve();output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    pilot=Pilot(source)
    try:
        pilot.preflight()
        metrics={runtime:worker.metrics_history[:] for runtime,worker in pilot.workers.items()}
    finally:pilot.close()
    manifest=read(source/'MANIFEST.json');rows=[]
    healthy=clone_fixture(source,output/'healthy')
    pilot=Pilot(healthy)
    try:
        for session in manifest['sessions']:pilot.execute(session['session_id'])
        for session in manifest['sessions']:pilot.execute(session['session_id'])
        assert http_count(healthy)==20
        metrics['healthy']={runtime:worker.metrics_history[:] for runtime,worker in pilot.workers.items()}
    finally:pilot.close()
    phases=('after_intent','after_native_admission','after_admission','before_transport','after_transport','after_receipt','after_reply','after_action_started','after_action_commit','before_commit','after_commit','recovery:after_guard_recovery','recovery:after_recovery_receipt','recovery:after_reply','recovery:after_action_started','recovery:after_action_commit','recovery:before_recovery_commit','recovery:after_recovery_commit')
    for index,phase in enumerate(phases):
        session=manifest['sessions'][(index*2)%len(manifest['sessions'])]
        root=clone_fixture(source,output/str(index));worker=worker_for(root,session)
        try:
            try:worker._exchange(dict(op='execute',root=str(root),session_id=session['session_id'],fixture_fault='after_transport' if phase.startswith('recovery:') else phase))
            except RuntimeError:pass
            assert worker.process.wait(timeout=5)==86,phase
        finally:worker.close()
        if phase.startswith('recovery:'):
            worker=worker_for(root,session)
            try:
                try:worker._exchange(dict(op='resume',root=str(root),session_id=None,fixture_fault=phase.split(':',1)[1]))
                except RuntimeError:pass
                assert worker.process.wait(timeout=5)==86,phase
            finally:worker.close()
        errors=[]
        for cold in range(2):
            worker=worker_for(root,session)
            try:
                try:worker.call('resume',root)
                except RuntimeError as exc:errors.append(str(exc))
            finally:worker.close()
        with sqlite3.connect(root/'registry.sqlite3') as db:
            state,=db.execute('SELECT state FROM attempts').fetchone()
            requests,=db.execute('SELECT requests FROM sessions WHERE id=?',(session['session_id'],)).fetchone()
        count=http_count(root)
        assert requests==1 and count<=1,(phase,requests,count)
        if (phase.startswith('recovery:') and phase!='recovery:after_action_started') or phase in ('after_transport','after_receipt','after_reply','after_action_commit','before_commit','after_commit'):
            assert state=='SUCCESS',(phase,state,errors)
        rows.append(dict(phase=phase,session_id=session['session_id'],runtime=session['runtime'],state=state,http_calls=count,requests=requests,recovery_errors=errors))
        (output/'CHECKPOINT.json').write_text(json.dumps(dict(rows=rows,worker_metrics=metrics),indent=2),encoding='utf-8')
    result=dict(classification='SYNTHETIC_NATIVE_LIVE',healthy_http_calls=20,rows=rows,worker_metrics=metrics)
    (output/'RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pristine',required=True,type=Path);parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();print(json.dumps(run(args.pristine,args.output)))
