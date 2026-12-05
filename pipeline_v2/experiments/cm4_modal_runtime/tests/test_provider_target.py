"""Actual provider adapters with typed local Modal handles; no RPC/network."""
from copy import deepcopy
from pathlib import Path
import socket
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_modal_runtime import matched_retrieval as matched
from pipeline_v2.experiments.cm4_modal_runtime.fresh_case import FUNCTION_IDS
from pipeline_v2.experiments.cm4_modal_runtime.compute.providers import ModalEmbedding, ModalRanking
from .test_relocated_bindings import RelocatedBindingsTests, ROOT


class TypedModal:
    def __init__(self, wrong=None):
        self.lookups=[];self.hydrations=[];self.spawns=[];self.wrong=wrong
        self.Cls=SimpleNamespace(from_name=self.from_name)

    def from_name(self,app,name,**kwargs):
        self.lookups.append((app,name,kwargs))
        owner=self
        kind='reranker' if name=='Reranker' else 'embedding'
        class Method:
            object_id='wrong-pin' if owner.wrong==kind else FUNCTION_IDS[kind]
            def hydrate(self):owner.hydrations.append(kind);return self
            def spawn(self,*args):owner.spawns.append((kind,args));return SimpleNamespace(object_id='offline')
        return lambda: SimpleNamespace(encode=Method(),score=Method())


class ProviderTargetTests(unittest.TestCase):
    def setUp(self):
        for name in ('connect','connect_ex'):
            p=patch.object(socket.socket,name,side_effect=AssertionError('No network'))
            p.start();self.addCleanup(p.stop)
        self.target=matched._execution_target(ROOT)
        self.plan={'execution_target':self.target,'bindings':{
            'embedding':{'function_id':FUNCTION_IDS['embedding'],'implementation':{}},
            'reranker':{'function_id':FUNCTION_IDS['reranker']}}}
        self.profile={'embedding':{'modal_app':'embedding-app','modal_class':'Embedding'}}

    def test_actual_adapters_explicit_main_new_ids_both_hydrated_before_spawn(self):
        modal=TypedModal()
        with patch.dict('sys.modules',{'modal':modal}):
            e,r=matched._target_providers(ROOT,self.plan,self.profile,None)
            self.assertIsInstance(e,ModalEmbedding);self.assertIsInstance(r,ModalRanking)
            self.assertEqual(modal.hydrations,['embedding','reranker'])
            self.assertFalse(modal.spawns)
            self.assertTrue(all(row[2]=={'environment_name':'main'} for row in modal.lookups))
            e.submit({'texts':['source']})
            r.submit({'request_id':'offline','query':'source','documents':['passage']})
            self.assertEqual(len(modal.spawns),2)

    def test_old_plan_ids_missing_target_and_bad_hydration_never_spawn(self):
        for mutate in ('missing','old_embedding','old_reranker'):
            plan=deepcopy(self.plan)
            if mutate=='missing':plan.pop('execution_target')
            else:plan['bindings'][mutate[4:]]['function_id']='fu-old-account'
            modal=TypedModal()
            with self.subTest(mutate=mutate),patch.dict('sys.modules',{'modal':modal}):
                with self.assertRaises(HarnessError):matched._target_providers(ROOT,plan,self.profile,None)
                self.assertFalse(modal.lookups);self.assertFalse(modal.spawns)
        for kind in ('embedding','reranker'):
            modal=TypedModal(wrong=kind)
            with self.subTest(kind=kind),patch.dict('sys.modules',{'modal':modal}):
                with self.assertRaises(HarnessError):matched._target_providers(ROOT,self.plan,self.profile,None)
                self.assertFalse(modal.spawns)

    def test_old_adapter_callers_keep_sdk_default_environment(self):
        modal=TypedModal()
        with patch.dict('sys.modules',{'modal':modal}):
            ModalEmbedding(self.profile,None,{},FUNCTION_IDS['embedding']).handle()
            ModalRanking(FUNCTION_IDS['reranker']).handle()
        self.assertTrue(all(row[2]=={} for row in modal.lookups))


class PreparedCheckpointTargetTests(RelocatedBindingsTests):
    # Reuses the real accepted-survey checkpoint and real fresh bindings, with
    # copied immutable deployment files; this is protocol evidence, not quality.
    def test_checkpoint_target_is_persisted_and_old_plan_rejected(self):
        saved=[]
        original=matched.storage.write
        def capture(path,value):
            if Path(path).name=='plan.json':saved.append(deepcopy(value))
            return original(path,value)
        with patch.object(matched.storage,'write',side_effect=capture):
            self.test_actual_t1_checkpoint_prepare_real_bindings_zero_provider()
        plan=saved[-1]
        self.assertEqual(plan['execution_target'],matched._execution_target(self.root))
        for kind in ('embedding','reranker'):
            self.assertEqual(plan['bindings'][kind]['function_id'],FUNCTION_IDS[kind])
        with TemporaryDirectory(dir=self.root) as d:
            for change in ('missing','old_embedding','old_reranker'):
                old=deepcopy(plan)
                if change=='missing':old.pop('execution_target')
                else:old['bindings'][change[4:]]['function_id']='fu-old-account'
                folder=Path(d)/change
                folder.mkdir()
                original(folder/'plan.json',old)
                with self.subTest(change=change),self.assertRaises(HarnessError):
                    matched._load_plan(self.root,folder,self.manifest)


if __name__=='__main__':unittest.main()
