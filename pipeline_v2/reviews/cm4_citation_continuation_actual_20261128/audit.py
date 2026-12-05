"""Read-only actual continuation audit; counterfactual JSON is never dispatched."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_citation_p3 import core,continuation
from pipeline_v2.experiments.cm4_citation_p3.runner import _read_sealed

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/c3c1'
def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()
def inventory(p):return {str(f.relative_to(p)):digest(f) for f in p.rglob('*') if f.is_file()}
def save(name,obj):(OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def main():
    before=inventory(RUN)
    m=core.load_manifest(RUN,allow_infrastructure_drift=True);folder=RUN/'jobs'/m['jobs'][0]['job_id'];native=folder/'native'
    spec=read(folder/'spec.json');continuation.verify_pins(spec['continuation']['parent_pins'])
    continuation.validate_child_inherited_artifacts(spec)
    outer=_read_sealed(folder/'result.json');v=_read_sealed(folder/'attempts/00001/native_result.json')
    events=Ledger(native/'session').read();state=RunState(events);last=state.last_receipt;a=state.requests[last['request_id']]
    seed=read(folder/'seed_events.json');assert events[1:265]==seed[1:]
    assert len(events)==268 and events[-1]['kind']=='run_stopped' and events[-2]==last
    assert not state.in_flight and not state.active_action and not state.pending_action
    assert state.final['stop_reason']=='failure' and last['error']=='modal_incomplete_generation'
    assert last['status']=='error' and last['output_tokens']==1024 and last['input_tokens']==6717
    assert last['action'] is None and last['raw_model_reply'] is None and last['schema_validation'] is None
    assert not any(e['kind']=='action_started' and e['request_id']==last['request_id'] for e in events)
    assert v['status']==outer['status']=='failure' and not v['safe_to_resume'] and not any(v['unknown_cost'].values())
    assert v['components']['controller']['requests']==1 and v['components']['controller']['actions']==0
    assert v['components']['embedding']['model_requests']==v['components']['reranker']['admitted']==0
    assert v['cumulative_native_components']['controller']['requests']==69 and state.usage()['actions']==64
    manifest=read(native/'session'/a['cm_manifest_path']);assert fingerprint(manifest)==a['cm_manifest_sha256']
    assert sha256(a['payload'].encode()).hexdigest()==manifest['payload_sha256']
    rawdir=native/'raw_requests'/last['request_id'];raw=_read_sealed(rawdir/'provider_result.json')
    for name in ('attempt.json','submission.json','capture.json'):_read_sealed(rawdir/name)
    capture=read(rawdir/'capture.json');text=(rawdir/'text.txt').read_bytes();assert raw['text'].encode()==text
    assert capture['text_sha256']==sha256(text).hexdigest() and capture['provider_result_sha256']==digest(rawdir/'provider_result.json')
    assert raw['finish_reason']=='length' and raw['output_tokens']==1024 and raw['input_tokens']==6717
    text=text.decode();prefix=text.rstrip();tail=text[len(prefix):]
    assert len(prefix)==463 and len(tail)==2559 and Counter(tail)=={'\n':1706,' ':853}
    parse_error=None
    try:json.loads(text)
    except json.JSONDecodeError as exc:parse_error={'message':exc.msg,'pos':exc.pos,'line':exc.lineno,'column':exc.colno}
    assert parse_error and parse_error['pos']==3022
    # Forensic counterfactual only: no repaired action is submitted to any engine.
    hypothetical=json.loads(prefix+'}');Draft202012Validator(manifest['schema']).validate(hypothetical)
    assert len(hypothetical['args']['reason'])==240
    old=read(ROOT/'pipeline_v2/reviews/cm4_citation_t68_probe_actual_20261128/audit.json')['aggregate']
    aggregate={'controller_requests':138,'embedding_requests':2,'reranker_requests':1,
        'input_tokens':old['input_tokens']+v['cost']['input_tokens'],
        'output_tokens':old['output_tokens']+v['cost']['output_tokens'],
        'component_latency_ms':old['component_latency_ms']+v['cost']['latency_ms'],
        'remaining_controller_requests':62,'remaining_embedding_requests':14,'remaining_reranker_requests':7}
    assert aggregate['input_tokens']==772711 and aggregate['output_tokens']==28609
    coverage=v['coverage'];assert coverage['source_survey']['coverage']['assessed_bytes']==21403
    assert coverage['citation_review']['citation_decisions']==5 and v['prediction']==['004268.txt']
    assert coverage['native']['query_candidate_pairs']==9 and len(state.final['approved_source_need_ids'])==28
    for path,pins in [('cache/p3c3','cm4_citation_p3_actual_20261128'),('cache/t68p1','cm4_citation_t68_probe_actual_20261128')]:
        assert inventory(ROOT/path)==read(ROOT/'pipeline_v2/reviews'/pins/'run_hashes.json')
    assert before==inventory(RUN)
    result={'status':'READ_ONLY_CONTINUATION_ACTUAL_AUDIT_PASS','new_codex_provider_calls':0,
        'request_id':last['request_id'],'call_id':last['transport_metadata']['call_id'],
        'fresh_cost':v['cost'],'fresh_components':v['components'],'aggregate':aggregate,
        'raw_text_sha256':capture['text_sha256'],'text_characters':len(text),'prefix_characters':len(prefix),
        'whitespace_tail_characters':len(tail),'whitespace_tail_counts':dict(Counter(tail)),
        'parse_error':parse_error,'counterfactual_one_closing_brace_schema_valid':True,
        'counterfactual_is_not_a_recovered_action':True,'truncated_action_executed':False,
        'native_actions_preserved':64,'decisions_preserved':5,'survey_bytes_preserved':21403,
        'remaining_search_needs':28,'remaining_candidates':4,'historical_p3c3_and_probe_unchanged':True,
        'namespace_unchanged':True,'limits':'Observed whitespace suffix while root JSON remains unclosed; decoder/XGrammar implementation root cause not independently reproduced. No semantic adjudication.'}
    save('audit.json',result);save('run_hashes.json',before)
    save('failed_request.json',{'admission':a,'receipt':last,'manifest':manifest,
        'raw_capture_path':str(rawdir.relative_to(ROOT)),'raw_capture':capture,'raw_output_available':True,'executed':False})
    print(json.dumps({'status':result['status'],'aggregate':aggregate,'prefix':len(prefix),'whitespace_tail':len(tail),'namespace_unchanged':True}))

if __name__=='__main__':main()
