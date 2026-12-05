from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from . import run


class RunnerTests(TestCase):
    def test_existing_admission_never_resends(self):
        with TemporaryDirectory()as temp:
            folder=Path(temp);write_once(folder/'admission.json',{'outcome':'unknown'})
            with patch.object(run,'RUN',folder),patch.object(run,'check',return_value=({},{})),\
                    patch.object(run,'client',side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(RuntimeError,'Already admitted'):run.submit()

    def test_foreign_call_rejected_before_poll(self):
        with TemporaryDirectory()as temp:
            folder=Path(temp);plan={'bundle_id':'a'*24}
            write_once(folder/'submission.json',{'bundle_id':'foreign','run_id':run.service.TARGET,'stage':run.service.STAGE})
            with patch.object(run,'RUN',folder),patch.object(run,'check',return_value=(plan,{})),\
                    patch.object(run,'client',side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(ValueError,'Foreign'):run.collect()

    def test_complete_requires_whole_case_and_imported2053_not_reexecution(self):
        plan={'bundle_id':'a'*24};value={'bundle_id':plan['bundle_id'],'run_id':run.service.TARGET,
            'stage':run.service.STAGE,'allowance_reset':False,'result':{'status':'complete','whole_case_complete':True,
                'clean_boundary':{'source_checkpoint_sha256':run.clean.source.GEN,'imported_event_count':2053,
                    'new_abort_event_added':False,'last_action_redispatched':False}}}
        run.validate_result(value,plan)
        for key,val in (('whole_case_complete',False),('clean_boundary',None)):
            wrong=deepcopy(value);wrong['result'][key]=val
            with self.assertRaises(ValueError):run.validate_result(wrong,plan)
        wrong=deepcopy(value);wrong['result']['clean_boundary']['imported_event_count']=1696
        with self.assertRaises(ValueError):run.validate_result(wrong,plan)
        # Preserve incomplete/early failure as a failure, without declaring completion.
        early={**value,'result':{'status':'unknown','error':{'type':'fixture'}}}
        self.assertEqual(run.validate_result(early,plan)['result']['status'],'unknown')

    def test_fresh_plan_cannot_overwrite_existing_namespace(self):
        with TemporaryDirectory()as temp,patch.object(run,'RUN',Path(temp)),\
                patch.object(run,'prepare_update',side_effect=AssertionError('No packing')):
            with self.assertRaisesRegex(ValueError,'Fresh'):run.prepare()

    def test_cached_receipt_cannot_be_rebound_to_a_foreign_call(self):
        with TemporaryDirectory()as temp:
            folder=Path(temp);plan={'bundle_id':'a'*24}
            write_once(folder/'submission.json',{'call_id':'fc-original','bundle_id':plan['bundle_id'],
                'run_id':run.service.TARGET,'stage':run.service.STAGE})
            write_once(folder/'result.json',{'receipt':{'call_id':'fc-foreign','request_id':run.service.TARGET},'result':{}})
            before=(folder/'result.json').read_bytes()
            with patch.object(run,'RUN',folder),patch.object(run,'check',return_value=(plan,{})),\
                    patch.object(run,'client',side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(ValueError,'Cached'):run.collect()
            self.assertEqual((folder/'result.json').read_bytes(),before)


if __name__=='__main__':main()
