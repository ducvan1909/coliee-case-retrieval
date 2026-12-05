"""No-RPC dispatch gates and truthful failure accounting."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch

import modal
from pipeline_v2.agent_harness.contracts import TransportError
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.deployments.modal_cm4_runtime.recovery_service import validate_config,TARGET
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_resume_service import MemoryOwners
from . import cli


class DispatchTests(TestCase):
    def test_prepared_scope_rejects_changed_call_cap_or_grant(self):
        config=read_json(cli.ROOT/'cache/cm4-cloud-recovery-20261130-final/launch.json')
        validate_config(config,config['manifest_sha256'],TARGET)
        for changed in ({**config,'max_new_controller_calls':1105},
                        {**config,'source_native_grant':{}},
                        {**config,'fresh_case_restart_authorized':True}):
            with self.assertRaises(ValueError):validate_config(changed,config['manifest_sha256'],TARGET)

    def test_held_or_consumed_recovery_grant_never_resubmits(self):
        config=read_json(cli.ROOT/'cache/cm4-cloud-recovery-20261130-final/launch.json')
        entries={'native-grant:'+cli.PARENT:config['source_native_grant'],
                 'native-successor:'+cli.PARENT:config['source_successor_grant']}
        owners=MemoryOwners(entries)
        cli.check_grants(owners,config)
        owners.entries['native-recovery:'+cli.recovery.known.GENERATION_SHA]={'already':'consumed'}
        with self.assertRaises(RuntimeError):cli.check_grants(owners,config)

    def test_collect_failure_preserves_unknown_cost_and_real_authorized_scope(self):
        with TemporaryDirectory(dir=cli.ROOT/'cache') as temporary:
            folder=Path(temporary)
            write_once(folder/'submission.json',{'run_id':TARGET,'stage':'recover-native','call_id':'fc-synthetic'})
            with patch.object(modal.FunctionCall,'from_id',return_value=object()),patch.object(ModalQwenTransport,'_wait_for_result',side_effect=TransportError('synthetic_unknown',unknown=True)):
                with self.assertRaises(TransportError):cli.collect(folder)
            result=read_json(folder/'collect-failure-0001.json')
            self.assertIsNone(result['model_usage'])
            self.assertEqual(result['scope']['controller_max_new_requests'],1029)
            self.assertFalse(result['resubmission_authorized'])
            self.assertNotIn('gpu_model_calls_authorized',result)


if __name__=='__main__':main()
