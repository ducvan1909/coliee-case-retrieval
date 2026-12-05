from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import socket
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery import ROOT, CP, OLD
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.deployments.modal_cm4_runtime.recovery_service import carry_helpers,claim_recovery
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_resume_service import MemoryOwners


def current_manifest():
    m=read_json(OLD)
    for name in m['code']:
        m['code'][name]=digest(ROOT/name)
        m['files'][name]={'sha256':m['code'][name],'bytes':(ROOT/name).stat().st_size}
    for name in ['pipeline_v2/experiments/cm4_modal_runtime/recovery.py',
                 'pipeline_v2/deployments/modal_cm4_runtime/recovery_service.py']:
        m['code'][name]=digest(ROOT/name)
        m['files'][name]={'sha256':m['code'][name],'bytes':(ROOT/name).stat().st_size}
    return m


class RecoveryServiceTests(unittest.TestCase):
    def test_recovery_grant_once_and_old_grants_unchanged(self):
        ready=read_json(CP/'restored/work/migration-ready.json')['grant']['value']
        parent='parent'
        prior={'native-grant:'+parent:ready['source_native_grant'],'native-successor:'+parent:ready}
        owners=MemoryOwners(prior)
        config={'source_native_grant':ready['source_native_grant'],'source_successor_grant':ready,
            'source_contract':{'source_checkpoint_sha256':'a'*64},'target_run_id':'target','manifest_sha256':'b'*64}
        proof={'reconciliation_fields':{'recovery':{'recovery_id':'c'*64}},'controller_baseline':{'requests':300}}
        claim_recovery(owners,parent,config,proof)
        for key,value in prior.items():self.assertEqual(owners.get(key),value)
        with self.assertRaises(RuntimeError):claim_recovery(owners,parent,config,proof)

    def test_actual_helper_carry_and_historical_binding_reuse_without_network(self):
        work=CP/'restored/work'
        events=Ledger(work/'native/session').read()
        context=deepcopy(next(e['cm_context'] for e in reversed(events) if 'cm_context' in e))
        state=SimpleNamespace(in_flight=None,pending_action=None,active_action=None,final=None)
        backend=SimpleNamespace(remaining=lambda:{'requests':0,'input_tokens':0},usage=lambda:{},close=lambda:None)
        engine=SimpleNamespace(state=lambda:state,context=lambda:context,_events=lambda:events,
            dual_search=lambda *_: (_ for _ in ()).throw(AssertionError('No live DualSearch')),
            harness=SimpleNamespace(identity=SimpleNamespace(query_id='065831.txt'),hybrid_search=backend))
        with TemporaryDirectory(dir=ROOT/'cache') as temporary:
            dest=Path(temporary)
            carry_helpers(work,dest)
            self.assertFalse((dest/'effects').exists())
            self.assertTrue(list((dest/'source-archive/effects').glob('*/attempt.json')))
            limits=read_json(work/'helper-allowance.json')
            with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')):
                manager=CloudCacheManager(engine,ROOT,current_manifest(),dest,lambda _:None,
                    allow_materialization=True,helper_limits=limits,historical_manifest_path=OLD).install()
                try:
                    usage=manager.usage()
                    self.assertEqual(usage['components']['embedding']['physical_requests'],16)
                    self.assertEqual(usage['components']['reranker']['physical_requests'],16)
                    self.assertEqual(usage['reconciliation'][0]['consumed_from_matching_native_receipts'],1)
                    self.assertEqual(usage['reconciliation'][1]['consumed_from_matching_native_receipts'],3)
                    ready=manager.registry.ready(context)
                    self.assertTrue(ready)
                    for item in list(ready.values())[:1]:
                        self.assertIsNotNone(engine.dual_search(item['action'],None,None))
                    self.assertEqual(manager.journal.usage()['embedding']['physical_requests'],16)
                finally:manager.close()
            for name in ('helper-rpc','waves'):
                for path in (work/name).rglob('*'):
                    if path.is_file(): self.assertEqual(digest(path),digest(dest/path.relative_to(work)))
            with self.assertRaises(HarnessError):
                CloudCacheManager(engine,ROOT,current_manifest(),dest,lambda _:None,
                    helper_limits={**limits,'embedding':{**limits['embedding'],'max_requests':7}},historical_manifest_path=OLD)


if __name__=='__main__':unittest.main()
