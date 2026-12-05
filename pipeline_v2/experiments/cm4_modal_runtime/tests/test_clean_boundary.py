"""Clean source and grant invariants, all local; never a Modal inference."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import clean_boundary as c,worker
from pipeline_v2.deployments.modal_cm4_runtime import clean_boundary_service as s
from .test_resume_service import MemoryOwners


class CleanBoundaryTests(TestCase):
    def config(self):
        part={'version':c.CONTRACT_VERSION,'source_checkpoint_sha256':c.source.GEN,'source_manifest_sha256':c.source.BUNDLE,
            'source_db_sha256':c.source.DB,'source_run_id':c.source.SOURCE_RUN,'source_cpu_call_id':c.source.SOURCE_CALL,
            'source_generation':272,'source_event_count':2053,'gate_result_sha256':c.GATE_RESULT,
            'source_old_owner':{'run_id':c.source.SOURCE_RUN,'bundle_id':c.source.BUNDLE[:24],
                'stage':'continue-pre-effect','nonce':'a'*32},'source_grants':[{'key':'old1','value':{'allowance_reset':False}},
                    {'key':'old2','value':{'allowance_reset':False}}]}
        return {'version':s.VERSION,'manifest_sha256':'b'*64,'target_run_id':s.TARGET,'source_contract':part,
            'evidence_relative':'evidence/gen272','allow_provider_execution':True,'max_new_controller_calls':814,
            'allow_materialization':True,'fresh_case_restart_authorized':False}

    def owners(self,config):
        part=config['source_contract']
        gate={'run_id':c.source.RUN,'stage':c.source.STAGE,'bundle_id':c.GATE_BUNDLE[:24],
            'source_generation_sha256':c.source.GEN,'source_call_id':c.source.SOURCE_CALL,
            'old_global_owner':deepcopy(part['source_old_owner']),'new_model_calls_authorized':0,'nonce':'c'*32}
        return MemoryOwners({'global-cpu-owner':deepcopy(part['source_old_owner']),c.source.GATE_KEY:gate,
            **{g['key']:deepcopy(g['value'])for g in part['source_grants']}})

    def test_exact814scope_and_new_source_required(self):
        config=self.config();s.validate_config(config,'b'*64,s.TARGET)
        for key,value in (('max_new_controller_calls',903),('max_new_controller_calls',815),
                ('fresh_case_restart_authorized',True),('allow_materialization',False),('evidence_relative','../x')):
            with self.subTest(key=key),self.assertRaises(ValueError):s.validate_config({**config,key:value},'b'*64,s.TARGET)
        bad=deepcopy(config);bad['source_contract']['source_event_count']=1696
        with self.assertRaises(ValueError):s.validate_config(bad,'b'*64,s.TARGET)

    def test_claim_retains_prior_grants_and_records_old_global_owner(self):
        config=self.config();owners=self.owners(config);before=deepcopy(owners.entries)
        grant=s.claim_successor(owners,config)
        for key,value in before.items():
            if key!='global-cpu-owner':self.assertEqual(owners.get(key),value)
        self.assertEqual(grant['value']['prior_global_owner'],before['global-cpu-owner'])
        self.assertEqual(owners.get('global-cpu-owner'),grant['value']['new_global_owner'])
        self.assertEqual(owners.get(s.GRANT_KEY),grant['value'])
        with self.assertRaises(RuntimeError):s.claim_successor(owners,config)

    def test_changed_old_owner_or_gate_does_not_claim_successor(self):
        for key in ('global-cpu-owner',c.source.GATE_KEY,'old1'):
            config=self.config();owners=self.owners(config);owners.entries[key]={'foreign':True}
            with self.subTest(key=key),self.assertRaises(RuntimeError):s.claim_successor(owners,config)
            self.assertNotIn(s.GRANT_KEY,owners.entries)

    def test_claim_race_keeps_grant_and_does_not_overwrite_changed_global(self):
        config=self.config();owners=self.owners(config);original=owners.put
        def put(key,value,**kwargs):
            result=original(key,value,**kwargs)
            if key==s.GRANT_KEY:owners.entries['global-cpu-owner']={'foreign':True}
            return result
        owners.put=put
        with self.assertRaises(RuntimeError):s.claim_successor(owners,config)
        self.assertIn(s.GRANT_KEY,owners.entries);self.assertEqual(owners.get('global-cpu-owner'),{'foreign':True})

    def test_wrong_worker_scope_rejected_before_job_or_provider(self):
        with TemporaryDirectory()as directory:
            root=Path(directory);spec={'job_dir':str(root/'job'),'clean_boundary':{'contract':{}},
                'allow_provider_execution':True}
            for cap in (4,903,815):
                with self.subTest(cap=cap),self.assertRaisesRegex(RuntimeError,'exact remaining scope'):
                    worker.execute(spec,root,root,lambda _:None,max_new_controller_calls=cap,allow_materialization=True)
            self.assertFalse((root/'job').exists())


if __name__=='__main__':main()
