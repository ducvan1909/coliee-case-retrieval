"""Local handoff/overlay regression validation; all socket connects forbidden."""
from hashlib import sha256
import json
from pathlib import Path
import socket
import sys
from time import perf_counter
import unittest

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))


def main():
    modules=('test_handoff_prepare','test_handoff_operator','test_handoff_live_template',
             'test_archive_reference','test_layered_bundle')
    attempts=[]
    original,original_ex=socket.socket.connect,socket.socket.connect_ex
    def blocked(*a,**k):
        attempts.append(True)
        raise AssertionError('Network forbidden in local handoff tests')
    socket.socket.connect=socket.socket.connect_ex=blocked
    started=perf_counter()
    try:
        suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(
            'pipeline_v2.experiments.cm4_modal_runtime.tests.'+name)for name in modules)
        with (DIRECTORY/'validation.log').open('w',encoding='utf-8')as stream:
            result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    finally:
        socket.socket.connect,socket.socket.connect_ex=original,original_ex
    names=['pipeline_v2/experiments/cm4_modal_runtime/'+name+'.py'
        for name in ('handoff','handoff_prepare','handoff_operator','bundle','archive_reference')]
    names.extend('pipeline_v2/experiments/cm4_modal_runtime/tests/'+name+'.py'for name in modules)
    data={'status':'PASS'if result.wasSuccessful()and not attempts else'FAIL',
        'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'skipped':[{'test':str(t),'reason':r}for t,r in result.skipped],
        'elapsed_seconds':perf_counter()-started,'network_connect_attempts':len(attempts),
        'new_provider_calls':0,'new_deploy_calls':0,'remote_preflight_executed':False,
        'source_hashes':{n:sha256((ROOT/n).read_bytes()).hexdigest()for n in names},'modules':modules}
    (DIRECTORY/'validation.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in data.items()if k not in ('source_hashes','modules')},ensure_ascii=False,indent=2))
    return 0 if data['status']=='PASS'else 1


if __name__=='__main__':raise SystemExit(main())
