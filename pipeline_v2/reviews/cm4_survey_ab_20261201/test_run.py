from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import survey_ab as ab
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from . import run


class OperatorTests(TestCase):
    def test_duplicate_arm_admission_never_contacts_provider(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            write_once(folder/'A/admission.json', {'unknown': True})
            with patch.object(run, 'HOME', folder), patch.object(run, 'client', side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(RuntimeError, 'already admitted'):
                    run.submit('A')

    def test_b_requires_saved_clean_a_and_offline_evaluation_before_rpc(self):
        with TemporaryDirectory() as directory, patch.object(run, 'check', return_value={}), \
                patch.object(run, 'DIRECTORY', Path(directory)), \
                patch.object(run, 'HOME', Path(directory)/'run'), \
                patch.object(run, 'saved_result', return_value=({}, {'status': 'partial', 'error': None})), \
                patch.object(run, 'client', side_effect=AssertionError('No RPC')):
            with self.assertRaisesRegex(RuntimeError, 'Evaluate and inspect A'):
                run.submit('B')

    def test_no_evaluation_or_remote_read_before_saved_terminal(self):
        with TemporaryDirectory() as directory, patch.object(run, 'HOME', Path(directory)), \
                patch.object(run, 'check', return_value={}), \
                patch.object(run, 'client', side_effect=AssertionError('No RPC')):
            with self.assertRaises(FileNotFoundError):
                run.evaluate_saved('A')

    def test_cross_arm_response_is_rejected_and_partial_not_complete(self):
        plan = {'bundle_id': 'a'*24}
        value = {'bundle_id': 'a'*24, 'run_id': ab.RUNS['A'], 'stage': ab.STAGE,
            'survey_ab': ab.contract('A'), 'independent_case': True, 'imported_events': 0,
            'result': {'query_id': run.fresh.QUERY, 'status': 'partial', 'whole_case_complete': False}}
        self.assertEqual(run.validate_result(value, plan, 'A')['status'], 'partial')
        with self.assertRaises(ValueError):
            run.validate_result(value, plan, 'B')
        value['result']['status'] = 'complete'
        with self.assertRaises(ValueError):
            run.validate_result(value, plan, 'A')


if __name__ == '__main__':
    main()
