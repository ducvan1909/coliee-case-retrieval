from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch
from . import run
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once


class RunTests(TestCase):
    def test_duplicate_admission_never_contacts_provider(self):
        with TemporaryDirectory()as d:
            folder=Path(d);write_once(folder/'admission.json',{'outcome':'unknown'})
            with patch.object(run,'RUN',folder),patch.object(run,'check',return_value={}),\
                    patch.object(run,'client',side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(RuntimeError,'Already admitted'):run.submit()

    def test_partial_accepted_complete_with_pending_refused(self):
        plan={'bundle_id':'a'*24};envelope={'bundle_id':plan['bundle_id'],'run_id':run.service.RUN,
            'stage':run.service.STAGE,'independent_case':True,'imported_events':0,
            'result':{'query_id':run.fresh.QUERY,'status':'partial','whole_case_complete':False}}
        self.assertEqual(run.validate_result(envelope,plan)['status'],'partial')
        envelope['result'].update(status='complete',whole_case_complete=True,final={'workflow_complete':True},
            fresh_case={'imported_event_count':0},query_review_counters={'passage_review_pending_pairs':1})
        with self.assertRaises(ValueError):run.validate_result(envelope,plan)
        envelope['result']['query_review_counters']['passage_review_pending_pairs']=0
        run.validate_result(envelope,plan)

    def test_evaluation_has_no_gold_or_remote_read_before_saved_terminal(self):
        with TemporaryDirectory()as d,patch.object(run,'RUN',Path(d)),\
                patch.object(run,'check',return_value={}),patch.object(run,'client',side_effect=AssertionError('No RPC')):
            with self.assertRaises(FileNotFoundError):run.evaluate_saved()


if __name__=='__main__':main()
