from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import fresh_case as f
from pipeline_v2.experiments.cm4_modal_runtime.runtime_profile import fresh_descriptor as descriptor
from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as service
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,read_json,digest
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import fresh_compute_bindings,verify_legacy_bindings
from .test_resume_service import MemoryOwners
from .test_fresh_case_worker import ROOT,current_manifest


class FreshCaseTests(TestCase):
    def config(self):return {'version':service.VERSION,'manifest_sha256':'a'*64,'target_run_id':service.RUN,
        'query_contract':f.contract(),'runtime_profile':descriptor(),'allow_provider_execution':True,'max_new_controller_calls':1109,
        'allow_materialization':True,'independent_case_authorized':True,'import_historical_work':False}

    def test_scope_rejects_import_old_case_and_inflated_budget(self):
        cfg=self.config();service.validate_config(cfg,'a'*64,service.RUN)
        for key,value in (('import_historical_work',True),('max_new_controller_calls',1329),
                ('allow_materialization',False),('independent_case_authorized',False)):
            with self.subTest(key=key),self.assertRaises(ValueError):service.validate_config({**cfg,key:value},'a'*64,service.RUN)
        bad=deepcopy(cfg);bad['query_contract']['query_id']='065831.txt'
        with self.assertRaises(ValueError):service.validate_config(bad,'a'*64,service.RUN)

    def test_direct_worker_cannot_unmark_legacy_fresh_spec(self):
        from pipeline_v2.experiments.cm4_modal_runtime import worker
        for version in ('cm4-independent-fresh-case-v1','cm4-independent-fresh-case-v2',
                        'cm4-independent-fresh-case-v3','cm4-independent-fresh-case-v4',
                        'cm4-independent-fresh-case-v5'):
            with self.subTest(version=version),self.assertRaisesRegex(ValueError,'Legacy fresh execution retired'):
                worker.execute({'version':version},ROOT,ROOT/'cache',lambda _:None)

    def test_grant_is_per_new_case_and_cannot_resend(self):
        owners=MemoryOwners({'historical-grant':{'reserve':69}});before=deepcopy(owners.entries)
        grant=service.claim(owners,self.config(),'a'*24)
        self.assertEqual(owners.get('historical-grant'),before['historical-grant'])
        self.assertEqual(grant['value']['imported_events'],0)
        self.assertEqual(owners.get('global-cpu-owner'),grant['value']['owner'])
        with self.assertRaises(RuntimeError):service.claim(owners,self.config(),'a'*24)
        self.assertEqual(len(owners.entries),3)

    def test_existing_global_owner_is_not_reclaimed(self):
        owners=MemoryOwners({'global-cpu-owner':{'unknown':'prior'}})
        with self.assertRaises(RuntimeError):service.claim(owners,self.config(),'a'*24)
        self.assertNotIn(service.GRANT_KEY,owners.entries)

    def test_projected_new_bindings_preserve_original_template_and_never_bless_legacy(self):
        plan=read_json(ROOT/'cache/gw3/plan.json');before=deepcopy(plan);sha=digest(ROOT/'cache/gw3/plan.json')
        manifest=current_manifest();new=fresh_compute_bindings(ROOT,manifest,plan)
        self.assertEqual(new['snapshot'],plan['bindings']['snapshot'])
        self.assertEqual(new['embedding'],plan['bindings']['embedding'])
        self.assertEqual(new['reranker'],plan['bindings']['reranker'])
        self.assertNotEqual(new['code'],plan['bindings']['code'])
        self.assertEqual(plan,before);self.assertEqual(digest(ROOT/'cache/gw3/plan.json'),sha)
        with self.assertRaises(Exception):verify_legacy_bindings(ROOT,manifest,plan)

    def test_spec_is_fresh_and_model_budget_query_tamper_is_rejected(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            work=Path(d)/'w';m=current_manifest();mp=Path(d)/'m.json';write_once(mp,m)
            spec=f.make_spec(ROOT,mp,work,authorized=True)
            self.assertEqual(spec['query_id'],'053591.txt');self.assertEqual(spec['settings']['query_id'],'053591.txt')
            self.assertEqual(spec['controller_budget']['max_requests'],1109)
            self.assertEqual(spec['blocked_queries'],[]);self.assertEqual(spec['campaign']['known_input_tokens'],0)
            self.assertNotIn('continuation',spec);f.validate_spec(spec,m,ROOT,work,allow_execution=True)
            for key,value in (('query_id','065831.txt'),('blocked_queries',[{'unknown':'old'}]),
                    ('inherited_parent_state',True)):
                with self.subTest(key=key),self.assertRaises(ValueError):f.validate_spec({**spec,key:value},m,ROOT,work,allow_execution=True)
            bad=deepcopy(spec);bad['controller_budget']['max_requests']+=1
            with self.assertRaises(ValueError):f.validate_spec(bad,m,ROOT,work,allow_execution=True)
            changed=deepcopy(spec);changed['model_pin']['revision']='foreign'
            with self.assertRaises(ValueError):f.validate_spec(changed,m,ROOT,work,allow_execution=True)


if __name__=='__main__':main()
