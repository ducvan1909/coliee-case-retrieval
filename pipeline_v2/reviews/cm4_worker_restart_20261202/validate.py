"""Focused local restart/regression checks; all socket connections prohibited."""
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
    modules=['test_runtime','test_checkpoint_diagnostics','test_delta_checkpoints',
        'test_cache_bridge','test_cloud_wave','test_survey_ab','test_fresh_case',
        'test_fresh_case_worker','test_survey_b_resume_service','test_survey_b_resume_worker','test_survey_b_resume']
    tests=ROOT/'pipeline_v2/experiments/cm4_modal_runtime/tests'
    modules.extend(p.stem for p in sorted(tests.glob('test_worker_restart*.py')))
    if not any(n.startswith('test_worker_restart')for n in modules):
        raise RuntimeError('Restart tests must exist before acceptance')
    attempts=[]
    original_connect,original_connect_ex=socket.socket.connect,socket.socket.connect_ex
    def blocked(*args,**kwargs):
        attempts.append('socket_connection')
        raise AssertionError('Network connection prohibited in local restart validation')
    socket.socket.connect=socket.socket.connect_ex=blocked
    started=perf_counter()
    try:
        suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(
            'pipeline_v2.experiments.cm4_modal_runtime.tests.'+name)for name in modules)
        with (DIRECTORY/'validation.log').open('w',encoding='utf-8')as stream:
            result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    finally:
        socket.socket.connect,socket.socket.connect_ex=original_connect,original_connect_ex
    names=[
        'pipeline_v2/experiments/cm4_modal_runtime/'+n+'.py'
        for n in ('runtime','worker','effects','worker_restart','cache_bridge','survey_ab')]
    names.extend('pipeline_v2/deployments/modal_cm4_runtime/'+n+'.py'
        for n in ('app','delta_checkpoints','fresh_case_service','survey_b_resume_service','restart_service'))
    names.extend(str(p.relative_to(ROOT)).replace('\\','/')for p in tests.glob('test_worker_restart*.py'))
    prior=json.loads((ROOT/'pipeline_v2/reviews/cm4_survey_b_resume_20261201/validation.json').read_bytes())
    runtime_prefixes=('pipeline_v2/experiments/cm4_modal_runtime/','pipeline_v2/deployments/modal_cm4_runtime/')
    solver={n:h for n,h in prior.get('source_hashes',{}).items()if not n.startswith(runtime_prefixes)}
    drift=[n for n,h in solver.items()if sha256((ROOT/n).read_bytes()).hexdigest()!=h]
    data={'status':'PASS'if result.wasSuccessful()and not attempts and not drift else'FAIL',
        'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'skipped':[{'test':str(t),'reason':r}for t,r in result.skipped],
        'elapsed_seconds':perf_counter()-started,'network_connect_attempts':len(attempts),
        'new_model_calls':0,'new_deploy_calls':0,'cloud_restart_verified':False,
        'prior_solver_sources_unchanged':len(solver),'unexpected_solver_drift':drift,
        'modules':modules,'source_hashes':{n:sha256((ROOT/n).read_bytes()).hexdigest()
            for n in names if (ROOT/n).exists()}}
    (DIRECTORY/'validation.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in data.items()if k not in ('modules','source_hashes')},ensure_ascii=False,indent=2))
    return 0 if data['status']=='PASS' else 1


if __name__=='__main__':raise SystemExit(main())
