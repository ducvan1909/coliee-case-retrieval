"""Successor ownership is fenced without opening a gap in the B owner."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main

from pipeline_v2.deployments.modal_cm4_runtime import survey_b_resume_service as service
from pipeline_v2.experiments.cm4_modal_runtime import survey_b_resume as core,survey_ab
from .test_resume_service import MemoryOwners
from .test_survey_b_resume import fixture


class Owners(MemoryOwners):
    def pop(self,key):return self.entries.pop(key)


class ResumeServiceTests(TestCase):
    def source(self,d):
        _,contract=fixture(Path(d))
        owners=Owners({'global-cpu-owner':contract['source_owner'],
            survey_ab.grant_key('B'):contract['source_grant'],'old-unrelated':{'reserve':True}})
        return contract,owners,service.launch('c'*64,contract)

    def test_claim_keeps_owner_and_historical_grants_and_rejects_duplicate(self):
        with TemporaryDirectory()as d:
            c,owners,config=self.source(d);before=deepcopy(owners.entries)
            value=service.claim(owners,config)
            self.assertEqual(owners.get('global-cpu-owner'),before['global-cpu-owner'])
            self.assertEqual(owners.get(survey_ab.grant_key('B')),before[survey_ab.grant_key('B')])
            self.assertEqual(owners.get('old-unrelated'),before['old-unrelated'])
            self.assertEqual(value['max_new_controller_calls'],1096)
            with self.assertRaises(RuntimeError):service.claim(owners,config)

    def test_owner_change_prevents_claim(self):
        with TemporaryDirectory()as d:
            c,owners,config=self.source(d);owners.entries['global-cpu-owner']={'foreign':True}
            with self.assertRaises(RuntimeError):service.claim(owners,config)
            self.assertNotIn(service.FENCE,owners.entries)

    def test_failure_pending_or_unknown_never_releases_owner(self):
        with TemporaryDirectory()as d:
            c,owners,config=self.source(d);grant=service.claim(owners,config)
            clean={'status':'partial','error':None,'unknown_cost':{'input_tokens':False,'output_tokens':False,'latency_ms':True},
                'components':{'controller':{'requests':13,'actions':13}},
                'cost':{'input_tokens':79473,'output_tokens':2222},
                'survey_b_resume':{'contract':c},'operational_state':{
                    'in_flight':False,'active_action':False,'pending_action':False,'unknown_effects':0}}
            for key in ('in_flight','active_action','pending_action','unknown_effects'):
                bad=deepcopy(clean);bad['operational_state'][key]=True if key!='unknown_effects' else 1
                self.assertFalse(service.finish(owners,config,grant,bad))
                self.assertEqual(owners.get('global-cpu-owner'),c['source_owner'])
            bad=deepcopy(clean);bad['status']='failure'
            self.assertFalse(service.finish(owners,config,grant,bad))
            self.assertTrue(service.finish(owners,config,grant,clean))
            self.assertIsNone(owners.get('global-cpu-owner'))
            self.assertEqual(owners.get(service.FENCE),grant)
            self.assertEqual(owners.get(survey_ab.grant_key('B')),c['source_grant'])

    def test_inflated_allowance_and_foreign_namespace_rejected(self):
        with TemporaryDirectory()as d:
            _,_,config=self.source(d)
            for key,value in (('max_new_controller_calls',1109),('target_run_id','fresh-B'),('allowance_reset',True)):
                with self.subTest(key=key),self.assertRaises(ValueError):
                    service.validate_config({**config,key:value},'c'*64,core.TARGET)


if __name__=='__main__':main()
