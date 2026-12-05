"""Run scoped offline validation with network connections prohibited."""
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
import json
import socket
import sys
import unittest

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
HERE=Path(__file__).resolve().parent
CM='pipeline_v2.experiments.context_manager_v2.tests.'
MODULES=[CM+name for name in (
    'test_survey_priority','test_survey_need_priority','test_survey_packet',
    'test_source_boundaries','test_survey_streaming','test_survey_runtime_options',
    'test_model_controlled_survey','test_survey_first','test_survey_auto_navigation',
    'test_survey_read_fit','test_survey_read_fit_acceptance','test_survey_budget_projection',
    'test_survey_budget_stdlib','test_model_survey_acceptance','test_model_survey_cli',
    'test_model_survey_prompts','test_context_request_runtime','test_context_request_progress',
    'test_host_stall_acceptance','test_source_gate','test_runtime_snapshot')]
MODULES += ['pipeline_v2.experiments.cm4_citation_p3.tests.test_native_adapter',
            'pipeline_v2.experiments.cm4_modal_runtime.tests.test_fresh_case_worker']
CMROOT='pipeline_v2/experiments/context_manager_v2/'
FILES=[CMROOT+name for name in (
    'engine.py','source_gate.py','survey_policy.py','survey_budget.py','source_boundaries.py',
    'survey_priority.py','survey_need_priority.py','survey_packet.py','live.py')]
FILES += ['pipeline_v2/experiments/cm4_citation_p3/worker.py',
          'pipeline_v2/experiments/cm4_modal_runtime/worker.py',
          'pipeline_v2/docs/plan/CM4_PASSAGE_PRIORITY_SURVEY_PROPOSAL_20261201.md']


def main():
    blocked=[]
    def prohibit(*args,**kwargs):
        blocked.append('network_connect_attempt')
        raise AssertionError('Offline validation prohibits network connections')
    started=perf_counter()
    with (HERE/'validation.log').open('w',encoding='utf-8') as log, ExitStack() as stack:
        stack.enter_context(patch.object(socket.socket,'connect',prohibit))
        stack.enter_context(patch.object(socket.socket,'connect_ex',prohibit))
        suite=unittest.defaultTestLoader.loadTestsFromNames(MODULES)
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    value={'status':'PASS' if result.wasSuccessful() else 'FAIL','tests_run':result.testsRun,
           'failures':len(result.failures),'errors':len(result.errors),
           'skipped':[{'test':str(test),'reason':reason} for test,reason in result.skipped],
           'elapsed_seconds':perf_counter()-started,'modules':MODULES,
           'network_connections_prohibited':True,'blocked_connect_attempts':len(blocked),
           'new_inference_or_deploy_calls':0,'semantic_or_coliee_quality_evaluated':False,
           'source_hashes':{name:sha256((ROOT/name).read_bytes()).hexdigest() for name in FILES}}
    (HERE/'validation.json').write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in value.items() if k not in ('source_hashes','modules','skipped')},ensure_ascii=True))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':
    raise SystemExit(main())
