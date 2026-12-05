"""Real frozen native worker with scripted controller; all network access forbidden.

Run with -I -B in a separate interpreter so no workspace solver modules can leak
into the frozen package. Every native ledger is temporary, never a sealed run.
"""
import argparse
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest.mock import patch


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--spec',required=True)
    parser.add_argument('--output',required=True);parser.add_argument('--quick',action='store_true')
    args=parser.parse_args();source=Path(args.spec).resolve();base=json.loads(source.read_bytes())
    worker_path=Path(__file__).resolve().parents[1]/'worker.py'
    imported=importlib.util.spec_from_file_location('isolated_p3_worker',worker_path)
    worker=importlib.util.module_from_spec(imported);imported.loader.exec_module(worker)
    worker._bootstrap(base)
    from pipeline_v2.agent_harness import ModelReply,modal_qwen
    from pipeline_v2.agent_harness.ledger import Ledger
    from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
    first_tokens=json.loads((source.parent/'preflight.json').read_bytes())['preflight']['input_tokens']
    rows=[]
    def no_network(*a,**k): raise AssertionError('Network forbidden in native worker budget integration')
    with patch.object(socket.socket,'connect',no_network),patch.object(socket,'create_connection',no_network):
        with TemporaryDirectory() as temp:
            cases=['requests'] if args.quick else ['requests','actions','input','total','too_small','pending_resume']
            for case in cases:
                spec=deepcopy(base);spec['job_dir']=str(Path(temp)/case);spec['allow_provider_execution']=True
                budget=spec['controller_budget']
                budget.update(max_requests=10,max_actions=10,max_input_tokens=100000,max_total_tokens=200000)
                if case in ('requests','pending_resume'): budget['max_requests']=1
                if case in ('actions','pending_resume'): budget['max_actions']=1
                # The run feedback/frame can differ slightly from an old dry
                # preview; use explicit slack here, exact arithmetic is unit-tested.
                if case=='input': budget['max_input_tokens']=first_tokens+128
                if case=='total': budget['max_total_tokens']=first_tokens+1024+128
                if case=='too_small': budget['max_total_tokens']=1024
                spec['settings']['budget']=deepcopy(budget)
                calls=[]
                def fake_send(self,body,request_id,schema,prompt_spec):
                    calls.append({'request_id':request_id,'input_tokens':prompt_spec['input_tokens']})
                    # Fail hard if the cap guard is bypassed, instead of looping forever.
                    if len(calls)>2: raise AssertionError('Controller cap bypassed: third scripted call')
                    branch=next(b for b in schema['anyOf'] if b['properties']['action']['const']=='read_survey_region')
                    refs=branch['properties']['args']['properties']['region_ref']['enum']
                    action={'action':'read_survey_region','args':{'region_ref':refs[0]}}
                    self.receipts.append({'request_id':request_id,'call_id':'scripted-'+request_id,
                        'submission_attempted':True,'finish_reason':'stop','latency_ms':10.0})
                    return ModelReply(action=json.dumps(action),input_tokens=prompt_spec['input_tokens'],
                                      output_tokens=20,latency_ms=10.0)
                with patch.object(modal_qwen.ModalQwenTransport,'send_frozen',fake_send):
                    if case=='pending_resume':
                        with patch.object(engine_module.Engine,'execute_pending',side_effect=SystemExit('simulated host interruption')):
                            first=worker.execute_spec(spec,'run')
                        before=worker._ledger_inspect(spec)
                        assert before['coverage']['pending_action'] and before['safe_to_resume'],before
                        assert len(calls)==1 and first['components']['controller']['actions']==0
                        result=worker.execute_spec(spec,'run')
                    else: result=worker.execute_spec(spec,'run')
                    calls_before=len(calls)
                    repeated=worker.execute_spec(spec,'run')
                    assert len(calls)==calls_before,'Restart resent a terminal native job'
                usage=result['components']['controller'];expected=0 if case=='too_small' else 1
                assert len(calls)==usage['requests']==expected,(case,calls,usage,result.get('error'))
                assert usage['actions']==expected,(case,usage)
                assert usage['charged_input_tokens']<=budget['max_input_tokens']
                assert usage['charged_input_tokens']+usage['charged_output_tokens']<=budget['max_total_tokens']
                assert usage['requests']<=budget['max_requests'] and usage['actions']<=budget['max_actions']
                assert result['status']=='partial' and result['coverage']['final_stop_reason']=='budget',result
                inspected=worker._ledger_inspect(spec)
                assert inspected['prediction']==result['prediction']
                assert inspected['cost']==result['cost']
                events=Ledger(Path(spec['job_dir'])/'session').read()
                admissions=[e for e in events if e['kind']=='request_admitted']
                assert len(admissions)==expected and len({e['request_id'] for e in admissions})==expected
                rows.append({'case':case,'arm':base['arm'],'scripted_controller_calls':len(calls),
                    'requests':usage['requests'],'actions':usage['actions'],
                    'charged_input_tokens':usage['charged_input_tokens'],'charged_output_tokens':usage['charged_output_tokens'],
                    'configured_caps':budget,'status':result['status'],'coverage':result['coverage'],
                    'native_stop_detail':next(e['final']['stop_detail'] for e in reversed(events) if e.get('final')),
                    'resume_additional_calls':len(calls)-calls_before,'controller_enforcement':result['controller_enforcement']})
    output={'status':'PASS_SCRIPTED_NATIVE_RUN_NOT_MODEL','real_provider_calls':0,'network_forbidden':True,
            'snapshot_root':base['snapshot_root'],'rows':rows}
    Path(args.output).write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':output['status'],'arm':base['arm'],'cases':len(rows),'real_provider_calls':0}))


if __name__=='__main__': main()
