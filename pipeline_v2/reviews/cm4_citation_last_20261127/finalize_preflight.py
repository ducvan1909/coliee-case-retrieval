"""Freeze last-trial preflight and verify history locally, without provider access."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_citation_last import live, evidence
from pipeline_v2.experiments.cm4_citation_p3 import core as p3

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/cm4-citation-last-auto-20261127'


def read(path): return json.loads(path.read_bytes())
def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    checks=read(OUT/'local_validation.json')
    assert checks['passed'] and checks['code_binding_stable'] and checks['code_binding']==live.binding()
    path=read(OUT/'path_preflight.json')
    assert path['scope']['experiment_review_complete']
    samples=path['samples'];assert len(samples)==24 and max(s['input_tokens'] for s in samples)<=8500
    transport=ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',
        remote_factory=lambda:(_ for _ in ()).throw(AssertionError('Provider forbidden')),wait_seconds=None)
    final_samples=[];verified_rows=0
    for sample in samples:
        if sample['action']['action']!='conclude_candidate': continue
        body=sample['body'];assert 'automatic_evidence' in body['m6']
        assert not {'evaluation_criteria','binary_gold'} & set(body)
        for row in body['excerpts']:
            raw=(ROOT/'data/task1_train_files_2026/cases'/row['case_id']).read_bytes()
            assert raw[slice(*row['span_bytes'])]==row['text'].encode('utf-8')
            verified_rows+=1
        action=json.loads(json.dumps(sample['action']))
        action['args']['reason']=('Literal source context must identify the cited authority. '*5)[:240]
        output_tokens=len(transport._tokenizer.encode(encode(action).decode(),add_special_tokens=False).ids)
        assert output_tokens<=1024
        final_samples.append({'case_id':body['m6']['cm_context']['candidate_id'],
            'input_tokens':sample['input_tokens'],'output_sample_tokens':output_tokens,
            'model_body_sha256':sha256(encode(body)).hexdigest()})
    assert len(final_samples)==6
    save('token_preflight.json',{'status':'PASS_LOCAL_FROZEN_TOKENIZER','new_provider_calls':0,
        'payloads':len(samples),'input_min':min(s['input_tokens'] for s in samples),
        'input_max':max(s['input_tokens'] for s in samples),'profiles':dict(Counter(s['profile'] for s in samples)),
        'final_payloads':6,'final_samples':final_samples,'final_source_rows_checked':verified_rows,
        'output_sample_max':max(s['output_sample_tokens'] for s in final_samples),
        'limits':'Scripted path only; no remote decoder/completion or semantic quality claim.'})
    historical=read(ROOT/'pipeline_v2/reviews/cm4_citation_p2_followup_20261127/historical_namespace_hashes.json')
    prior=ROOT/'cache/cm4-citation-p2-phase-context-20261127'
    hashes=read(ROOT/'pipeline_v2/reviews/cm4_citation_p2_followup_results_20261127/namespace_hashes.json')
    historical[str(prior)]={str((ROOT/name).relative_to(prior)):value for name,value in hashes.items()}
    for name,expected in historical.items():
        base=Path(name);actual={str(p.relative_to(base)):sha256(p.read_bytes()).hexdigest() for p in base.rglob('*') if p.is_file()}
        assert actual==expected,('Historical bytes changed',name)
    save('historical_namespace_hashes.json',historical)
    p3_dir=ROOT/'cache/cm4-citation-p3-infrastructure-draft-v2-20261127'
    draft=p3.inspect(p3_dir)
    assert len(draft['records'])==20 and all(row['status']=='planned' for row in draft['records'])
    def forbidden(): raise AssertionError('No provider lookup in prepare')
    class LocalOnly(ModalQwenTransport):
        def __init__(self,*args,**kwargs): super().__init__(*args,**kwargs,remote_factory=forbidden)
    if not RUN.exists():
        with patch.object(live,'ModalQwenTransport',LocalOnly): live.prepare(ROOT,RUN)
    plan,snapshot=live.load_prepared(RUN)
    assert plan['code_binding']==checks['code_binding']
    state=RunState(Ledger(RUN/'session').read())
    assert state.usage()['requests']==0 and not state.delivered and state.final is None
    assert not state.in_flight and not state.pending_action and not state.active_action
    assert snapshot['survey']==read(RUN/'full_import.json')['survey']
    save('preflight_validation.json',{'status':'READY_FOR_AG_LAST_DIAGNOSTIC','run_dir':str(RUN.relative_to(ROOT)),
        'provider_requests':0,'raw_delivered_refs':0,'pairs':snapshot['experiment_scope']['pairs'],
        'out_of_scope_permits':52,'out_of_scope_pairs':284,'full_closure_unchanged':True,
        'first_input_tokens':read(RUN/'preview.json')['input_tokens'],'input_cap':8500,'output_cap':1024,
        'request_limit':plan['request_limit'],'controller':plan['controller'],
        'automatic_evidence_policy':evidence.VERSION,'fixed_packet_no_extra_read_tools':True,
        'evaluation_criteria_sha256':sha256((OUT/'evaluation_criteria.json').read_bytes()).hexdigest(),
        'historical_namespaces_byte_unchanged':len(historical),'p3_planned_jobs_unchanged':20,
        'code_binding':live.binding(),'plan_sha256':sha256((RUN/'plan.json').read_bytes()).hexdigest(),
        'independent_final_review':'unavailable_tester_usage_limit; Main executed tests',
        'actual_model_and_remote_decoder':'not_run_AG_required','semantic_acceptance':'not_established'})
    print(json.dumps({'status':'READY_FOR_AG','tests':checks['tests'],'scripted_payloads':24,
        'input_max':max(s['input_tokens'] for s in samples),'pairs':6,'provider_requests':0,
        'historical_namespaces_unchanged':len(historical)}))


if __name__=='__main__':main()
