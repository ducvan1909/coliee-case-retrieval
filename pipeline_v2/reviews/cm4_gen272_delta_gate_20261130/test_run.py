from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from . import run


class GateRunnerTests(TestCase):
    def result_fixture(self):
        value={'status':run.service.STATUS,'bundle_id':'a'*24,'run_id':run.service.RUN,'stage':run.service.STAGE,
            'source_generation_sha256':run.service.GEN,'source_db_sha256':run.service.DB,'events':2053,
            'raw_rows_exact':True,'state_projection_exact':True,'source_and_old_owners_unchanged':True,
            'grant_key':run.service.GATE_KEY,'grant_retained':True,'new_model_calls':0,'new_solver_function_inputs':0,
            'CPU_function_inputs':1,'usage':{'requests':515,'actions':509,'charged_input_tokens':2296777,
                'charged_output_tokens':52664,'reported_input_tokens':2294452,'reported_output_tokens':51640},
            'checkpoints':[{'metrics':{'sqlite_backup_bytes':469667840,'tail_rows':0}}]+[
                {'metrics':{'sqlite_backup_bytes':0,'tail_rows':n}}for n in (7,0,0)]}
        return value,{'bundle_id':'a'*24}

    def test_gate_requires_exact_source_zero_model_and_actual_tail(self):
        valid,plan=self.result_fixture();self.assertIs(run.validate_gate_result(valid,plan),valid)
        for key,value in (('source_generation_sha256','oldgen88'),('events',1696),('new_model_calls',1),
                ('new_model_calls',False),('new_solver_function_inputs',1),('bundle_id','foreign'),('raw_rows_exact',False)):
            wrong=deepcopy(valid);wrong[key]=value
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):run.validate_gate_result(wrong,plan)
        for key,value in (('sqlite_backup_bytes',1),('tail_rows',6)):
            wrong=deepcopy(valid);wrong['checkpoints'][1]['metrics'][key]=value
            with self.assertRaises(ValueError):run.validate_gate_result(wrong,plan)

    def test_cached_foreign_result_preserved_and_rejected_without_rpc(self):
        valid,plan=self.result_fixture();valid['source_generation_sha256']='foreign'
        with TemporaryDirectory()as temp:
            root=Path(temp);write_once(root/'result.json',{'receipt':{},'result':valid})
            before=(root/'result.json').read_bytes()
            with patch.object(run,'RUN',root),patch.object(run,'check',return_value=plan),\
                    patch.object(run,'client',side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(ValueError,'invalid'):run.collect()
            self.assertEqual((root/'result.json').read_bytes(),before)
            self.assertTrue((root/'gate-validation-failure.json').exists())
            self.assertFalse((root/'gate-validation.json').exists())

    def test_admitted_gate_cannot_resend_or_even_contact_provider(self):
        with TemporaryDirectory()as temp:
            root=Path(temp);write_once(root/'admission.json',{'outcome':'unknown'})
            with patch.object(run,'RUN',root),patch.object(run,'check',return_value={}),\
                    patch.object(run,'client',side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(RuntimeError,'already admitted'):run.submit()

    def test_foreign_call_is_rejected_before_remote_poll(self):
        with TemporaryDirectory()as temp:
            root=Path(temp);plan={'bundle_id':'a'*24,'stage':'delta-gen272-rehearsal'}
            write_once(root/'submission.json',{'bundle_id':'b'*24,'stage':plan['stage'],'run_id':run.service.RUN})
            with patch.object(run,'RUN',root),patch.object(run,'check',return_value=plan),\
                    patch.object(run,'client',side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(ValueError,'Foreign'):run.collect()

    def test_incomplete_or_foreign_audit_does_not_prepare_overlay(self):
        audit={'status':'PASS_GEN272_LEDGER_BINDINGS_AND_REPLAY_NOT_SEMANTIC_OR_DEPLOY_AUTHORIZATION',
            'source':{'generation':272,'events':2053,'generation_sha256':run.service.GEN,'db_sha256':run.service.DB},
            'usage':{'requests':515,'actions':509},'safe_local_action_boundary':True,'new_abort_event_needed':False}
        inventory={'status':'PASS_LOCAL_GEN272_ALL_FILES_AND_CONVENTIONAL_SEALS',
            'generation_sha256':run.service.GEN,'source_db_sha256':run.service.DB,'files':7046,'bytes':2010031338}
        with patch.object(run,'read_json',side_effect=[audit,inventory]):run.validate_audit()
        for name,value in (('events',1696),('generation',88),('db_sha256','bad')):
            wrong=deepcopy(audit);wrong['source'][name]=value
            with patch.object(run,'read_json',side_effect=[wrong,inventory]):
                with self.assertRaises(ValueError):run.validate_audit()

    def test_fresh_prepare_refuses_existing_namespace_without_rpc(self):
        with TemporaryDirectory()as temp:
            with patch.object(run,'RUN',Path(temp)),patch.object(run,'client',side_effect=AssertionError('No RPC')),\
                    patch.object(run,'prepare_update',side_effect=AssertionError('No overwrite')):
                with self.assertRaisesRegex(ValueError,'Fresh'):run.prepare()


if __name__=='__main__':main()
