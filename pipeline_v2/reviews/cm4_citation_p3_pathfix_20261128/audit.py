"""Read-only MAX_PATH failure/cumulative provider audit; never resumes a run."""
from hashlib import sha256
from collections import Counter
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127'
FIRST=ROOT/'cache/cm4-citation-p3-live-citation-065831-20261127'


def read(path):return json.loads(path.read_bytes())
def digest(path):return sha256(path.read_bytes()).hexdigest()
def inventory(directory):return {str(p.relative_to(directory)):digest(p) for p in directory.rglob('*') if p.is_file()}


def main():
    before=inventory(RUN);first_before=inventory(FIRST)
    assert first_before==read(ROOT/'pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/failed_run_hashes.json')
    m=read(RUN/'manifest.json');job=m['jobs'][0];folder=RUN/'jobs'/job['job_id'];native=folder/'native'
    value=read(folder/'attempts/00001/native_result.json');outer=read(folder/'result.json')
    events=Ledger(native/'session').read();state=RunState(events);usage=state.usage()
    assert state.final['stop_reason']=='failure' and state.final['stop_detail']=='FileNotFoundError'
    assert not state.in_flight and not state.active_action
    assert usage['requests']==55 and usage['retries']==0
    assert usage['reported_input_tokens']==304796 and usage['reported_output_tokens']==11293
    assert not any(value['unknown_cost'].values()) and outer['status']=='failure'
    rows=[]
    for request_id,receipt in state.receipts.items():
        admission=state.requests[request_id];meta=receipt['transport_metadata']
        manifest=read(native/'session'/admission['cm_manifest_path'])
        assert fingerprint(manifest)==admission['cm_manifest_sha256']
        assert sha256(admission['payload'].encode('utf-8')).hexdigest()==manifest['payload_sha256']
        assert meta['finish_reason']=='stop' and receipt['schema_validation']=='passed'
        assert admission['admitted_input_tokens']==receipt['input_tokens']==meta['input_tokens']
        Draft202012Validator(manifest['schema']).validate(json.loads(receipt['raw_model_reply']))
        rows.append({'request_id':request_id,'call_id':meta['call_id'],'status':receipt['status'],
            'error':receipt.get('error'),'input_tokens':receipt['input_tokens'],'output_tokens':receipt['output_tokens'],
            'provider_latency_ms':receipt['provider_latency_ms'],'transport_elapsed_ms':receipt['transport_elapsed_ms'],
            'finish_reason':'stop','schema_validation':'passed'})
    assert Counter(r['status'] for r in rows)=={'success':52,'malformed':3}
    embedding=value['components']['embedding'];rank=value['components']['reranker']
    assert embedding['model_requests']==1 and embedding['input_tokens']==97 and embedding['unknown_receipt_attempts']==0
    assert embedding['search_receipts'][0]['status']=='success' and embedding['search_receipts'][0]['diagnostic_status']=='missing'
    assert rank['admitted']==rank['budget_reserved_requests']==rank['completed']==0
    assert outer['cost']['input_tokens']==304893 and outer['cost']['output_tokens']==11293
    context=next(e['cm_context'] for e in reversed(events) if e.get('cm_context'))
    survey=context['survey'];assert survey['phase']=='retrieval' and survey['completion']
    permits=state.final['approved_source_need_ids'];assert len(permits)==29
    first_audit=read(ROOT/'pipeline_v2/reviews/cm4_citation_p3_live_failurefix_20261127/failed_run_audit.json')
    calls={r['call_id'] for r in first_audit['rows']+rows};assert len(calls)==68
    aggregate={'physical_attempts':2,'logical_query_arm_count':1,'controller_requests':68,'embedding_requests':1,
        'reranker_requests':0,'input_tokens':first_audit['known_cost_recovered_offline']['input_tokens']+outer['cost']['input_tokens'],
        'output_tokens':2516+outer['cost']['output_tokens'],
        'latency_ms_controller_provider_plus_embedding_rpc':first_audit['known_cost_recovered_offline']['latency_ms']+outer['cost']['latency_ms']}
    assert aggregate['input_tokens']==376718 and aggregate['output_tokens']==13809
    assert before==inventory(RUN) and first_before==inventory(FIRST)
    report={'status':'READ_ONLY_AUDIT_PASS','run_dir':str(RUN.relative_to(ROOT)),
        'new_attempt_controller_usage':usage,'new_attempt_embedding_usage':embedding,'new_attempt_reranker_usage':rank,
        'new_attempt_cost':outer['cost'],'aggregate':aggregate,'controller_rows':rows,
        'schema_finish_input_parity_passed':55,'malformed_semantic_survey_batches':3,
        'outer_failure_terminal':True,'automatic_resume_allowed':False,'new_provider_calls':0,
        'approved_search_needs':29,'survey_coverage':state.final['source_survey']['coverage'],
        'diagnostic_missing_is_not_embedding_failure':True,'parent_namespaces_unchanged':True,
        'reuse_limit':'Existing review replay is restricted to021095 and completed frozen retrieval; it cannot import this065831survey-only checkpoint as-is.',
        'limits':'Runtime failure before reranker/candidate decisions, not full-case or semantic/F1 output.'}
    (OUT/'run_hashes.json').write_text(json.dumps(before,indent=2)+'\n',encoding='utf-8')
    (OUT/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    # Preserve useful accepted work separately; no runtime consumes this export yet.
    (OUT/'survey_checkpoint.json').write_text(json.dumps({'query_id':job['query_id'],'source_hash':m['source_hashes'][job['query_id']],
        'parent_run':str(RUN.relative_to(ROOT)),'parent_manifest_sha256':digest(RUN/'manifest.json'),
        'survey':survey,'source_gate':context['source_gate'],'anchor_drafts':context.get('anchor_drafts',{}),
        'approved_ids':permits,'imported_into_new_run':False},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':report['status'],'aggregate':aggregate,'parent_namespaces_unchanged':True}))


if __name__=='__main__':main()
