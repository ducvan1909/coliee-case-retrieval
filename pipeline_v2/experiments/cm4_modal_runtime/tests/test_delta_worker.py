"""Actual gen88 worker + writer registry + delta restore, provider forbidden."""
from pathlib import Path
import shutil
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import pre_effect,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,read_json,digest
from pipeline_v2.experiments.context_manager_v2 import live
from .test_pre_effect import ROOT,ENVELOPE,EVIDENCE,current_manifest
from .test_recovery_worker import frozen_local_plan


class DeltaWorkerTests(unittest.TestCase):
    def test_actual_import_prepare_and_new_admission_survive_delta_restore(self):
        proof=pre_effect.inspect_source(ROOT,ENVELOPE,EVIDENCE)
        contract=pre_effect.source_contract_from(proof)
        source_db=ENVELOPE/'restored/work/native/session/events.sqlite3';before=digest(source_db)
        with TemporaryDirectory(dir=ROOT/'cache',prefix='delta-worker-')as directory:
            base=Path(directory);work=base/'work';work.mkdir();manifest=current_manifest()
            manifest_path=base/'manifest.json';write_once(manifest_path,manifest)
            with patch.object(pre_effect,'inspect_source',return_value=proof):
                spec=pre_effect.continued_spec(ROOT,manifest_path,work,ENVELOPE,EVIDENCE,contract,authorized=True)
            self.assertEqual(spec['checkpoint_format'],'delta-v1')
            for name in ('helper-rpc','waves'):shutil.copytree(ENVELOPE/'restored/work'/name,work/name)
            for name in ('helper-allowance.json','helper-allowance.json.sha256'):shutil.copyfile(ENVELOPE/'restored/work'/name,work/name)
            registry=Registry({'work':work});cp=DeltaCheckpoints(base/'state',{'work':work},lambda:None,{'run':'actualworker'})
            cp.write('before-worker');barriers=[];checks=[]
            def checkpoint(reason):
                with registry.barrier()as changes:result=cp.write(reason,changes)
                barriers.append((reason,result['metrics']))
            def no_model(engine,transport,trace,**kwargs):
                state=engine.state();self.assertEqual(state.usage()['requests'],426)
                self.assertEqual(state.usage()['unresolved_unknown_receipts'],0)
                preview=engine.prepare(admit=False);self.assertEqual(preview['status'],'ready')
                admitted=engine.prepare(admit=True);self.assertNotEqual(admitted['request_id'],pre_effect.REQUEST)
                self.assertIsNone(engine.state().in_flight['retry_of']);checks.append(admitted['request_id'])
            with activate(registry),patch.object(socket.socket,'connect',side_effect=AssertionError('Network/provider forbidden')),\
                    patch.object(pre_effect,'inspect_source',return_value=proof),\
                    patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),\
                    patch.object(live,'run_loop',side_effect=no_model):
                result=worker.execute(spec,ROOT,work,checkpoint,manifest=manifest,max_new_controller_calls=903,allow_materialization=True)
                write_once(work/'native-result.json',result);checkpoint('native_finished')
            self.assertIsNone(result['error']);self.assertEqual(len(checks),1)
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))
            self.assertEqual(result['cache']['ready_items'],10)
            self.assertEqual(cp.stats['full_scans'],1)
            for reason,metrics in barriers:
                if reason!='pre_effect_abort_committed_before_provider':self.assertEqual(metrics['sqlite_backup_bytes'],0)
            restored=base/'restored';reader=DeltaCheckpoints(base/'state',{'work':restored},lambda:None,cp.binding)
            reader.restore();events=Ledger(restored/'native/session').read();state=RunState(events)
            self.assertEqual(state.usage(),result['components']['controller'])
            self.assertEqual(state.usage()['requests'],427);self.assertEqual(state.usage()['actions'],420)
            self.assertEqual(events[1696]['kind'],'request_aborted_before_provider')
            self.assertEqual(state.in_flight['request_id'],checks[0]);self.assertIsNone(state.in_flight['retry_of'])
            self.assertEqual(state.receipts[pre_effect.REQUEST]['status'],'unknown')
            self.assertEqual(read_json(restored/'native-result.json'),result)
        self.assertEqual(digest(source_db),before)


if __name__=='__main__':unittest.main()
