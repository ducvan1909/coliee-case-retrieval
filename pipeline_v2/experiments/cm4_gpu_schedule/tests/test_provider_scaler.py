"""SDK-shaped scaler regression: pools belong to class instances, inputs to methods."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import socket
import unittest
from unittest.mock import Mock,patch

import modal
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_gpu_schedule.providers import ModalEmbedding,ModalRanking,exclusive_phase_update
from pipeline_v2.experiments.cm4_gpu_schedule.runner import PhaseLease
from pipeline_v2.experiments.cm4_gpu_schedule.journal import RPCJournal


class ProviderScalerTests(unittest.TestCase):
    def setUp(self):
        for name in ('connect','connect_ex'):
            p=patch.object(socket.socket,name,side_effect=AssertionError('No network in scaler tests'));p.start();self.addCleanup(p.stop)

    def providers(self):
        return (ModalEmbedding({'embedding':{'modal_app':'offline','modal_class':'Embedder'}},None,None,'fu-embed'),
                ModalRanking('fu-rank'))

    def test_scaler_uses_pinned_instance_and_spawn_uses_its_method(self):
        services=[];updates=[];submissions=[]
        def lookup(app,name):
            def factory():
                method=SimpleNamespace(object_id='fu-embed'if name=='Embedder'else'fu-rank')
                method.hydrate=lambda:method
                method.spawn=lambda *args:submissions.append((name,args))or SimpleNamespace(object_id='fc-offline')
                def forbidden(**kw):raise modal.exception.InvalidError('Cannot call .update_autoscaler() on a method.')
                method.update_autoscaler=forbidden
                instance=SimpleNamespace(encode=method,score=method,
                    update_autoscaler=lambda **kw:updates.append((name,kw)))
                services.append(instance);return instance
            return factory
        embed,rank=self.providers();callback=exclusive_phase_update(embed,rank);lease=PhaseLease(callback)
        with patch('modal.Cls.from_name',side_effect=lookup)as resolve:
            for name in ('embedding','reranker'):lease.enter(name);lease.exit(name)
            self.assertEqual(len(updates),4);self.assertEqual(len(services),2);self.assertEqual(resolve.call_count,2)
            self.assertFalse(submissions)
            embed.submit({'texts':['mechanical protocol fixture']})
            rank.submit({'request_id':'r','query':'q','documents':['d']})
            self.assertEqual([x[0]for x in submissions],['Embedder','Reranker'])
            self.assertIs(embed.instance,services[0]);self.assertIs(rank.instance,services[1])
            self.assertTrue(all(settings=={'min_containers':0,'max_containers':1,'scaledown_window':2}for _,settings in updates))
        with self.assertRaises(HarnessError):callback('invalid-phase',{})

    def test_real_sdk_instance_contract_without_hydration_or_remote_update(self):
        self.assertEqual(modal.__version__,'1.5.3')
        for provider,method_name,pin in zip(self.providers(),('encode','score'),('fu-embed','fu-rank')):
            instance=modal.Cls.from_name('offline-contract','Service')()
            method=getattr(instance,method_name)
            calls=[]
            def local_update(self,**settings):calls.append((self,settings))
            with patch('modal.Cls.from_name',return_value=lambda:instance),\
                 patch.object(type(method),'hydrate',return_value=SimpleNamespace(object_id=pin)),\
                 patch.object(type(instance),'update_autoscaler',new=local_update):
                provider.update_autoscaler(min_containers=0,max_containers=1,scaledown_window=2)
                self.assertEqual(calls,[(instance,{'min_containers':0,'max_containers':1,'scaledown_window':2})])
                self.assertIs(provider.instance,instance)

    def test_pin_mismatch_cannot_update_scaler_or_admit_rpc(self):
        embed,rank=self.providers();update=Mock()
        wrong=SimpleNamespace(hydrate=lambda:SimpleNamespace(object_id='fu-wrong'))
        instance=SimpleNamespace(encode=wrong,score=wrong,update_autoscaler=update)
        with TemporaryDirectory()as temp,patch('modal.Cls.from_name',return_value=lambda:instance):
            journal=RPCJournal(temp,{'embedding':{'max_requests':1,'max_input_tokens':1}})
            for provider in (embed,rank):
                with self.assertRaises(HarnessError):provider.update_autoscaler(min_containers=0)
                self.assertIsNone(provider.method);self.assertIsNone(provider.instance)
            update.assert_not_called();self.assertFalse(journal.admissions())


if __name__=='__main__':unittest.main()
