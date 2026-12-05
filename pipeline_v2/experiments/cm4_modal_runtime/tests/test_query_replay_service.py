"""Replay admission is new, bounded, and cannot reset paid predecessor state."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from pipeline_v2.deployments.modal_cm4_runtime import query_replay_service as service
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_modal_runtime import handoff_prepare

ROOT=Path(__file__).resolve().parents[4]
SOURCE=ROOT/'pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204'


class Owners:
    def __init__(self,data):self.data=deepcopy(data)
    def get(self,k):return deepcopy(self.data.get(k))
    def put(self,k,v,skip_if_exists=False):
        if skip_if_exists and k in self.data:return False
        self.data[k]=deepcopy(v);return True
    def pop(self,k):return self.data.pop(k)


class QueryReplayServiceTests(TestCase):
    def setUp(self):
        contract=read_json(SOURCE/'source-contract.json')
        self.config=service.launch('a'*64,contract)
        old=read_json(SOURCE/'remote-proof.json')['owners'][service.core.OLD_GRANT]
        self.owners=Owners({service.core.OLD_GRANT:old,service.prior.FENCE+':terminal':{
            'manifest_sha256':service.PRIOR_MANIFEST,'run_id':service.prior.RUN,'status':'partial',
            'terminal_review':{'sha256':service.PRIOR_REVIEW_SHA}}})
        self.original=deepcopy(self.owners.data)

    def test_claim_new_once_fence_preserves_original_grant_and_known_terminal(self):
        grant=service.claim(self.owners,self.config,'a'*24)
        self.assertEqual(self.owners.get(service.core.OLD_GRANT),self.original[service.core.OLD_GRANT])
        self.assertEqual(self.owners.get(service.prior.FENCE+':terminal'),self.original[service.prior.FENCE+':terminal'])
        self.assertEqual(grant['value']['query_generation_calls'],21)
        self.assertEqual(grant['value']['review_controller_calls'],1059)
        self.assertEqual(29+21+1059,grant['value']['combined_controller_cap'])
        with self.assertRaises(RuntimeError):service.claim(self.owners,self.config,'a'*24)

    def test_foreign_owner_or_changed_prior_grant_terminal_blocks_before_claim(self):
        for mode in ('owner','grant','terminal'):
            with self.subTest(mode=mode):
                self.setUp()
                if mode=='owner':self.owners.data['global-cpu-owner']={'run_id':'foreign'}
                elif mode=='grant':self.owners.data[service.core.OLD_GRANT]['controller_requests']+=1
                else:self.owners.data[service.prior.FENCE+':terminal']['terminal_review']['sha256']='b'*64
                with self.assertRaises(RuntimeError):service.claim(self.owners,self.config,'a'*24)
                self.assertIsNone(self.owners.get(service.FENCE))

    def test_config_cannot_expand_scope_import_old_cache_or_fresh_survey(self):
        for field,value in [('max_new_controller_calls',1088),('query_generation_calls',22),
            ('allowance_reset',True),('import_old_retrieval_cache',True),('import_old_review_decisions',True)]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                service.validate_config({**self.config,field:value},'a'*64,service.RUN)

    def test_failed_unknown_generation_keeps_owner_but_clean_terminal_release_is_idempotent(self):
        grant=service.claim(self.owners,self.config,'a'*24)
        self.assertFalse(service.finish(self.owners,self.config,grant,{'status':'failure','error':{'type':'fixture'}}))
        self.assertEqual(self.owners.get('global-cpu-owner'),grant['value']['owner'])
        result={'status':'partial','error':None,'unknown_cost':{'input_tokens':False,'output_tokens':False},'terminal_review':{}}
        self.assertTrue(service.finish(self.owners,self.config,grant,result))
        self.assertIsNone(self.owners.get('global-cpu-owner'))
        self.owners.data['global-cpu-owner']={'run_id':'later'}
        self.assertTrue(service.finish(self.owners,self.config,grant,result))
        self.assertEqual(self.owners.get('global-cpu-owner'),{'run_id':'later'})

    def test_closed_plan_counts_generation_and_review_without_counting_history_as_new(self):
        from tempfile import TemporaryDirectory
        from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            folder=Path(d);(folder/'bundle').mkdir()
            for n in ('manifest.json','base-manifest.json','overlay.tar','archive-reference.json'):
                (folder/'bundle'/n).write_text('{}',encoding='utf-8')
            write_once(folder/'launch.json',self.config)
            request=handoff_prepare._default_request();request.update(stage=service.STAGE,run_id=service.RUN)
            meta={'execution_target':{},'source_fingerprint':'f'*64}
            manifest={'remaining_budgets':{'embedding':{'max_requests':0},'reranker':{'max_requests':0}}}
            plan=handoff_prepare._plan(folder,request,meta,manifest,self.config)
            self.assertEqual(plan['provider_request_caps'],{'controller':1080,'embedding':46,'reranker':24})
            self.assertEqual(plan['max_new_controller_calls'],1059)
            self.assertEqual(plan['model_calls_authorized'],1150)
