"""Actual gen272 worker import/prepare/admit and delta restore; network forbidden."""
from pathlib import Path
import shutil
import socket
from time import perf_counter
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import clean_boundary as c,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.experiments.context_manager_v2 import live,citation_contract
from .test_recovery_worker import frozen_local_plan

ROOT=Path(__file__).resolve().parents[4]
ENVELOPE=ROOT/'cache/g272'
EVIDENCE=ROOT/'cache/g272e'


def current_manifest():
    manifest=read_json(ROOT/'cache/cm4-g272-overlay/manifest.json')
    names=set(manifest['code'])|{'pipeline_v2/experiments/cm4_modal_runtime/clean_boundary.py',
        'pipeline_v2/deployments/modal_cm4_runtime/clean_boundary_service.py'}
    for name in names:
        manifest['code'][name]=digest(ROOT/name)
        manifest['files'][name]={'sha256':manifest['code'][name],'bytes':(ROOT/name).stat().st_size}
    return manifest


class ActualCleanWorkerTests(TestCase):
    def test_actual2053_import_then_new_normal_admission_restores_once(self):
        started=perf_counter()
        source_db=ENVELOPE/'restored/work/native/session/events.sqlite3';before=digest(source_db)
        with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')):
            proof=c.inspect_source(ROOT,ENVELOPE,EVIDENCE)
        contract=c.source_contract_from(proof)
        print(f'CLEAN_ACTUAL source_verified seconds={perf_counter()-started:.3f}',flush=True)
        self.assertEqual(contract,read_json(EVIDENCE/'contract.json'))
        with TemporaryDirectory(prefix='g2',dir=ROOT/'cache')as directory:
            base=Path(directory);work=base/'w';work.mkdir();manifest=current_manifest();mp=base/'manifest.json';write_once(mp,manifest)
            with patch.object(c,'inspect_source',return_value=proof):
                spec=c.continued_spec(ROOT,mp,work,ENVELOPE,EVIDENCE,contract,authorized=True)
            for name in ('helper-rpc','waves'):shutil.copytree(ENVELOPE/'restored/work'/name,work/name)
            for name in ('helper-allowance.json','helper-allowance.json.sha256'):shutil.copyfile(ENVELOPE/'restored/work'/name,work/name)
            registry=Registry({'work':work});cp=DeltaCheckpoints(base/'s',{'work':work},lambda:None,{'run':'actual-gen272-worker'})
            cp.write('before_worker');barriers=[];checks=[]
            def checkpoint(reason):
                with registry.barrier()as changes:result=cp.write(reason,changes)
                barriers.append((reason,result['metrics']))
                print(f'CLEAN_ACTUAL barrier={reason} seconds={perf_counter()-started:.3f}',flush=True)
            def no_model(engine,transport,trace,**kwargs):
                state=engine.state();self.assertEqual((state.usage()['requests'],state.usage()['actions']),(515,509))
                events=engine._events();self.assertEqual(len(events),2053)
                self.assertEqual(sum(e['kind']=='request_aborted_before_provider'for e in events),1)
                self.assertIsNone(state.final);self.assertEqual(citation_contract.reduce(engine.context())['prediction'],['004268.txt'])
                self.assertIsNone(state.pending_action);self.assertIsNone(state.active_action)
                print(f'CLEAN_ACTUAL imported_2053_cache_installed seconds={perf_counter()-started:.3f}',flush=True)
                usage=state.usage();preview=engine.prepare(admit=False)
                self.assertEqual(preview['status'],'ready');self.assertEqual(engine.state().usage(),usage)
                new=engine.prepare(admit=True)
                self.assertNotIn(new['request_id'],{e['request_id']for e in proof['events']if e['kind']=='request_admitted'})
                self.assertNotEqual(new['request_id'],c.source.LAST_REQUEST);self.assertNotEqual(new['request_id'],c.source.OLD_REQUEST)
                self.assertIsNone(engine.state().in_flight['retry_of']);checks.append(new['request_id'])
            with activate(registry),patch.object(socket.socket,'connect',side_effect=AssertionError('No provider/network')),\
                    patch.object(c,'inspect_source',return_value=proof),\
                    patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),\
                    patch.object(live,'run_loop',side_effect=no_model):
                result=worker.execute(spec,ROOT,work,checkpoint,manifest=manifest,max_new_controller_calls=814,allow_materialization=True)
                write_once(work/'native-result.json',result);checkpoint('native_finished')
            self.assertIsNone(result['error']);self.assertEqual(len(checks),1)
            self.assertEqual(result['cache']['ready_items'],5)
            self.assertEqual(result['new_known_cost_floor'],{'input_tokens':0,'output_tokens':0})
            self.assertEqual(result['campaign_known_cost_floor'],{'input_tokens':3217108,'output_tokens':65845})
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))
            for reason,metrics in barriers:
                if reason!='clean_boundary_import_committed_before_provider':self.assertEqual(metrics['sqlite_backup_bytes'],0)
            restored=base/'r';DeltaCheckpoints(base/'s',{'work':restored},lambda:None,cp.binding).restore()
            state=RunState(Ledger(restored/'native/session').read())
            self.assertEqual(state.usage(),result['components']['controller'])
            self.assertEqual((state.usage()['requests'],state.usage()['actions']),(516,509))
            self.assertEqual(state.in_flight['request_id'],checks[0]);self.assertEqual(state.usage()['verified_pre_provider_abort_requests'],1)
            self.assertEqual(state.receipts[c.source.OLD_REQUEST]['status'],'unknown')
        self.assertEqual(digest(source_db),before)


if __name__=='__main__':main()
