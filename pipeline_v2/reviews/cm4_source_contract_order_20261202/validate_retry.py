"""Focused retry/integration regression with all network forbidden."""
from pathlib import Path
from time import perf_counter
import json
import socket
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,write_once

HERE=Path(__file__).resolve().parent
MODULES=['test_live_checkpoint_retry','test_handoff_prepare','test_handoff_operator',
    'test_deploy_module_identity','test_handoff_live_template','test_live_checkpoint_order','test_worker_restart']
NAMES=['pipeline_v2/deployments/modal_cm4_runtime/'+n+'.py'for n in
    ('live_checkpoint_retry_service','live_checkpoint_service','restart_service','app')]+[
    'pipeline_v2/experiments/cm4_modal_runtime/'+n+'.py'for n in
    ('live_checkpoint','handoff_prepare','handoff_operator','worker','worker_restart')]


def hashes():return {n:digest(ROOT/n)for n in NAMES}


def main():
    before=hashes();attempts=[]
    def prohibit(*a,**k):
        attempts.append('network');raise AssertionError('No network/provider during local retry validation')
    suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(
        'pipeline_v2.experiments.cm4_modal_runtime.tests.'+name)for name in MODULES)
    started=perf_counter()
    with (HERE/'retry_validation.log').open('x',encoding='utf-8')as log,\
            patch.object(socket.socket,'connect',prohibit),patch.object(socket.socket,'connect_ex',prohibit):
        result=unittest.TextTestRunner(stream=log,verbosity=2).run(suite)
    after=hashes()
    value={'status':'PASS'if result.wasSuccessful()and before==after and not attempts else'FAIL',
        'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'skipped':[{'test':str(t),'reason':r}for t,r in result.skipped],
        'elapsed_seconds':perf_counter()-started,'network_attempts':len(attempts),
        'new_provider_calls':0,'remote_mutations':0,'production_changed_during_tests':before!=after,
        'source_hashes':after,'modules':MODULES}
    write_once(HERE/'retry_validation.json',value)
    print(json.dumps({k:v for k,v in value.items()if k not in('source_hashes','modules')},indent=2))
    return 0 if value['status']=='PASS'else 1


if __name__=='__main__':raise SystemExit(main())
