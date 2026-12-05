"""Pinned successor admission and preserved paid accounting; no Modal calls."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from pipeline_v2.deployments.modal_cm4_runtime import catalog_recovery_service as service
from pipeline_v2.experiments.cm4_modal_runtime import catalog_recovery as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from .test_matched_retry import Owners as BaseOwners

ROOT=Path(__file__).resolve().parents[4]
OUT=ROOT/'pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204'

class Owners(BaseOwners):
    def pop(self,key):return self.values.pop(key)


class CatalogServiceTests(TestCase):
    def setUp(self):
        snapshot=read_json(OUT/'remote-proof.json')
        self.owners=Owners(deepcopy(snapshot['owners']))
        self.original=deepcopy(snapshot['owners'])
        self.config=service.launch('a'*64,read_json(OUT/'source-contract.json'))
        self.task=deepcopy(snapshot['task'])
        self.graph=[{'call_id':core.SOURCE_CALL,'task_id':core.SOURCE_TASK,
            'status':'SUCCESS','children':[],
            'input_id':snapshot['graph'][0]['input_id']}]
        self.kw={'inspect_task':lambda _:self.task,'load_graph':lambda:self.graph}

    def test_exact_scope_keeps_original_owner_and_grant_and_spends_remaining_only(self):
        grant=service.claim(self.owners,self.config,**self.kw)
        self.assertEqual(self.owners.get(core.OLD_GRANT),self.original[core.OLD_GRANT])
        self.assertEqual(self.owners.get('global-cpu-owner'),core.OWNER)
        self.assertEqual(grant['value']['controller_requests_remaining'],1080)
        self.assertEqual(grant['value']['helper_requests_remaining'],{'embedding':15,'reranker':3})
        self.assertFalse(grant['value']['allowance_reset'])
        with self.assertRaises(RuntimeError):service.claim(self.owners,self.config,**self.kw)

    def test_reject_contract_tamper_and_quota_reset(self):
        for key,value in [('max_new_controller_calls',1109),('allowance_reset',True),('target_run_id','another')]:
            changed=deepcopy(self.config);changed[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):
                service.validate_config(changed,'a'*64,service.RUN)
        changed=deepcopy(self.config);changed['source_contract']['remaining']['controller']+=1
        with self.assertRaises(ValueError):service.validate_config(changed,'a'*64,service.RUN)

    def test_reject_changed_owner_grant_nonterminal_or_active_child(self):
        for kind in ('owner','grant','unfinished','child','input'):
            with self.subTest(kind=kind):
                self.setUp()
                if kind=='owner':self.owners.values['global-cpu-owner']={'run_id':'foreign'}
                elif kind=='grant':self.owners.values[core.OLD_GRANT]['controller_requests']+=1
                elif kind=='unfinished':self.task['finished_at']=0
                elif kind=='child':self.graph[0]['children']=[{'status':'PENDING'}]
                else:self.graph[0]['input_id']='in-foreign'
                with self.assertRaises(RuntimeError):service.inspect_predecessor(self.config,self.owners,**self.kw)

    def test_unknown_failure_retains_owner_and_terminal_release_is_idempotent(self):
        grant=service.claim(self.owners,self.config,**self.kw)
        self.assertFalse(service.finish(self.owners,self.config,grant,{'status':'failure','error':{'message':'x'}}))
        self.assertEqual(self.owners.get('global-cpu-owner'),core.OWNER)
        result={'status':'complete','error':None,'unknown_cost':{'input_tokens':0,'output_tokens':0},'terminal_review':{}}
        self.assertTrue(service.finish(self.owners,self.config,grant,result))
        self.assertIsNone(self.owners.get('global-cpu-owner'))
        self.owners.values['global-cpu-owner']={'run_id':'later'}
        self.assertTrue(service.finish(self.owners,self.config,grant,result))
        self.assertEqual(self.owners.get('global-cpu-owner'),{'run_id':'later'})
        self.assertEqual(self.owners.get(core.OLD_GRANT),self.original[core.OLD_GRANT])
