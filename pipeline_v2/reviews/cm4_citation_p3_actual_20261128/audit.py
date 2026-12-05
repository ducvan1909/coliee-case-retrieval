"""Offline receipt audit. Never submits, retries, recovers, or edits sealed runs."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_citation_p3 import core

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/p3c3'
PREVIOUS=ROOT/'pipeline_v2/reviews/cm4_citation_p3_pathfix_20261128'

def read(p): return json.loads(p.read_bytes())
def digest(p): return sha256(p.read_bytes()).hexdigest()
def inventory(p): return {str(f.relative_to(p)):digest(f) for f in p.rglob('*') if f.is_file()}
def save(name,value): (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def main():
    before=inventory(RUN);m=core.load_manifest(RUN);job=m['jobs'][0];folder=RUN/'jobs'/job['job_id'];native=folder/'native'
    outer=read(folder/'result.json');v=read(folder/'attempts/00001/native_result.json')
    events=Ledger(native/'session').read();state=RunState(events);usage=state.usage()
    assert outer['status']==v['status']=='failure' and not v['safe_to_resume']
    assert state.final['stop_reason']=='failure' and state.final['stop_detail']=='transport_error'
    assert not state.in_flight and not state.active_action and not any(v['unknown_cost'].values())
    assert usage['requests']==68 and usage['actions']==64 and usage['retries']==0
    rows=[]
    for request_id,receipt in state.receipts.items():
        admission=state.requests[request_id];meta=receipt['transport_metadata'];manifest=read(native/'session'/admission['cm_manifest_path'])
        assert fingerprint(manifest)==admission['cm_manifest_sha256']
        assert sha256(admission['payload'].encode()).hexdigest()==manifest['payload_sha256']
        assert admission['admitted_input_tokens']==receipt['input_tokens']==meta['input_tokens']==meta['expected_input_tokens']
        assert manifest['schema_sha256']==fingerprint(manifest['schema'])
        if receipt['raw_model_reply'] is not None:
            assert receipt['schema_validation']=='passed' and meta['finish_reason']=='stop'
            Draft202012Validator(manifest['schema']).validate(json.loads(receipt['raw_model_reply']))
        rows.append({k:receipt.get(k) for k in ('request_id','status','error','input_tokens','output_tokens','provider_latency_ms','transport_elapsed_ms','schema_validation')}|{'call_id':meta['call_id'],'finish_reason':meta['finish_reason'],'profile':meta['prompt_profile_id']})
    assert Counter(r['status'] for r in rows)=={'success':64,'malformed':3,'error':1}
    last_id=list(state.receipts)[-1];last=state.receipts[last_id];admission=state.requests[last_id]
    assert last['error']=='modal_incomplete_generation' and last['output_tokens']==1024
    assert last['transport_metadata']['finish_reason']=='length' and last['raw_model_reply'] is None and last['action'] is None
    assert not any(e['kind']=='action_started' and e.get('request_id')==last_id for e in events)
    assert all(e['status']=='success' for e in events if e['kind']=='action_result')
    ctx=next(e['cm_context'] for e in reversed(events) if e.get('cm_context'))
    conclusions=[c for group in ctx['candidate_conclusions'].values() for c in group.values()]
    assert len(conclusions)==5 and Counter(c['citation_relation'] for c in conclusions)=={'cites_B':1,'cites_other':2,'unresolved':2}
    assert state.final['prediction']==['004268.txt'] and len(state.final['approved_source_need_ids'])==28
    coverage=state.final['source_survey']['coverage'];assert coverage['assessed_bytes']==coverage['total_bytes']==21403 and coverage['unassessed_bytes']==0
    embedding=v['components']['embedding'];rank=v['components']['reranker']
    assert embedding['model_requests']==1 and embedding['input_tokens']==97 and rank['admitted']==rank['completed']==1
    assert rank['known_input_tokens']==24498 and rank['known_padded_input_tokens']==33316 and rank['unknown_reservations']==rank['unaccounted_admissions']==0
    search=embedding['search_receipts'][0];diag=native/search['diagnostic_path']
    assert search['status']=='success' and search['diagnostic_status']=='saved' and digest(diag)==search['diagnostic_sha256']
    reservations=list((native/'reranker').glob('*/budget_reservation.json'));assert len(reservations)==1
    rf=reservations[0].parent;rr=read(rf/'result.json');assert all((rf/n).is_file() for n in ('admission.json','submission.json','result.json'))
    io=[{'path':str(p.relative_to(RUN)),'utf16_units':len(str(p.resolve()).encode('utf-16-le'))//2,'sha256':digest(p)} for p in (diag,reservations[0],rf/'result.json')]
    assert max(x['utf16_units'] for x in io)<260
    snapshot_counts={}
    for root,pins in [('solver_snapshot',m['solver_snapshot']),('baseline_snapshot',m['baseline_snapshot_ref']['files'])]:
        assert {k.replace('\\','/'):v for k,v in inventory(RUN/root).items()}==pins;snapshot_counts[root]=len(pins)
    old_runs=[('cache/cm4-citation-p3-live-citation-065831-20261127',ROOT/'pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/failed_run_hashes.json'),('cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127',PREVIOUS/'run_hashes.json')]
    for path,pins in old_runs: assert inventory(ROOT/path)==read(pins)
    prior=read(PREVIOUS/'audit.json');first=read(ROOT/'pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/failed_run_audit.json')
    assert len({r['call_id'] for r in first['rows']+prior['controller_rows']+rows})==136
    aggregate={'physical_attempts':3,'logical_query_arm_count':1,'controller_requests':136,'embedding_requests':2,'reranker_requests':1,'input_tokens':prior['aggregate']['input_tokens']+v['cost']['input_tokens'],'output_tokens':prior['aggregate']['output_tokens']+v['cost']['output_tokens'],'latency_ms_controller_provider_plus_embedding_rpc_plus_reranker_elapsed':prior['aggregate']['latency_ms_controller_provider_plus_embedding_rpc']+v['cost']['latency_ms']}
    assert aggregate['input_tokens']==759277 and aggregate['output_tokens']==27355
    assert before==inventory(RUN)
    refs={r for c in conclusions for role in ('a_refs','b_refs','identity_refs') for r in c[role]}
    assert refs<=state.catalog.keys()
    report={'status':'READ_ONLY_ACTUAL_P3_AUDIT_PASS','new_provider_calls':0,'run_status':v['status'],'safe_to_resume':False,'whole_case_complete':False,'stop':state.final,'controller_usage':usage,'controller_rows':rows,'components':v['components'],'run_cost':v['cost'],'aggregate':aggregate,'actions':dict(Counter(e['action']['action'] for e in events if e['kind']=='action_started')),'actual_files':io,'snapshot_files':snapshot_counts,'historical_namespaces_unchanged':[361,425],'run_namespace_unchanged':True,'schema_valid_responses':67,'input_parity_passed':68,'truncated_response_executed':False,'candidate_conclusions':conclusions,'semantic_labels_are_model_judgments_not_gold':True,'remaining_candidates':4,'remaining_search_needs':28,'remaining_original_request_allowance':{'controller':64,'embedding':14,'reranker':7},'new_namespace_prepared':False}
    save('audit.json',report);save('run_hashes.json',before)
    save('failed_request.json',{'admission':admission,'receipt':last,'manifest':read(native/'session'/admission['cm_manifest_path']),'raw_incomplete_output_available':False,'executed':False})
    save('citation_provenance.json',{'conclusions':conclusions,'source_catalog':{r:state.catalog[r] for r in sorted(refs)},'gold_used':False,'semantic_adjudication':'not_performed'})
    print(json.dumps({k:report[k] for k in ('status','aggregate','schema_valid_responses','input_parity_passed','remaining_candidates','remaining_search_needs','new_provider_calls')}))

if __name__=='__main__': main()
