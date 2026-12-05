"""Local-only real-constructor checkpoint smoke. Takes a disposable prepared child spec."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import socket
from types import SimpleNamespace
from unittest.mock import patch


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--spec',required=True);args=parser.parse_args()
    path=Path(args.spec);spec=json.loads(path.read_bytes())
    module_spec=importlib.util.spec_from_file_location('local_p3_worker',Path(__file__).resolve().parents[1]/'worker.py')
    worker=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(worker)
    worker._bootstrap(spec)
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport,MODEL,MODEL_REVISION,VLLM_VERSION
    from pipeline_v2.experiments.context_manager_v2 import live
    from pipeline_v2.agent_harness.ledger import RunState
    from pipeline_v2.agent_harness.contracts import HarnessError
    continuation=worker._continuation_module()
    budget_grant=spec['continuation'].get('authorization_kind')=='budget_grant'
    expected_decisions=31 if budget_grant else 5
    expected_queries=4 if budget_grant else 1
    expected_pairs=39 if budget_grant else 9
    inherited_count=spec['continuation'].get('inherited_count',68)
    event_count=spec['continuation'].get('event_count',265)
    before=continuation.read_events(Path(spec['job_dir'])/'session/events.sqlite3')
    assert len(before)==event_count,'Disposable freshly seeded child required'
    calls=[];engines=[];original_init=ModalQwenTransport.__init__;original_loop=live.run_loop
    def fake_init(self,*a,**kw):
        def spawn(prompt,schema,cap):
            calls.append({'cap':cap,'input_tokens':self._count_prompt(prompt)})
            assert len(calls)==1,'No retry/new request after scripted boundary'
            result={'model':MODEL,'revision':MODEL_REVISION,'vllm_version':VLLM_VERSION,'gpu':'NVIDIA L40S',
                'input_tokens':self._count_prompt(prompt),'output_tokens':30,'latency_seconds':0.125,
                'finish_reason':'stop','text':json.dumps({'action':'read_case_passages','args':{'paragraph_number':0}})}
            if spec.get('expected_structured_outputs_policy'):
                result['structured_outputs_policy']=deepcopy(spec['expected_structured_outputs_policy'])
            return SimpleNamespace(object_id='fc-local-scripted-continuation',get=lambda timeout:result)
        # Prepare remains provider-forbidden; run's real pin-lookup is replaced by this fake RPC.
        kw['remote_factory']=lambda:SimpleNamespace(generate=SimpleNamespace(spawn=spawn))
        original_init(self,*a,**kw)
    def one_turn(engine,transport,trace,**kw):
        engines.append(engine)
        callback=getattr(engine,'_continuation_authorization',None)
        if budget_grant:
            assert callback is None,'Successful budget checkpoint must not install error authorization'
            return original_loop(engine,transport,trace,**kw,boundary_complete=lambda e:e.state().usage()['requests']>=inherited_count+1)
        changed=RunState(engine.events());changed.last_receipt['status']='unknown'
        assert not callback(changed),'A fresh/changed same-ID receipt cannot authorize continuation'
        engine._continuation_authorization=None
        try:
            try:engine.prepare(admit=False)
            except HarnessError:pass
            else:raise AssertionError('Default prepare must still reject the imported prior error')
        finally:engine._continuation_authorization=callback
        return original_loop(engine,transport,trace,**kw,boundary_complete=lambda e:e.state().usage()['requests']>=inherited_count+1)
    with patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden')),patch.object(socket.socket,'connect_ex',side_effect=AssertionError('Network forbidden')):
        with patch.object(ModalQwenTransport,'__init__',fake_init),patch.object(live,'run_loop',one_turn):
            with (path.parent/'synthetic_run.log').open('w',encoding='utf-8')as log,redirect_stdout(log):
                result=worker.execute_spec(spec,'run')
        (path.parent/'synthetic_result.json').write_text(json.dumps(result,ensure_ascii=True),encoding='utf-8')
        assert len(calls)==1 and result['error']is None,{'status':result['status'],'error':result['error'],'calls':len(calls)}
        assert result['components']['controller']['requests']==1,result['components']
        assert result['components']['controller']['actions']==1,result['components']
        assert result['components']['embedding']['embedding_reservations']==0
        assert result['components']['reranker']['admitted']==0
        assert result['coverage']['citation_review']['citation_decisions']==expected_decisions
        assert result['coverage']['source_survey']['coverage']['assessed_bytes']==21403
        assert result['coverage']['native']['queries']==expected_queries
        assert result['coverage']['native']['query_candidate_pairs']==expected_pairs
        after=continuation.read_events(Path(spec['job_dir'])/'session/events.sqlite3')
        assert after[1:event_count]==before[1:event_count]
        state=RunState(after);assert state.last_receipt['status']=='success' and not state.pending_action
        if not budget_grant:assert not engines[0]._continuation_authorization(state),'Later receipt must not authorize known-length exception'
        with (path.parent/'synthetic_reopen.log').open('w',encoding='utf-8')as log,redirect_stdout(log):
            resumed=worker.execute_spec(spec,'prepare')
        assert resumed['status']=='prepared' and resumed['error']is None,{'status':resumed['status'],'error':resumed['error']}
        assert len(calls)==1 and resumed['components']['controller']['requests']==1
        assert continuation.read_events(Path(spec['job_dir'])/'session/events.sqlite3')==after
    print(json.dumps({'status':'PASS','scope':'real frozen Engine constructor + native loop + synthetic RPC; no provider',
        'scripted_calls':len(calls),'actions':result['components']['controller']['actions'],
        'inherited_requests':inherited_count,'source_survey_bytes':21403,'preserved_citation_decisions':expected_decisions,
        'fresh_cost':result['cost'],'first_payload_input_tokens':calls[0]['input_tokens'],
        'parent_prefix_sha256':sha256(continuation.canonical(before[1:event_count])).hexdigest(),
        'reopen_preview_status':resumed['preflight']['status']}))


if __name__=='__main__':main()
