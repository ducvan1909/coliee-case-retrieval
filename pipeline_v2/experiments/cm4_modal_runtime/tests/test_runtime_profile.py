from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main

from pipeline_v2.experiments.cm4_modal_runtime import runtime_profile as profile, fresh_case as fresh
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from pipeline_v2.deployments.modal_cm4_runtime import fresh_case_service as service
from .test_fresh_case_worker import ROOT, current_manifest


class ConsolidatedProfileTests(TestCase):
    def test_expanded_fresh_allowance_is_explicit_without_mutating_base_or_once_fence(self):
        manifest=current_manifest();base=deepcopy(manifest['remaining_budgets'])
        with TemporaryDirectory(dir=ROOT/'cache') as directory:
            root=Path(directory);mp=root/'manifest.json';write_once(mp,manifest)
            spec=fresh.make_spec(ROOT,mp,root/'work')
            self.assertEqual(manifest['remaining_budgets'],base)
            self.assertEqual(spec['controller_budget'],base['controller'])
            self.assertEqual(spec['embedding_budget']['max_requests'],46)
            self.assertEqual(spec['embedding_budget']['max_input_tokens'],522720)
            self.assertEqual(spec['reranker_budget']['max_requests'],24)
            self.assertEqual(spec['reranker_budget']['max_reserved_tokens'],149684224)
            self.assertEqual(spec['settings']['embedding_budget'],spec['embedding_budget'])
            self.assertEqual(spec['campaign']['remaining_child_allowance'],{'controller':1109,'embedding':46,'reranker':24})
            self.assertEqual(spec['runtime_profile']['version'],'cm4-consolidated-runtime-v6')
            self.assertEqual(spec['options']['source_query_contract'],'cm4-source-bound-v5')
            self.assertEqual(spec['options']['retrieval_policy'],'retrieval_query_plus_attributed_source_v3')
            self.assertEqual(spec['options']['catalog_profile'],'compact_catalog_v2')
            self.assertEqual(spec['runtime_profile']['model_input']['catalog_profile'],'compact_catalog_v2')
            for component,field in [('embedding','max_requests'),('embedding','max_input_tokens'),('reranker','max_reserved_tokens')]:
                bad=deepcopy(spec);bad[component+'_budget'][field]+=1
                with self.assertRaises(ValueError):fresh.validate_spec(bad,manifest,ROOT,root/'work')
                bad=deepcopy(spec);bad[component+'_budget'][field]=float(bad[component+'_budget'][field])
                with self.assertRaises(ValueError):fresh.validate_spec(bad,manifest,ROOT,root/'work')
                bad=deepcopy(spec);bad['runtime_profile']['helper_allowance'][component][field]=float(bad['runtime_profile']['helper_allowance'][component][field])
                with self.assertRaises(ValueError):fresh.validate_spec(bad,manifest,ROOT,root/'work')
        self.assertEqual(service.RUN,'cpu-fresh-053591-oneway-decoder-20261204-01')
        self.assertEqual(service.GRANT_KEY,'independent-experiment:'+fresh.EXPERIMENT+':'+fresh.QUERY+':'+fresh.QUERY_SHA)

    def test_launch_claim_uses_same_once_key_and_effective_allowance(self):
        from .test_resume_service import MemoryOwners
        config=service.launch('a'*64);owners=MemoryOwners({})
        claim=service.claim(owners,config,'a'*24)
        self.assertEqual(claim['key'],service.GRANT_KEY)
        self.assertEqual(claim['value']['embedding_requests'],46)
        self.assertEqual(claim['value']['helper_allowance'],profile.ALLOWANCE)
        with self.assertRaises(RuntimeError):service.claim(owners,config,'a'*24)

    def test_new_fresh_pins_single_profile_and_rejects_every_legacy_option(self):
        with TemporaryDirectory(dir=ROOT/'cache') as directory:
            root=Path(directory);manifest=current_manifest();mp=root/'manifest.json';write_once(mp,manifest)
            spec=fresh.make_spec(ROOT,mp,root/'work')
            self.assertEqual(spec['runtime_profile'],profile.fresh_descriptor())
            self.assertFalse(spec['allow_provider_execution'])
            profile.validate_fresh(spec['runtime_profile'],spec['options'])
            fresh.validate_spec(spec,manifest,ROOT,root/'work')
            for key,value in [('survey_read_order','source_order'),('survey_pack_mode','single_v1'),
                              ('survey_boundary_policy','legacy_v1'),('retrieval_policy','locked_source_v1')]:
                bad=deepcopy(spec);bad['options'][key]=value
                with self.subTest(key=key),self.assertRaises(ValueError):
                    fresh.validate_spec(bad,manifest,ROOT,root/'work')
            bad=deepcopy(spec);bad.pop('runtime_profile')
            with self.assertRaises(ValueError):fresh.validate_spec(bad,manifest,ROOT,root/'work')
            for arm in ['A','B']:
                with self.assertRaisesRegex(ValueError,'retired'):
                    fresh.make_spec(ROOT,mp,root/'work',survey_arm=arm)

    def test_active_service_refuses_old_or_ab_launch_before_claim(self):
        config={'version':service.VERSION,'manifest_sha256':'a'*64,'target_run_id':service.RUN,
            'query_contract':fresh.contract(),'runtime_profile':profile.fresh_descriptor(),
            'allow_provider_execution':True,'max_new_controller_calls':1109,'allow_materialization':True,
            'independent_case_authorized':True,'import_historical_work':False}
        service.validate_config(config,'a'*64,service.RUN)
        for mutation in [{'version':'cm4-fresh-case-launch-v1'},{'version':'cm4-fresh-case-launch-v2'},{'version':'cm4-fresh-case-launch-v3'},{'version':'cm4-fresh-case-launch-v4'},{'survey_ab':{'arm':'B'}},
                         {'runtime_profile':{'version':'legacy'}}]:
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):
                service.validate_config({**config,**mutation},'a'*64,service.RUN)
        self.assertEqual(config['runtime_profile']['shortlist']['review_hit_limit'],10)


if __name__=='__main__':main()
