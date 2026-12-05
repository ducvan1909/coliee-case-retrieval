"""Focused current-code regression, separate from immutable historical reports."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter
import json
import socket
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once

HERE=Path(__file__).resolve().parent
MODULES=['test_controller_effect_binding','test_worker_restart','test_worker_restart_edges',
    'test_runtime','test_cache_bridge','test_survey_b_resume_worker','test_fresh_case_worker',
    'test_handoff_prepare','test_handoff_operator','test_handoff_live_template','test_live_checkpoint_integration',
    'test_pre_effect_abort_event']
NAMES=['pipeline_v2/agent_harness/ledger.py']+[
    'pipeline_v2/experiments/cm4_modal_runtime/'+name+'.py'for name in
    ('abandoned_generation','effects','worker_restart','live_checkpoint','worker','runtime','native','cache_bridge',
     'handoff_prepare','handoff_operator')]+[
    'pipeline_v2/deployments/modal_cm4_runtime/'+name+'.py'for name in('app','restart_service','live_checkpoint_service')]


def hashes():return {name:sha256((ROOT/name).read_bytes()).hexdigest()for name in NAMES}


def main():
    prefix=hashes();attempts=[]
    def prohibit(*a,**k):
        attempts.append('network_attempt');raise AssertionError('Network/provider forbidden in local regression')
    suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(
        'pipeline_v2.experiments.cm4_modal_runtime.tests.'+name)for name in MODULES)
    started=perf_counter()
    with (HERE/'regression_approved.log').open('x',encoding='utf-8')as stream,\
            patch.object(socket.socket,'connect',prohibit),patch.object(socket.socket,'connect_ex',prohibit):
        result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    after=hashes()
    value={'status':'PASS'if result.wasSuccessful()and not attempts and prefix==after else'FAIL',
        'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'skipped':[{'test':str(test),'reason':reason}for test,reason in result.skipped],
        'elapsed_seconds':perf_counter()-started,'network_attempts':len(attempts),
        'new_provider_calls':0,'remote_mutations':0,'production_changed_during_tests':prefix!=after,
        'source_hashes':after,'modules':MODULES}
    write_once(HERE/'regression_approved.json',value)
    print(json.dumps({k:v for k,v in value.items()if k not in('source_hashes','modules')},indent=2))
    return 0 if value['status']=='PASS'else 1


if __name__=='__main__':raise SystemExit(main())
