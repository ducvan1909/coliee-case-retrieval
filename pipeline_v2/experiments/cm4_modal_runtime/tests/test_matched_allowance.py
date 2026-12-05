"""Reload budget tampering and external successor-grant binding; no RPC."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import matched_retrieval as m

ROOT=Path(__file__).resolve().parents[4]


class MatchedAllowanceTests(unittest.TestCase):
    def setUp(self):
        self.prior={'reservation':{'input_tokens':51,'logical_items':1},
                    'provider_spawn_proven_not_reached':True,'predecessor_call_id':m.PIN_FAILURE_CALL}
        self.survey={'fixture':'budget reload only; no legal decision'}
        self.plan={'version':m.VERSION,'runtime_profile':m.runtime_profile.descriptor(),'code':{},
                   'query_case':m.QUERY,'source_hash':sha256((ROOT/'data/task1_train_files_2026/cases'/m.QUERY).read_bytes()).hexdigest(),
                   'execution_target':m._execution_target(ROOT),
                   'bindings':{'embedding':{},'reranker':{}},'survey_sha256':fingerprint(self.survey),
                   'limits':m._effective_limits(self.prior),'prior_admission':deepcopy(self.prior),
                   'controller_requests':0,'pool_limit':50,'review_limit':10}
        for kind in ('embedding','reranker'):
            self.plan['bindings'][kind]['function_id']=self.plan['execution_target']['function_ids'][kind]

    def load(self,plan,prior):
        with TemporaryDirectory(dir=ROOT/'cache') as d:
            m.storage.write(Path(d)/'plan.json',plan)
            m.storage.write(Path(d)/'survey.json',self.survey)
            return m._load_plan(ROOT,d,{'code':{}},prior_admission=prior)

    def test_exact_successor_budget_reloads_without_reset(self):
        plan=self.load(self.plan,self.prior)
        self.assertEqual(plan['limits']['embedding']['max_requests'],45)
        self.assertEqual(plan['limits']['embedding']['max_input_tokens'],522669)
        self.assertEqual(plan['limits']['reranker'],m._effective_limits()['reranker'])

    def test_resealed_caps_types_and_removed_prior_rejected(self):
        for change in ('inflate','float','bool','remove_prior','wrong_call','wrong_reservation','unbound'):
            plan=deepcopy(self.plan);prior=self.prior
            if change=='inflate':plan['limits']['embedding']['max_requests']=9999
            elif change=='float':plan['limits']['embedding']['max_requests']=45.0
            elif change=='bool':plan['prior_admission']['reservation']['logical_items']=True
            elif change=='remove_prior':plan.pop('prior_admission');plan['limits']=m._effective_limits()
            elif change=='wrong_call':plan['prior_admission']['predecessor_call_id']='fc-other'
            elif change=='wrong_reservation':plan['prior_admission']['reservation']['input_tokens']=50
            else:prior=None
            with self.subTest(change=change),self.assertRaises(HarnessError):self.load(plan,prior)

    def test_existing_prepare_cannot_drop_external_prior(self):
        plan=deepcopy(self.plan);plan.pop('prior_admission');plan['limits']=m._effective_limits()
        with TemporaryDirectory(dir=ROOT/'cache') as d:
            m.storage.write(Path(d)/'plan.json',plan)
            m.storage.write(Path(d)/'survey.json',self.survey)
            with self.assertRaises(HarnessError):
                m.prepare_from_checkpoint(ROOT,'unused',d,{'code':{}},prior_admission=self.prior)


if __name__=='__main__':unittest.main()
