"""Read-only audit of the failed live run; recover known usage into a separate report."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/cm4-citation-p3-live-citation-065831-20261127'


def read(path):return json.loads(path.read_bytes())
def digest(raw):return sha256(raw).hexdigest()
def inventory():return {str(p.relative_to(RUN)):digest(p.read_bytes()) for p in RUN.rglob('*') if p.is_file()}


def main():
    before=inventory();m=read(RUN/'manifest.json');job=m['jobs'][0];folder=RUN/'jobs'/job['job_id']
    native=folder/'native';events=Ledger(native/'session').read();state=RunState(events)
    usage=state.usage();assert usage['requests']==13 and usage['retries']==0 and usage['unknown_receipts']==0
    assert state.in_flight is None and state.active_action and state.final is None
    stdout=next((native/'worker_logs').glob('run-*.stdout.log'));raw=stdout.read_bytes()
    lines=[line[len(b'P3_WORKER_RESULT='):] for line in raw.split(b'\n') if line.startswith(b'P3_WORKER_RESULT=')]
    assert len(lines)==1;worker=json.loads(lines[0].decode('ascii'))
    assert worker['error']['type']=='FileNotFoundError' and 'tokenizer.json' in worker['error']['message']
    try:raw.decode('utf-8')
    except UnicodeDecodeError:old_log_utf8_valid=False
    else:old_log_utf8_valid=True
    assert not old_log_utf8_valid
    rows=[];admissions=state.requests
    for request_id,receipt in state.receipts.items():
        admission=admissions[request_id];meta=receipt['transport_metadata']
        manifest=read(native/'session'/admission['cm_manifest_path'])
        assert fingerprint(manifest)==admission['cm_manifest_sha256']
        assert digest(admission['payload'].encode('utf-8'))==manifest['payload_sha256']
        assert fingerprint(manifest['schema'])==manifest['schema_sha256']
        assert receipt['status']=='success' and receipt['schema_validation']=='passed' and meta['finish_reason']=='stop'
        assert receipt['input_tokens']==admission['admitted_input_tokens']==meta['input_tokens']
        Draft202012Validator(manifest['schema']).validate(json.loads(receipt['raw_model_reply']))
        rows.append({'request_id':request_id,'call_id':meta['call_id'],'input_tokens':receipt['input_tokens'],
            'output_tokens':receipt['output_tokens'],'provider_latency_ms':receipt['provider_latency_ms'],
            'transport_elapsed_ms':receipt['transport_elapsed_ms'],'finish_reason':meta['finish_reason'],
            'action':receipt['action']['action'],'schema_validation':receipt['schema_validation']})
    assert sum(r['input_tokens'] for r in rows)==71825
    assert sum(r['output_tokens'] for r in rows)==2516
    assert usage['unknown_input_token_requests']==usage['unknown_output_token_requests']==usage['unknown_provider_latency_requests']==0
    assert worker['components']['embedding']['embedding_reservations']==0
    assert worker['components']['reranker']['admitted']==0
    outer=read(folder/'result.json');attempt=read(folder/'attempts/00001/native_result.json')
    assert outer['status']=='unknown' and attempt['error']['type']=='UnicodeDecodeError'
    after=inventory();assert before==after
    result={'status':'READ_ONLY_AUDIT_PASS','run_dir':str(RUN.relative_to(ROOT)),
        'outer_status_preserved':'unknown','active_action_preserved':True,'automatic_resume_allowed':False,
        'native_controller_provider_usage_known':True,'native_usage':usage,
        'known_cost_recovered_offline':{'input_tokens':71825,'output_tokens':2516,
                                      'latency_ms':usage['reported_provider_latency_ms']},
        'transport_elapsed_ms':usage['observed_transport_elapsed_ms'],
        'provider_requests':13,'action_starts':13,'action_results':sum(e['kind']=='action_result' for e in events),
        'action_counts':dict(Counter(r['action'] for r in rows)),
        'worker_error':worker['error'],'adapter_error':attempt['error'],'stdout_original_sha256':digest(raw),
        'native_coverage':worker['coverage'],
        'cp1252_human_log_with_valid_ascii_footer':True,'embedding_requests':0,'reranker_requests':0,
        'rows':rows,'namespace_unchanged':True,'new_provider_calls':0,
        'limits':'Known provider receipts recovered; host action13 interrupted and no full prediction. No resends, gold or historical receipt edits.'}
    (OUT/'failed_run_hashes.json').write_text(json.dumps(before,indent=2)+'\n',encoding='utf-8')
    (OUT/'failed_run_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','provider_requests','known_cost_recovered_offline','new_provider_calls','namespace_unchanged')}))


if __name__=='__main__':main()
