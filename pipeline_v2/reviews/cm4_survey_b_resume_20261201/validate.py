"""Final local acceptance; actual-source B is gated separately by AG export."""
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
from pipeline_v2.reviews.cm4_survey_ab_20261201 import validate as prior

MODULES=prior.MODULES+[
    'pipeline_v2.experiments.cm4_modal_runtime.tests.test_survey_b_resume',
    'pipeline_v2.experiments.cm4_modal_runtime.tests.test_survey_b_resume_service',
    'pipeline_v2.experiments.cm4_modal_runtime.tests.test_survey_b_resume_worker',
    'pipeline_v2.reviews.cm4_survey_b_resume_20261201.test_run']
FILES=prior.FILES+[
    'pipeline_v2/agent_harness/ledger.py',
    'pipeline_v2/experiments/context_manager_v2/runtime_snapshot.py',
    'pipeline_v2/experiments/context_manager_v2/tests/test_survey_streaming.py',
    'pipeline_v2/experiments/cm4_modal_runtime/survey_b_resume.py',
    'pipeline_v2/experiments/cm4_modal_runtime/worker.py',
    'pipeline_v2/experiments/cm4_modal_runtime/native.py',
    'pipeline_v2/experiments/cm4_modal_runtime/runtime.py',
    'pipeline_v2/deployments/modal_cm4_runtime/app.py',
    'pipeline_v2/deployments/modal_cm4_runtime/survey_b_resume_service.py',
    'pipeline_v2/reviews/cm4_survey_b_resume_20261201/run.py']


def main():
    blocked=[]
    def prohibit(*args,**kwargs):
        blocked.append('network_connect_attempt')
        raise AssertionError('Offline validation prohibits network connections')
    start=perf_counter()
    with (HERE/'validation.log').open('w',encoding='utf-8')as log,ExitStack()as stack:
        stack.enter_context(patch.object(socket.socket,'connect',prohibit))
        stack.enter_context(patch.object(socket.socket,'connect_ex',prohibit))
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromNames(MODULES))
    output={'status':'PASS'if result.wasSuccessful()else'FAIL','tests_run':result.testsRun,
        'failures':len(result.failures),'errors':len(result.errors),
        'skipped':[{'test':str(test),'reason':reason}for test,reason in result.skipped],
        'elapsed_seconds':perf_counter()-start,'network_connections_prohibited':True,
        'blocked_connect_attempts':len(blocked),'new_inference_or_deploy_calls':0,
        'actual_source_B_replayed':False,'independent_review':'16 tests plus static review completed before reviewer usage limit',
        'worker_integration_scope':'real compiler/cache wiring with mocked prefix gate; not actual B replay',
        'source_hashes':{name:sha256((ROOT/name).read_bytes()).hexdigest()for name in FILES}}
    (HERE/'validation.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in output.items()if k not in ('source_hashes','skipped')}))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':raise SystemExit(main())
