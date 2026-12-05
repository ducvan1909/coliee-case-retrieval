"""Final local regression evidence for the packet-transition fix; no providers."""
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


def main():
    blocked=[]
    def prohibit(*args,**kwargs):
        blocked.append('network_connect_attempt')
        raise AssertionError('Offline validation prohibits network connections')
    start=perf_counter()
    with (HERE/'validation.log').open('w',encoding='utf-8') as log,ExitStack() as stack:
        stack.enter_context(patch.object(socket.socket,'connect',prohibit))
        stack.enter_context(patch.object(socket.socket,'connect_ex',prohibit))
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromNames(prior.MODULES))
    files=[*prior.FILES,'pipeline_v2/experiments/context_manager_v2/tests/test_survey_streaming.py']
    output={'status':'PASS' if result.wasSuccessful() else 'FAIL','tests_run':result.testsRun,
        'failures':len(result.failures),'errors':len(result.errors),
        'skipped':[{'test':str(test),'reason':reason} for test,reason in result.skipped],
        'elapsed_seconds':perf_counter()-start,'network_connections_prohibited':True,
        'blocked_connect_attempts':len(blocked),'new_inference_or_deploy_calls':0,
        'independent_final_review':False,'full_live_ledger_replayed':False,
        'source_hashes':{name:sha256((ROOT/name).read_bytes()).hexdigest() for name in files}}
    (HERE/'validation.json').write_text(json.dumps(output,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in output.items() if k not in ('source_hashes','skipped')}))
    return 0 if result.wasSuccessful() else 1


if __name__=='__main__':raise SystemExit(main())
