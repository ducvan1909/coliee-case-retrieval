"""Synthetic-only registry/resume/accounting independent acceptance."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import sqlite3
from pipeline_v2.experiments.cm4_r32_multiworker.controller import read, Worker
from pipeline_v2.experiments.cm4_r32_multiworker.tests.worker_matrix import clone_fixture, worker_for, http_count


def run(pristine, output):
    pristine=Path(pristine).resolve(); output=Path(output).resolve()
    manifest=read(pristine/'MANIFEST.json')
    if manifest.get('profile')!='TEST_NATIVE' or manifest.get('fixture_only') is not True:
        raise ValueError('Explicit synthetic pristine required')
    output.mkdir(exist_ok=False); rows=[]; index=0
    startups=[]; original_exchange=Worker._exchange
    def checked_exchange(worker, request):
        result=original_exchange(worker,request)
        if request.get('op')=='initialize':
            assert result['runtime']==request['runtime']
            assert Path(result['engine']).resolve()==Path(request['runtime_root']).resolve()/'pipeline_v2/experiments/context_manager_v2/engine.py'
            startups.append(result)
            (output/'STARTUPS.json').write_text(json.dumps(startups,indent=2),encoding='utf-8')
        return result
    Worker._exchange=checked_exchange
    def fresh():
        nonlocal index
        index+=1
        return clone_fixture(pristine,output/str(index))
    def save(name, **values):
        rows.append(dict(name=name,**values))
        (output/'RESULT.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
        print(json.dumps(rows[-1]),flush=True)
    def outcome(fn):
        try: fn(); return dict(ok=True)
        except Exception as exc:return dict(ok=False,error=type(exc).__name__+': '+str(exc))
    def counts(root):
        with sqlite3.connect((root/'registry.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
            return dict(states=dict(db.execute('select state,count(*) from attempts group by state')),requests=db.execute('select sum(requests) from sessions').fetchone()[0],native_ids=[x[0] for x in db.execute('select native_id from attempts')])
    def write(path,value):path.write_text(json.dumps(value),encoding='utf-8')
    for mode in ('missing_registry','plan','scope','session'):
        root=fresh();session=manifest['sessions'][0];worker=worker_for(root,session)
        try:
            if mode=='missing_registry':(root/'registry.sqlite3').unlink()
            if mode=='plan':
                path=root/'sessions'/session['session_id']/'PLAN.json';value=read(path);value['query_id']='wrong.txt';write(path,value)
            if mode=='scope':
                path=root/'MANIFEST.json';value=read(path);value['sessions'][0]['scope']['need_id']='wrong';write(path,value)
            result=outcome(lambda:worker.call('execute',root,'absent' if mode=='session' else session['session_id']))
            assert not result['ok'] and http_count(root)==0,(mode,result)
            save(mode,result=result,http_calls=0)
        finally:worker.close()
    for runtime in manifest['runtime_views']:
        root=fresh();session=next(s for s in manifest['sessions'] if s['runtime']==runtime)
        write(root/'sessions'/session['session_id']/'HTTP_FAULT.json',dict(mode='timeout'))
        worker=worker_for(root,session)
        try:results=[outcome(lambda:worker.call('execute',root,session['session_id']))]
        finally:worker.close()
        for cold in range(2):
            worker=worker_for(root,session)
            try:
                worker.call('resume',root)
                results.append(outcome(lambda:worker.call('execute',root,session['session_id'])))
            finally:worker.close()
        value=counts(root)
        assert all(not result['ok'] for result in results) and value['states']=={'UNKNOWN':1} and value['requests']==1 and http_count(root)==1,(value,results)
        save('timeout',runtime=runtime,results=results,counts=value,http_calls=1)
    for mode in ('wrong_receipt_binding','missing_wire'):
        root=fresh();session=manifest['sessions'][0];worker=worker_for(root,session)
        try:
            result=outcome(lambda:worker._exchange(dict(op='execute',root=str(root),session_id=session['session_id'],fixture_fault='after_receipt')))
            assert not result['ok'] and worker.process.wait(timeout=5)==86
        finally:worker.close()
        if mode=='wrong_receipt_binding':
            path=next(root.glob('attempts/*/receipt.json'));value=read(path);value['binding']='other-session';write(path,value)
        else:
            paths=list(root.glob('attempts/guard-*.wire'));assert len(paths)==1;paths[0].unlink()
        worker=worker_for(root,session)
        try:
            result=outcome(lambda:worker.call('resume',root))
            egress=outcome(lambda:worker.call('execute',root,session['session_id']))
        finally:worker.close()
        value=counts(root)
        assert not result['ok'] and not egress['ok'] and value['states'].get('SUCCESS',0)==0 and value['requests']==1 and http_count(root)==1,(result,egress,value)
        save(mode,result=result,egress=egress,counts=value,http_calls=1)
    root=fresh();source_session=manifest['sessions'][0]
    target_session=next(s for s in manifest['sessions'] if s['runtime']==source_session['runtime'] and s['session_id']!=source_session['session_id'])
    worker=worker_for(root,source_session)
    try:worker.call('execute',root,source_session['session_id'])
    finally:worker.close()
    source_receipt=next(root.glob('attempts/*/receipt.json'))
    source_bytes=source_receipt.read_bytes()
    worker=worker_for(root,target_session)
    try:
        result=outcome(lambda:worker._exchange(dict(op='execute',root=str(root),session_id=target_session['session_id'],fixture_fault='after_receipt')))
        assert not result['ok'] and worker.process.wait(timeout=5)==86
    finally:worker.close()
    target_receipt=next(p for p in root.glob('attempts/*/receipt.json') if p!=source_receipt)
    target_receipt.write_bytes(source_bytes)
    worker=worker_for(root,target_session)
    try:
        result=outcome(lambda:worker.call('resume',root))
        egress=outcome(lambda:worker.call('execute',root,target_session['session_id']))
    finally:worker.close()
    value=counts(root)
    with sqlite3.connect((root/'registry.sqlite3').as_uri()+'?mode=ro',uri=True) as db:
        by_session=dict(db.execute('select session_id,state from attempts'))
    assert not result['ok'] and not egress['ok'] and by_session[source_session['session_id']]=='SUCCESS' and by_session[target_session['session_id']]!='SUCCESS' and value['requests']==2 and http_count(root)==2,(value,result,egress)
    save('cross_session_receipt',result=result,egress=egress,counts=value,by_session=by_session,http_calls=2)
    root=fresh();session=manifest['sessions'][0];workers=[worker_for(root,session) for _ in range(2)]
    try:
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda worker:outcome(lambda:worker.call('execute',root,session['session_id'])),workers))
        before=workers[0].call('status',root)
    finally:
        for worker in workers:worker.close()
    worker=worker_for(root,session)
    try:worker.call('resume',root);after=worker.call('status',root)
    finally:worker.close()
    value=counts(root)
    assert 1<=value['requests']<=2 and value['states']=={'SUCCESS':value['requests']} and len(value['native_ids'])==len(set(value['native_ids']))==value['requests']==http_count(root),(value,results)
    assert before['accounting']==after['accounting'] and before['sessions']==after['sessions'] and before['prefix_accounting']==after['prefix_accounting']
    assert len(after['prefix_cost_evidence'])==5 and sum(item['usage']['usage']['requests'] for item in after['prefix_accounting'].values())==10
    save('concurrent_cold_accounting',results=results,counts=value,accounting=after['accounting'],prefix_refs=5,prefix_requests=10,http_calls=http_count(root))
    return rows

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pristine',required=True,type=Path);parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();run(args.pristine,args.output)
