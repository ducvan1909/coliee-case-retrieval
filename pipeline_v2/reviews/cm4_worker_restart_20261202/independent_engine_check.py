"""Independent reviewer recipe: real Engine/tokenizer, local Delta restore only.

Synthetic source A checks mechanics, not legal quality or actual gen412 recovery.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from hashlib import sha256
import json
import socket
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport,MODEL,MODEL_REVISION,VLLM_VERSION
from pipeline_v2.agent_harness.contracts import fingerprint,encode
from pipeline_v2.experiments.context_manager_v2 import engine as em
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fx
from pipeline_v2.experiments.context_manager_v2.tests.test_survey_streaming import negative
from pipeline_v2.tests.test_m6_adaptive import source
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal,UnknownEffectError
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_citation_p3.raw_capture import _sealed,VERSION as RAW_VERSION
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.checkpoint_tracking import Registry,activate


def main():
    expected=read_json(ROOT/'cache/sbr1e/restored/work/cloud-spec.json')['expected_structured_outputs_policy']
    blocked=[]
    def no_network(*a,**kw):
        blocked.append(True)
        raise AssertionError('No network')
    with patch.object(socket.socket,'connect',no_network),patch.object(socket.socket,'connect_ex',no_network):
        transport=ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',wait_seconds=None)
        policy=InputPolicy(transport,catalog_profile='compact_catalog_v1',
            instruction_profile='phase_instructions_v1',survey_completion_policy='model_controlled_v1')
        RealEngine=em.Engine
        def scenario(kind):
            with TemporaryDirectory(prefix='rt',dir=ROOT/'cache')as td:
                base=Path(td);work=base/'w';work.mkdir()
                tools=fx.PassageTools();tools.a=source('A','A factual statement.')
                tools.query_paragraphs=({'handle':'p000001','span_bytes':[0,len(tools.a.text.encode())]},)
                def build(*a,**kw):
                    kw.update(count_tokens=transport.count_tokens,input_policy=policy,
                        survey_completion_policy='model_controlled_v1')
                    return RealEngine(*a,**kw)
                def make(w):
                    with patch.object(fx,'Engine',side_effect=build):
                        engine,_=fx.PassageReviewTests().make_engine(w/'native/session',tools=tools)
                    engine.survey_first=True;engine.identity_check_enabled=True
                    return engine
                cp=DeltaCheckpoints(base/'cp',{'work':work},lambda:None,{'run':'ephemeral-review'})
                cp.write('initial');registry=Registry({'work':work})
                def checkpoint(reason):
                    with registry.barrier()as changes:cp.write(reason,changes)
                with activate(registry):
                    engine=make(work);prepared=engine.prepare();admission=engine.state().in_flight
                    manifest=engine._manifest(admission);frozen=manifest['cm_prompt_spec']
                    body=admission['payload'].encode()
                    prompt,tokens=transport.verify_frozen_request(body,manifest['schema'],frozen)
                    cap=frozen['output_token_cap'];action=negative(prepared)
                    diagnostic=work/'native/raw_requests'/admission['request_id'];diagnostic.mkdir(parents=True)
                    _sealed(diagnostic/'attempt.json',{'policy':RAW_VERSION,'request_id':admission['request_id'],
                        'payload_sha256':sha256(body).hexdigest(),'schema_sha256':fingerprint(manifest['schema']),
                        'output_cap':cap,'expected_structured_outputs_policy':expected})
                    journal=EffectJournal(work/'effects',checkpoint)
                    folder=journal.begin('controller','spawn',(prompt,manifest['schema'],cap),{})
                    raw={'model':MODEL,'revision':MODEL_REVISION,'vllm_version':VLLM_VERSION,
                        'gpu':'NVIDIA L40S','finish_reason':'stop','input_tokens':tokens,'output_tokens':20,
                        'latency_seconds':0.1,'structured_outputs_policy':expected,'text':encode(action).decode()}
                    if kind=='invalid_policy':raw['structured_outputs_policy']={'wrong':True}
                    if kind=='truncated':raw.update(finish_reason='length',output_tokens=cap)
                    if kind=='runtime_mismatch':raw['model']='wrong-model'
                    if kind!='missing_call_id':journal.submitted(folder,'fc-review-known')
                    if kind not in('known_call_pending','missing_call_id'):journal.returned(folder,raw)
                restored=base/'r'
                cp2=DeltaCheckpoints(base/'cp',{'work':restored},lambda:None,cp.binding);cp2.restore()
                registry=Registry({'work':restored})
                with activate(registry):
                    recovered=make(restored)
                    assert recovered.state().in_flight['request_id']==admission['request_id']
                    before=recovered.state().usage()
                    def recovered_checkpoint(reason):
                        with registry.barrier()as changes:cp2.write(reason,changes)
                    journal2=EffectJournal(restored/'effects',recovered_checkpoint)
                    spec={'job_dir':str(restored/'native'),'workdir':str(restored),
                          'expected_structured_outputs_policy':expected}
                    resolved=[];got=[]
                    class PaidCall:
                        object_id='fc-review-known'
                        def get(self,**kw):got.append(kw);return raw
                    def resolve(call_id):
                        assert call_id=='fc-review-known';resolved.append(call_id)
                        return PaidCall()
                    try:
                        result=worker_restart.recover_controller(recovered,transport,journal2,spec,
                            recovered_checkpoint,resolve_call=resolve)
                    except UnknownEffectError:
                        assert kind=='missing_call_id'and recovered.state().in_flight
                        assert recovered.state().usage()==before and not resolved
                        return {'case':kind,'status':'PASS_HELD_UNKNOWN_NO_RESEND','requests':1,'actions':0}
                    assert kind!='missing_call_id'and result is True
                    state=recovered.state()
                    assert state.in_flight is None and state.usage()['requests']==1 and state.usage()['actions']==0
                    assert state.usage()['reported_input_tokens']==tokens
                    assert state.usage()['reported_output_tokens']==raw['output_tokens']
                    if kind in('success','known_call_pending'):
                        assert state.pending_action is not None
                        recovered.execute_pending()
                        assert recovered.state().usage()['actions']==1 and recovered.state().pending_action is None
                        assert recovered.inspect()['source_survey']['coverage']['unassessed_bytes']==0
                    else:assert state.pending_action is None and state.last_receipt['status']!='success'
                    if kind=='known_call_pending':assert len(resolved)==len(got)==1
                    else:assert not resolved and not got
                    assert worker_restart.recover_controller(recovered,transport,journal2,spec,recovered_checkpoint)is False
                    return {'case':kind,'status':'PASS_REAL_ENGINE','requests':1,
                        'actions':recovered.state().usage()['actions'],'input_tokens':tokens,
                        'output_tokens':raw['output_tokens'],'same_call_resolves':len(resolved),
                        'delta_restore':True,'duplicate_recovery_noop':True}
        results=[scenario(k)for k in('success','known_call_pending','missing_call_id',
            'invalid_policy','truncated','runtime_mismatch')]
        assert not blocked
    result={'status':'PASS','results':results,'new_provider_calls':0,
        'network_connect_attempts':len(blocked),'actual_gen412_recovered':False,
        'fixture':'synthetic source A, real Engine and frozen tokenizer; not legal quality',
        'reviewer_recipe':'test_worker_restart: independent six-case integration'}
    path=Path(__file__).with_name('independent_engine_check.json')
    path.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
