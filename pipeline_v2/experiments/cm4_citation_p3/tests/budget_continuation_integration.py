"""Disposable frozen native-loop check with one fake RPC and all sockets blocked."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import socket
from types import SimpleNamespace
from unittest.mock import patch


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--spec',required=True);args=parser.parse_args()
    path=Path(args.spec);spec=json.loads(path.read_bytes())
    assert 'c3full' not in path.parts,'Actual execution namespace must never run a fake fixture'
    ms=importlib.util.spec_from_file_location('local_budget_worker',Path(__file__).resolve().parents[1]/'worker.py')
    worker=importlib.util.module_from_spec(ms);ms.loader.exec_module(worker);worker._bootstrap(spec)
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport,MODEL,MODEL_REVISION,VLLM_VERSION
    from pipeline_v2.experiments.context_manager_v2 import live
    from pipeline_v2.agent_harness.ledger import RunState
    from pipeline_v2.agent_harness.contracts import HarnessError
    continuation=worker._continuation_module()
    native=Path(spec['job_dir']);before=continuation.read_events(native/'session/events.sqlite3')
    assert len(before)==507 and before[-1]['kind']=='action_result'
    original_init=ModalQwenTransport.__init__;original_loop=live.run_loop;calls=[];engines=[]
    def fake_init(self,*a,**kw):
        def spawn(prompt,schema,cap):
            assert not calls,'Exactly one fake request is allowed'
            tokens=self._count_prompt(prompt);calls.append(tokens)
            page=next(v for v in schema['anyOf']if v['properties']['action'].get('const')=='show_context_page')
            page_ref=page['properties']['args']['properties']['page_ref']['enum'][0]
            raw={'model':MODEL,'revision':MODEL_REVISION,'vllm_version':VLLM_VERSION,'gpu':'NVIDIA L40S',
                 'input_tokens':tokens,'output_tokens':30,'latency_seconds':0.125,'finish_reason':'stop',
                 'structured_outputs_policy':deepcopy(spec['expected_structured_outputs_policy']),
                 'text':json.dumps({'action':'show_context_page','args':{'page_ref':page_ref}})}
            return SimpleNamespace(object_id='fc-local-budget-fixture',get=lambda timeout:raw)
        kw['remote_factory']=lambda:SimpleNamespace(generate=SimpleNamespace(spawn=spawn))
        original_init(self,*a,**kw)
    def one_turn(engine,transport,trace,**kw):
        engines.append(engine)
        assert getattr(engine,'_continuation_authorization',None)is None,'No error-bypass callback for budget grant'
        assert engine.prepare(admit=False)['status']=='ready'
        # Existing generic error guard still rejects a new bad last receipt.
        def unknown_state(db):
            state=RunState(engine.events());state.last_receipt['status']='unknown';return state
        with patch.object(engine,'_state',unknown_state):
            try:engine.prepare(admit=False)
            except HarnessError:pass
            else:raise AssertionError('Budget grant must not bypass an unknown receipt')
        return original_loop(engine,transport,trace,**kw,boundary_complete=lambda e:e.state().usage()['requests']>=130)
    with patch.object(socket.socket,'connect',side_effect=AssertionError('Network forbidden')),\
         patch.object(socket.socket,'connect_ex',side_effect=AssertionError('Network forbidden')):
        with patch.object(ModalQwenTransport,'__init__',fake_init),patch.object(live,'run_loop',one_turn):
            with (path.parent/'synthetic_run.log').open('w',encoding='utf-8')as log,redirect_stdout(log):
                result=worker.execute_spec(spec,'run')
        (path.parent/'synthetic_result.json').write_text(json.dumps(result),encoding='utf-8')
        assert len(calls)==1 and result['error']is None,result['error']
        assert result['components']['controller']['requests']==result['components']['controller']['actions']==1
        assert result['components']['embedding']['embedding_reservations']==result['components']['reranker']['admitted']==0
        assert result['coverage']['citation_review']['citation_decisions']==31
        assert result['coverage']['source_survey']['coverage']['assessed_bytes']==21403
        assert result['coverage']['native']['queries']==4 and result['coverage']['native']['query_candidate_pairs']==39
        assert result['cost']=={'input_tokens':calls[0],'output_tokens':30,'latency_ms':125.0}
        after=continuation.read_events(native/'session/events.sqlite3');assert after[1:507]==before[1:507]
        state=RunState(after);assert state.usage()['requests']==130 and state.usage()['actions']==125
        assert not state.pending_action and not state.in_flight and not state.active_action
        with (path.parent/'synthetic_reopen.log').open('w',encoding='utf-8')as log,redirect_stdout(log):
            reopened=worker.execute_spec(spec,'prepare')
        assert reopened['error']is None and reopened['preflight']['status']=='ready'
        assert len(calls)==1 and reopened['components']['controller']['requests']==1
        assert continuation.read_events(native/'session/events.sqlite3')==after
    summary={'status':'PASS_FROZEN_NATIVE_LOOP_FAKE_RPC','provider_calls':0,'fake_calls':1,
             'fresh_cost':result['cost'],'cumulative_requests':130,'cumulative_actions':125,
             'preserved_decisions':31,'survey_bytes':21403,'exact_seed_prefix':True,'reopen_unchanged':True,
             'no_error_bypass':True,'network_blocked':True}
    (path.parent/'integration_validation.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary))


if __name__=='__main__':main()
