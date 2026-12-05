"""Actual-gen300 account continuation: immutable history and target-only new effects."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import shutil
import socket
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime import account_migration as migration, worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan
from pipeline_v2.deployments.modal_cm4_runtime.recovery_service import carry_helpers
from pipeline_v2.experiments.context_manager_v2 import live, citation_contract

ROOT=Path(__file__).resolve().parents[4]
SOURCE=ROOT/'cache/cm4-account-source-gen300-20261130'
SOURCE_MANIFEST=ROOT/'cache/cm4-modal-overlay-20261130-recovery-final/manifest.json'
OLD_WAVE=ROOT/'cache/cm4-modal-overlay-20261130-manifestfix/manifest.json'
TARGET=ROOT/'cache/cm4-account-target-20261130.json'


def current_manifest():
    manifest=read_json(SOURCE_MANIFEST)
    names=set(manifest['code'])|{'pipeline_v2/experiments/cm4_modal_runtime/account_migration.py'}
    for name in names:
        path=ROOT/name
        manifest['code'][name]=digest(path)
        manifest['files'][name]={'sha256':digest(path),'bytes':path.stat().st_size}
    return manifest


class AccountMigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory(dir=ROOT/'cache')
        cls.home=Path(cls.temp.name)
        cls.envelope=cls.home/'source'
        shutil.copytree(SOURCE,cls.envelope)
        shutil.copyfile(SOURCE_MANIFEST,cls.envelope/'source-manifest.json')
        shutil.copyfile(OLD_WAVE,cls.envelope/'oldwave-manifest.json')
        shutil.copyfile(TARGET,cls.envelope/'target-runtime.json')
        cls.contract=migration.source_contract(cls.envelope)
        cls.proof=migration.inspect_source(ROOT,cls.envelope,cls.contract)
        cls.events=Ledger(cls.envelope/'restored/work/native/session').read()

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_actual_pending_receipt_usage_and_campaign_not_double_counted(self):
        proof=self.proof
        self.assertEqual(proof['controller_baseline']['requests'],398)
        self.assertEqual(proof['controller_baseline']['actions'],392)
        self.assertEqual(proof['campaign']['known_input_tokens'],2726808)
        self.assertEqual(proof['campaign']['known_output_tokens'],56375)
        self.assertEqual(proof['campaign']['remaining_child_allowance'],{'controller':931,'embedding':7,'reranker':8})
        self.assertFalse(proof['last_request']['event_reconciliation_required'])

    def test_wrong_target_or_contract_rejected_without_provider(self):
        target=read_json(TARGET)
        for changed in ({**target,'workspace':'aitestvip1'},
                        {**target,'function_ids':{**target['function_ids'],'embedding':'fu-kux9tS4zahyx6OgQXrhfN5'}}):
            with self.assertRaises(ValueError):migration.validate_target(ROOT,changed)
        with self.assertRaises(ValueError):migration.inspect_source(ROOT,self.envelope,{**self.contract,'source_generation':377})

    def test_seed_exact_prefix_and_pending_action_idempotent_no_new_receipt(self):
        with TemporaryDirectory(dir=self.home) as directory:
            ledger=Ledger(Path(directory)/'native/session')
            first=deepcopy(self.events[0]);first.pop('seq');first['config']['identity']['run_id']='new-account-child'
            with ledger.writer() as db:Ledger.append(db,**first)
            engine=SimpleNamespace(harness=SimpleNamespace(ledger=ledger),_runtime=SimpleNamespace(invalidate=lambda:None))
            with patch.object(migration,'inspect_source',return_value=self.proof):
                result=migration.seed_engine(engine,ROOT,{},self.contract,self.envelope)
                before=digest(ledger.path/'events.sqlite3')
                self.assertEqual(migration.seed_engine(engine,ROOT,{},self.contract,self.envelope),result)
                self.assertEqual(digest(ledger.path/'events.sqlite3'),before)
            rows=ledger.read();state=RunState(rows)
            self.assertEqual(rows[1:],self.events[1:])
            self.assertEqual(len(rows),1583)
            self.assertEqual(state.usage(),self.proof['controller_baseline'])
            self.assertEqual(state.pending_action['request_id'],migration.REQUEST)

    def test_cache_keeps_old_bindings_but_freezes_future_wave_with_new_target_ids(self):
        events=self.events
        context=deepcopy(next(e['cm_context'] for e in reversed(events) if 'cm_context' in e))
        state=SimpleNamespace(in_flight=None,pending_action=None,active_action=None,final=None)
        engine=SimpleNamespace(state=lambda:state,context=lambda:context,_events=lambda:events,
            dual_search=lambda *_: (_ for _ in ()).throw(AssertionError('No live search')),
            harness=SimpleNamespace(identity=SimpleNamespace(query_id='065831.txt'),hybrid_search=None))
        target=read_json(TARGET)
        old_wave=read_json(next((self.envelope/'restored/work/waves').glob('*/plan.json')))
        with TemporaryDirectory(dir=self.home) as directory:
            work=Path(directory)
            carry_helpers(self.envelope/'restored/work',work)
            with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')):
                manager=CloudCacheManager(engine,ROOT,current_manifest(),work,lambda _:None,
                    allow_materialization=True,helper_limits=self.proof['helpers']['limits'],execution_target=target,
                    historical_manifest_paths=[self.envelope/'source-manifest.json',self.envelope/'oldwave-manifest.json']).install()
                try:
                    self.assertEqual(manager.registry.caches[1].plan['bindings'],old_wave['bindings'])
                    plan=manager.missing_plan(context)
                    self.assertEqual(plan['runtime']['embedding_function_id'],target['function_ids']['embedding'])
                    self.assertEqual(plan['runtime']['reranker_function_id'],target['function_ids']['reranker'])
                    self.assertEqual(plan['bindings']['embedding']['function_id'],target['function_ids']['embedding'])
                    self.assertEqual(manager.journal.usage()['embedding']['physical_requests'],16)
                    ready=manager.registry.ready(context)
                    self.assertTrue(ready)
                    item=next(iter(ready.values()))
                    self.assertIsNotNone(engine.dual_search(item['action'],None,None))
                    self.assertEqual(manager.journal.usage()['embedding']['physical_requests'],16)
                finally:manager.close()

    def test_worker_normal_dispatches_pending98_once_without_provider_or_receipt_reconciliation(self):
        with TemporaryDirectory(dir=self.home) as directory:
            base=Path(directory);manifest=current_manifest();manifest_path=base/'manifest.json';write_once(manifest_path,manifest)
            work=base/'work';work.mkdir()
            # Source proof itself is exercised on the real sealed source by
            # setUpClass. Reuse it to isolate normal worker integration from a
            # second complete source scan within this same test process.
            with patch.object(migration,'inspect_source',return_value=self.proof):
                spec=migration.migrated_spec(ROOT,manifest_path,work,self.envelope,self.contract,authorized=True)
                carry_helpers(self.envelope/'restored/work',work)
                checks=[]
                def no_new_call(engine,transport,trace,**kwargs):
                    state=engine.state()
                    self.assertEqual(state.usage()['requests'],398)
                    self.assertEqual(state.usage()['actions'],393)
                    self.assertFalse(state.pending_action)
                    self.assertEqual(len([e for e in engine._events() if e['kind']=='request_reconciled']),1)
                    summary=citation_contract.reduce(engine.context())
                    self.assertEqual(summary['citation_decisions'],142)
                    self.assertEqual(summary['unresolved_citation_decisions'],125)
                    self.assertEqual(summary['prediction'],['004268.txt'])
                    checks.append(True)
                with patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')),patch.object(live,'run_loop',side_effect=no_new_call),patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan):
                    result=worker.execute(spec,ROOT,work,lambda _:None,manifest=manifest,max_new_controller_calls=931,allow_materialization=True)
            self.assertEqual(checks,[True])
            self.assertIsNone(result['error'])
            self.assertEqual(result['new_known_cost_floor'],{'input_tokens':0,'output_tokens':0})
            self.assertEqual(result['campaign_known_cost_floor'],{'input_tokens':2726808,'output_tokens':56375})
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))


if __name__=='__main__':unittest.main()
