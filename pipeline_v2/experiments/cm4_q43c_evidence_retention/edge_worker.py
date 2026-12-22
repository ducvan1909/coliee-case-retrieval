"""Native partial packet construction before freeze; no admission or HTTP."""
import json,sys,socket,time,hashlib,importlib.util,traceback,shutil
from pathlib import Path
from copy import deepcopy
value=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'));output=Path(sys.argv[2]);spec=value['spec'];root=Path(value['edge_root']);sys.path.insert(0,value['code_view']);blocked=[]
def deny(*args,**kwargs):blocked.append('NETWORK_ATTEMPT');raise RuntimeError('Q43C_EDGE_NETWORK_FORBIDDEN')
socket.socket.connect=deny;socket.socket.connect_ex=deny;socket.getaddrinfo=deny;socket.create_connection=deny
started=time.perf_counter();cpu=time.process_time();result=dict(classification='FORCED_NATIVE_WINDOW_PROPOSAL_NOT_ADAPTIVE_SELECTION',HTTP_calls=0,admissions=0,delivery='NOT_ATTEMPTED',cite_authority='UNKNOWN_NO_NEW_RECEIPT_OR_GATE_TRANSITION',cases=[])
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def write(path,data):Path(path).write_text(json.dumps(data,sort_keys=True,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
try:
    import requests
    requests.Session.send=deny
    from pipeline_v2.agent_harness.ledger import Ledger
    from pipeline_v2.agent_harness.contracts import fingerprint
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import native_factory
    from pipeline_v2.experiments.context_manager_v2 import passage_review,query_review
    module_spec=importlib.util.spec_from_file_location('edge_coverage',Path(__file__).with_name('coverage.py'));coverage=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(coverage)
    pilot=Path(spec['pilot_root']);source=pilot/'sessions'/spec['session_id'];directory=root/'fixture';directory.mkdir()
    for name in ('mapping.json','PLAN.json'):shutil.copyfile(source/name,directory/name)
    prefix=value['prefix'];(directory/'prefix.jsonl').write_text(''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in prefix),encoding='utf-8')
    with Ledger(directory/'native').writer() as db:
        for e in prefix:db.execute('INSERT INTO events(seq,record) VALUES (?,?)',(e['seq'],json.dumps({k:v for k,v in e.items() if k!='seq'},ensure_ascii=False)))
        db.commit()
    session=next(s for s in read(pilot/'MANIFEST.json')['sessions'] if s['session_id']==spec['session_id']);request=read(spec['q43_request_path']);original=read(pilot/'attempts'/spec['attempt_id']/'prepared.json');target=dict(case_id=request['source']['case_id'],source_hash=request['source']['source_hash'],span_bytes=value['expected_offered_span'],ref='required_offer');required=original['manifest']['excerpts']+[target]
    with native_factory.build(Path(spec['assets_root']),directory,read(source/'PLAN.json'),session,read(source/'observation.json')) as (engine,transport):
        state=engine.state();context=engine.context();query=query_review.active(engine._events(),context);head=fingerprint(engine._events())
        if (context.get('passage_session',{}).get('extra_target') or {}).get('span_bytes')!=target['span_bytes']:raise ValueError('Prefix does not end after bounded target read')
        for byte_limit in (5000,180):
            call=time.perf_counter();local_context=deepcopy(context)
            payload,schema,handles,rows=passage_review.compile_view(engine,state,local_context,query,byte_limit)
            wire,wire_schema,aliases,tokens,frozen=engine._fit_review_payload(payload,schema)
            matching=[row for row in rows if row['case_id']==target['case_id'] and row['source_hash']==target['source_hash']]
            missing=coverage.compare([target],matching)['missing_unique_bytes'];guard=coverage.compare(required,rows)
            result['cases'].append(dict(byte_limit=byte_limit,native_compiled_canonical_rows=[{k:r[k] for k in ('case_id','source_hash','span_bytes','ref')} for r in rows],target_missing_bytes=missing,target_status='FULL' if missing==0 else 'PARTIAL' if missing<target['span_bytes'][1]-target['span_bytes'][0] else 'ABSENT',native_input_tokens=tokens,protected_coverage=guard,C_pre_admission_result='ACCEPTABLE_SOURCE_COVERAGE_ONLY' if guard['preserved'] else 'EXPLICIT_PROTECTED_EVIDENCE_CONFLICT_NO_ADMISSION',fitted_wire_sha256=fingerprint(wire),fitted_schema_sha256=fingerprint(wire_schema),wall_seconds=time.perf_counter()-call))
            write(root/('NATIVE_PACKET_'+str(byte_limit)+'.json'),dict(payload=wire,schema=wire_schema,spec=frozen))
            if fingerprint(engine._events())!=head:raise ValueError('Read-only edge mutated native ledger')
        result['ledger_unchanged']=True;result['historical_caps']=dict(input=engine.harness.budget.max_payload_tokens,output=engine.harness.budget.max_output_tokens)
except BaseException as error:result['blocker']=dict(type=type(error).__name__,detail=str(error),traceback=traceback.format_exc()[-3000:])
result.update(blocked_network_attempts=len(blocked),wall_seconds=time.perf_counter()-started,cpu_seconds=time.process_time()-cpu)
write(output,result)
