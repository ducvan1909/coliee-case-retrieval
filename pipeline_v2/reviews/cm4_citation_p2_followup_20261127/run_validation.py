"""Focused native schema/lifecycle regressions and real-tokenizer phase preflight."""
import json
from pathlib import Path
import sys
from time import perf_counter
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
OUT=Path(__file__).resolve().parent


def save(name,value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    from pipeline_v2.agent_harness.contracts import encode,fingerprint
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    from pipeline_v2.experiments.cm4_citation_p2.live import binding
    from pipeline_v2.experiments.cm4_citation_p2.tests.test_native import Controller
    from pipeline_v2.experiments.cm4_citation_p2.tests.test_phase_evidence import ReadController
    before=binding();Controller.instances.clear();ReadController.instances.clear()
    modules=[
        'pipeline_v2.experiments.cm4_citation_p2.tests.test_alignment',
        'pipeline_v2.experiments.cm4_citation_p2.tests.test_phase_evidence',
        'pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet',
        'pipeline_v2.experiments.context_manager_v2.tests.test_citation_contract',
        'pipeline_v2.experiments.context_manager_v2.tests.test_passage_review',
        'pipeline_v2.experiments.context_manager_v2.tests.test_live',
        'pipeline_v2.experiments.context_manager_v2.tests.test_prompt_profiles',
        'pipeline_v2.experiments.context_manager_v2.tests.test_runtime_snapshot',
        'pipeline_v2.experiments.context_manager_v2.tests.test_query_review_acceptance',
        'pipeline_v2.experiments.context_manager_v2.tests.test_progress_guard_performance',
        'pipeline_v2.experiments.cm4_citation_p2.tests.test_native']
    suite=unittest.defaultTestLoader.loadTestsFromNames(modules)
    expected=suite.countTestCases();start=perf_counter()
    with (OUT/'local_tests.log').open('w',encoding='utf-8') as stream:
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    assert binding()==before,'Code changed while tests were running'
    receipt={'tests':result.testsRun,'expected':expected,'failures':len(result.failures),
             'errors':len(result.errors),'skipped':len(result.skipped),'passed':result.wasSuccessful(),
             'seconds':perf_counter()-start,'modules':modules,'code_binding':before,
             'code_binding_stable':True,'new_provider_calls':0}
    save('local_validation.json',receipt)
    assert result.wasSuccessful(),(OUT/'local_tests.log').read_text(encoding='utf-8')[-4000:]
    transport=ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',
        remote_factory=lambda:(_ for _ in ()).throw(AssertionError('Provider forbidden in token preflight')),wait_seconds=None)
    samples=[];final_samples=[]
    for instance in [*Controller.instances,*ReadController.instances]:
        for call in instance.calls:
            if 'schema' not in call:continue
            body,schema=call['body'],call['schema']
            spec=transport.freeze_request(encode(body),schema,instructions=call['prompt_spec']['instructions'],
                profile_id=call['prompt_spec']['profile_id'],policy_fingerprint='local_p2_preflight')
            transport.verify_frozen_request(encode(body),schema,spec)
            assert spec['input_tokens']<=8500,'Native scripted phase input unfit under pinned tokenizer'
            sample={'mode':body.get('m6',{}).get('cm_context',{}).get('mode'),
                    'action':call['action']['action'],'input_tokens':spec['input_tokens'],
                    'schema_sha256':fingerprint(schema),'rendered_prompt_sha256':spec['rendered_prompt_sha256']}
            samples.append(sample)
            if call['action']['action']=='conclude_candidate':
                action=json.loads(json.dumps(call['action']))
                action['args']['reason']='Evidence and attribution must establish the referenced decision. '*4
                action['args']['reason']=action['args']['reason'][:240]
                tokens=len(transport._tokenizer.encode(encode(action).decode('utf-8'),add_special_tokens=False).ids)
                assert tokens<=1024
                final_samples.append({'relation':action['args']['citation_relation'],'input_tokens':spec['input_tokens'],
                                      'output_sample_tokens':tokens,'reason_chars':240,'args_schema':schema})
    assert len(final_samples)==14,(len(final_samples),len(samples))
    save('token_preflight.json',{'status':'PASS_LOCAL_TOKENIZER','new_provider_calls':0,
        'phase_payloads':len(samples),'input_min':min(s['input_tokens'] for s in samples),
        'input_max':max(s['input_tokens'] for s in samples),'phase_samples':samples,
        'final_payloads':len(final_samples),'final_output_sample_max':max(s['output_sample_tokens'] for s in final_samples),
        'final_samples':final_samples,'remote_decoder_compile':'not_run_AG_required',
        'limits':'Exact tokenizer/template on scripted native path. Does not bound every possible model read/retention path or prove native semantics.'})
    print(json.dumps({'status':'PASS','tests':result.testsRun,'native_final_samples':len(final_samples),'new_provider_calls':0}))


if __name__=='__main__':main()
