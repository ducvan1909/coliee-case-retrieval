"""Compare sealed deployed budget guard with read-once fix on real admissions."""
import ast
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tarfile
from time import perf_counter
from types import SimpleNamespace
from statistics import median

from pipeline_v2.agent_harness.contracts import Budget
from pipeline_v2.experiments.cm4_citation_p3.controller_budget import _usage_reason
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import StateView

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent


def benchmark():
    bundle=ROOT/'cache/g272co';manifest=read_json(bundle/'manifest.json')
    name='pipeline_v2/experiments/cm4_citation_p3/controller_budget.py'
    with tarfile.open(bundle/'overlay.tar')as archive:raw=archive.extractfile(name).read()
    from hashlib import sha256
    if sha256(raw).hexdigest()!=manifest['code'][name]:raise ValueError('Deployed source hash differs')
    node=next(n for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)and n.name=='_usage_reason')
    namespace={};exec(compile(ast.Module(body=[node],type_ignores=[]),'<sealed-deployed-guard>','exec'),namespace)
    old=namespace['_usage_reason'];requests={};receipts={}
    path=ROOT/'cache/g272/restored/work/native/session/events.sqlite3'
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True))as db:
        for(body,)in db.execute('SELECT record FROM events ORDER BY seq'):
            data=body if isinstance(body,bytes)else body.encode()
            if b'"kind":"request_admitted"'not in data and b'"kind":"request_result"'not in data and b'"kind":"request_reconciled"'not in data:continue
            event=json.loads(data)
            if event['kind']=='request_admitted':requests[event['request_id']]=event
            elif event['kind']in ('request_result','request_reconciled'):receipts[event['request_id']]=event
    if len(requests)!=515:raise ValueError('Actual source admission count differs')
    spec=read_json(ROOT/'cache/g272/restored/work/cloud-spec.json');budget=Budget(**spec['controller_budget'])
    rows=[]
    for count in (100,300,515):
        keys=list(requests)[:count];req={key:requests[key]for key in keys};rec={key:receipts[key]for key in keys if key in receipts}
        usage={'requests':count,'actions':count-6,'charged_input_tokens':2296777,'charged_output_tokens':52664,
            'unknown_receipts':1,'unresolved_unknown_receipts':0,'unknown_input_token_requests':1,
            'unresolved_unknown_input_token_requests':0,'unknown_output_token_requests':1,
            'unresolved_unknown_output_token_requests':0,'unknown_provider_latency_requests':1,
            'unresolved_unknown_provider_latency_requests':0}
        state=SimpleNamespace(requests=req,receipts=rec,in_flight=None,active_action=None,usage=lambda:dict(usage))
        runtime=SimpleNamespace(state=state,generation=0,valid=True);view=StateView(runtime)
        times={'old':[],'fixed':[]};outcomes=[]
        for label,function in (('old',old),('fixed',_usage_reason)):
            for _ in range(3):
                begin=perf_counter();reason=function(view,budget,next_input=0,next_output=0)
                times[label].append(perf_counter()-begin);outcomes.append(reason)
        if len(set(outcomes))!=1:raise ValueError('Guard decision changed')
        row={'requests':count,'receipts':len(rec),'old_seconds':times['old'],'fixed_seconds':times['fixed'],
            'old_median_seconds':median(times['old']),'fixed_median_seconds':median(times['fixed']),
            'same_reason':outcomes[0],'request_collection_reads_old':len(rec),'request_collection_reads_fixed':1}
        rows.append(row);print(json.dumps(row),flush=True)
    return {'status':'PASS_ACTUAL_GEN272_ADMISSIONS_LOCAL_STATEVIEW_GUARD_BENCHMARK',
        'deployed_guard_sha256':manifest['code'][name],'fixed_guard_sha256':digest(ROOT/name),
        'source_db_sha256':'55944c44aae1a8a90275267051eed23a64d9c76e146b62e53d73e8df3f5cbcd1',
        'rows':rows,'limits':'Real archived admissions through gen272, local StateView; not whole solver, CPU cloud or614-request terminal benchmark.',
        'new_provider_calls':0,'source_modified':False}


if __name__=='__main__':write_once(DIRECTORY/'budget-benchmark.json',benchmark())
