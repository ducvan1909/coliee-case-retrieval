"""Read-only actual compact-canary acceptance, retaining unknown parent usage."""
from hashlib import sha256
import json
from pathlib import Path
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/cjson2'
def read(path):return json.loads(path.read_bytes())
def digest(path):return sha256(path.read_bytes()).hexdigest()
def inventory(path):return {str(p.relative_to(path)):digest(p) for p in path.rglob('*') if p.is_file()}
def sealed(path):
    assert read(path.with_name(path.name+'.sha256.json'))=={'sha256':digest(path)},str(path)
    return read(path)
def save(name,obj):(OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def main():
    before=inventory(RUN);plan=sealed(RUN/'plan.json')
    for name,h in plan['pins'].items():assert digest(Path(name))==h,name
    for name,h in plan['files'].items():assert digest(RUN/name)==h,name
    admission=sealed(RUN/'admission.json');submission=sealed(RUN/'submission.json');result=sealed(RUN/'result.json')
    raw=sealed(RUN/'raw_provider_result.json');meta=sealed(RUN/'raw_text_metadata.json');text=(RUN/'raw_text.txt').read_bytes()
    assert plan['request_id']==admission['request_id']==submission['request_id']==result['request_id']==result['receipt']['request_id']
    assert submission['call_id']==result['receipt']['call_id']
    assert result['status']=='received_stop' and result['finish_reason']==raw['finish_reason']=='stop'
    assert result['schema_valid'] and not result['action_dispatched'] and result['receipt']['compact_json_policy_verified']
    assert result['cost']['input_tokens']==raw['input_tokens']==6717 and result['cost']['output_tokens']==raw['output_tokens']==166
    expected={'config':{'backend':'xgrammar','disable_any_whitespace':True},'xgrammar_version':'0.1.33',
              'deployment_source_sha256':'f75ce64a5c39a58660b0bcb8c64fc59f405a6a40207120a78efe09d9c22b887e'}
    assert raw['structured_outputs_policy']==result['receipt']['structured_outputs_policy']==expected
    assert digest(ROOT/'pipeline_v2/deployments/modal_qwen36_27b/app.py')==expected['deployment_source_sha256']
    assert raw['text'].encode()==text and sha256(text).hexdigest()==meta['sha256']
    assert digest(RUN/'raw_provider_result.json')==result['raw_provider_sha256']
    parsed=json.loads(text);Draft202012Validator(read(RUN/'schema.json')).validate(parsed)
    assert text.decode()==json.dumps(parsed,ensure_ascii=False) and b'\n' not in text and len(text)==450
    assert not text.decode()[len(text.decode().rstrip()):]
    old=read(ROOT/'pipeline_v2/reviews/cm4_citation_continuation_actual_20261128/audit.json')['aggregate']
    replacement=plan['replacement_authorization'];assert replacement['ag_reported_local_client_stopped'] is True
    for key in ('parent_inventory','recovery_inventory'):
        for p,h in replacement[key].items():assert digest(Path(p))==h,p
    cancel=sealed(ROOT/'cache/cjson1-recovery/cancel_result.json')
    assert cancel['cancel_api_acknowledged'] is True and cancel['terminal_cancellation_confirmed'] is False
    assert cancel['cost']==dict.fromkeys(('input_tokens','output_tokens','latency_ms')) and cancel['reservation_retained']==1
    histories=[('cache/p3c3','cm4_citation_p3_actual_20261128'),('cache/t68p1','cm4_citation_t68_probe_actual_20261128'),('cache/c3c1','cm4_citation_continuation_actual_20261128')]
    for directory,review in histories:assert inventory(ROOT/directory)==read(ROOT/'pipeline_v2/reviews'/review/'run_hashes.json')
    aggregate={'known_controller_requests_with_usage':139,'unknown_controller_submissions':1,
        'charged_controller_slots':140,'known_embedding_requests':2,'known_reranker_requests':1,
        'known_cost_floor':{'input_tokens':old['input_tokens']+6717,'output_tokens':old['output_tokens']+166,
                           'component_latency_ms':old['component_latency_ms']+result['cost']['latency_ms']},
        'unknown_cost':{'input_tokens':True,'output_tokens':True,'latency_ms':True},
        'unknown_call_reserved_input':6717,'unknown_call_reserved_output':1024,
        'remaining_controller_requests':60,'remaining_embedding_requests':14,'remaining_reranker_requests':7}
    assert aggregate['known_cost_floor']['input_tokens']==779428 and aggregate['known_cost_floor']['output_tokens']==28775
    assert before==inventory(RUN)
    audit={'status':'PASS_ACTUAL_COMPACT_CANARY_ONE_CALL','new_codex_provider_calls':0,
        'request_id':result['request_id'],'call_id':submission['call_id'],'actual_policy':expected,
        'input_tokens':6717,'output_tokens':166,'output_cap':1024,'finish_reason':'stop',
        'schema_valid':True,'raw_utf8_bytes':len(text),'raw_text_sha256':meta['sha256'],
        'raw_provider_result_sha256':result['raw_provider_sha256'],'newlines_in_text':0,
        'trailing_whitespace':0,'default_compact_json_matches':True,
        'reason_characters':len(parsed['args']['reason']),'diagnostic_action':parsed,'action_dispatched':False,
        'provider_latency_ms':result['cost']['latency_ms'],'observed_transport_elapsed_ms':result['observed_transport_elapsed_ms'],
        'startup_seconds':result['receipt']['startup_seconds'],'aggregate':aggregate,
        'cjson1_cancel_api_acknowledged':True,'cjson1_terminal_cancellation_confirmed':False,
        'cjson1_model_cost_unknown':True,'namespace_unchanged_during_audit':True,'histories_unchanged':True,
        'limits':'One actual compact policy canary only. No promise of all future completions, no semantic/gold/e2e acceptance; old cancelled-call usage remains unknown.'}
    save('audit.json',audit);save('run_hashes.json',before)
    print(json.dumps({k:audit[k] for k in ('status','output_tokens','trailing_whitespace','new_codex_provider_calls')}))

if __name__=='__main__':main()
