"""Adversarial no-resend and binding tests for explicit AG handoff operations.

All Modal objects are fakes. These tests never connect to a remote service.
"""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import sys
import unittest
from unittest.mock import Mock, patch

from pipeline_v2.experiments.cm4_modal_runtime import handoff_operator as operator
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once


def hash_file(path):
    return sha256(Path(path).read_bytes()).hexdigest()


class HandoffOperatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory(dir=Path.cwd()/'cache')
        self.addCleanup(self.temp.cleanup)
        self.package = Path(self.temp.name)/'pkg'
        self.package.mkdir()
        self.execution = self.package/'execution'
        self.execution.mkdir()
        payload = self.package/'bundle'/'manifest.json'
        payload.parent.mkdir()
        payload.write_bytes(b'sealed manifest bytes')
        self.item = {'local_path': str(payload), 'remote_path': 'bundles/'+'b'*24+'/manifest.json',
                     'sha256': hash_file(payload), 'bytes': payload.stat().st_size}
        self.plan = {
            'version': 'cm4-handoff-plan-v1', 'bundle_id': 'b'*24,
            'manifest_sha256': 'c'*64, 'stage': 'rehearsal', 'target_run_id': 'cpu-test-run',
            'config_relative': None, 'config_sha256': None,
            'profile': 'vanmmm400', 'workspace': 'vanmmm400', 'environment': 'main',
            'execution_target': {'function_ids': {'cpu': 'fu-testcpu'}},
            'model_calls_authorized': 0, 'allowance_reset': False,
            'upload_items': [self.item], 'upload_bytes': self.item['bytes'],
        }
        write_once(self.package/'plan.json', self.plan)

    def verify(self, *args, **kwargs):
        return self.plan

    def fake_modal(self, *, remote_read=None, upload_error=None, function=None,
                   owners=None, state_volume=None):
        batch = Mock()
        batch.put_file = Mock(side_effect=upload_error)
        volume = SimpleNamespace(
            read_file=remote_read or Mock(side_effect=FileNotFoundError),
            batch_upload=Mock(return_value=nullcontext(batch)),
        )
        state_volume = state_volume or SimpleNamespace(iterdir=Mock(side_effect=FileNotFoundError))
        owners = owners or {'global-cpu-owner': None}
        function = function or SimpleNamespace(
            object_id='fu-testcpu',
            get_current_stats=lambda: SimpleNamespace(backlog=0, num_running_inputs=0, num_total_runners=0),
            spawn=Mock(return_value=SimpleNamespace(object_id='fc-test123')),
        )
        function.hydrate = Mock(return_value=function)
        return SimpleNamespace(
            Volume=SimpleNamespace(from_name=Mock(side_effect=lambda name, **kw: volume if name == operator.INPUTS else state_volume)),
            Function=SimpleNamespace(from_name=Mock(return_value=function)),
            Dict=SimpleNamespace(from_name=Mock(return_value=owners)),
            FunctionCall=SimpleNamespace(from_id=Mock(return_value='saved-call')),
        ), volume, batch, function

    def test_upload_failure_keeps_admission_and_retry_never_resends(self):
        modal, volume, batch, _ = self.fake_modal(upload_error=OSError('simulated transport break'))
        with patch.object(operator, 'inspect_package', side_effect=self.verify), \
             patch.object(operator, 'client', return_value=modal):
            with self.assertRaises(OSError):
                operator.upload(self.package)
            self.assertTrue((self.execution/'upload-admission-0001.json').exists())
            with self.assertRaises(RuntimeError):
                operator.upload(self.package)
        self.assertEqual(volume.batch_upload.call_count, 1)
        self.assertEqual(batch.put_file.call_count, 1)

    def test_client_rejects_profile_workspace_or_environment_mismatch(self):
        config_module = SimpleNamespace(_profile='vanmmm400')
        modal_module = SimpleNamespace(
            Workspace=SimpleNamespace(from_context=lambda: SimpleNamespace(
                hydrate=lambda: SimpleNamespace(name='vanmmm400'))),
            environments=SimpleNamespace(Environment=SimpleNamespace(from_name=lambda name: SimpleNamespace(
                hydrate=lambda: SimpleNamespace(name=name)))),
        )
        with patch.dict(sys.modules, {'modal': modal_module, 'modal.config': config_module}):
            self.assertIs(operator.client(self.plan), modal_module)
            config_module._profile = 'wrong-profile'
            with self.assertRaises(RuntimeError):
                operator.client(self.plan)
            config_module._profile = 'vanmmm400'
            wrong_workspace = SimpleNamespace(
                Workspace=SimpleNamespace(from_context=lambda: SimpleNamespace(
                    hydrate=lambda: SimpleNamespace(name='wrong-workspace'))),
                environments=modal_module.environments)
            with patch.dict(sys.modules, {'modal': wrong_workspace}):
                with self.assertRaises(RuntimeError):
                    operator.client(self.plan)
            wrong_environment = SimpleNamespace(
                Workspace=modal_module.Workspace,
                environments=SimpleNamespace(Environment=SimpleNamespace(from_name=lambda name: SimpleNamespace(
                    hydrate=lambda: SimpleNamespace(name='wrong-env')))))
            with patch.dict(sys.modules, {'modal': wrong_environment}):
                with self.assertRaises(RuntimeError):
                    operator.client(self.plan)

    def test_read_only_preflight_passes_only_when_owner_run_and_endpoint_are_clear(self):
        modal, _, _, function = self.fake_modal()
        with patch.object(operator, 'inspect_package', side_effect=self.verify), \
             patch.object(operator, 'client', return_value=modal):
            result = operator.preflight(self.package)
        self.assertEqual(result['status'], 'PASS_REMOTE_PREFLIGHT')
        self.assertEqual(result['remote_mutations'], 0)
        self.assertEqual(result['model_calls'], 0)
        self.assertFalse((self.execution/'admission.json').exists())
        self.assertFalse((self.execution/'submission.json').exists())
        function.spawn.assert_not_called()

    def test_preflight_rejects_held_owner_existing_run_or_busy_endpoint(self):
        cases = (
            (self.fake_modal(owners={'global-cpu-owner': {'run_id': 'old'}}), 'owner'),
            (self.fake_modal(state_volume=SimpleNamespace(iterdir=Mock(return_value=['runs/old']))), 'remote-run'),
            (self.fake_modal(function=SimpleNamespace(
                object_id='fu-testcpu', hydrate=lambda: None,
                get_current_stats=lambda: SimpleNamespace(backlog=1, num_running_inputs=0, num_total_runners=0),
                spawn=Mock())), 'busy'),
        )
        for (modal, _, _, _), label in cases:
            with self.subTest(label=label), patch.object(operator, 'inspect_package', side_effect=self.verify), \
                 patch.object(operator, 'client', return_value=modal), self.assertRaises(RuntimeError):
                operator.preflight(self.package)
        self.assertFalse((self.execution/'admission.json').exists())
        self.assertFalse((self.execution/'submission.json').exists())

    def test_submit_requires_upload_receipt_and_admits_only_once(self):
        modal, _, _, function = self.fake_modal()
        with patch.object(operator, 'inspect_package', side_effect=self.verify), \
             patch.object(operator, 'client', return_value=modal):
            with self.assertRaises((FileNotFoundError, RuntimeError)):
                operator.submit(self.package)
            self.assertFalse((self.execution/'admission.json').exists())
            write_once(self.execution/'upload-result-0001.json', {'item': self.item, 'status': 'UPLOADED'})
            result = operator.submit(self.package)
            self.assertEqual(result['call_id'], 'fc-test123')
            with self.assertRaises(RuntimeError):
                operator.submit(self.package)
        self.assertEqual(function.spawn.call_count, 1)
        self.assertEqual(modal.Function.from_name.call_args.kwargs['environment_name'], 'main')
        self.assertEqual(modal.Dict.from_name.call_args.kwargs['environment_name'], 'main')
        self.assertEqual(modal.Volume.from_name.call_args.kwargs['environment_name'], 'main')

    def test_uncertain_spawn_keeps_admission_and_retry_never_spawns_again(self):
        write_once(self.execution/'upload-result-0001.json', {'item': self.item, 'status': 'UPLOADED'})
        modal, _, _, function = self.fake_modal()
        function.spawn.side_effect = TimeoutError('spawn response lost')
        with patch.object(operator, 'inspect_package', side_effect=self.verify), \
             patch.object(operator, 'client', return_value=modal):
            with self.assertRaises(TimeoutError):
                operator.submit(self.package)
            self.assertTrue((self.execution/'admission.json').exists())
            with self.assertRaises(RuntimeError):
                operator.submit(self.package)
        self.assertEqual(function.spawn.call_count, 1)

    def test_existing_remote_bytes_are_hash_verified_before_reuse(self):
        payload = Path(self.item['local_path']).read_bytes()
        modal, volume, _, _ = self.fake_modal(remote_read=Mock(return_value=iter((payload,))))
        with patch.object(operator, 'inspect_package', side_effect=self.verify), \
             patch.object(operator, 'client', return_value=modal):
            result = operator.upload(self.package)
        self.assertEqual(result['status'], 'UPLOADED')
        self.assertFalse((self.execution/'upload-admission-0001.json').exists())
        self.assertEqual(json.loads((self.execution/'upload-result-0001.json').read_text())['status'],
                         'VERIFIED_REMOTE_BYTES')
        volume.batch_upload.assert_not_called()

    def test_different_remote_bytes_fail_without_overwrite(self):
        modal, volume, _, _ = self.fake_modal(remote_read=Mock(return_value=iter((b'wrong',))))
        with patch.object(operator, 'inspect_package', side_effect=self.verify), \
             patch.object(operator, 'client', return_value=modal):
            with self.assertRaises(RuntimeError):
                operator.upload(self.package)
        volume.batch_upload.assert_not_called()

    def test_collect_uses_saved_call_without_requiring_current_worktree(self):
        write_once(self.execution/'admission.json', operator._admission(self.plan))
        write_once(self.execution/'submission.json', {
            'call_id': 'fc-saved123', 'bundle_id': self.plan['bundle_id'],
            'run_id': self.plan['target_run_id'], 'stage': self.plan['stage'],
            'wait_policy': 'poll_same_call',
        })
        modal, _, _, _ = self.fake_modal()
        from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
        result = {'bundle_id': self.plan['bundle_id'], 'run_id': self.plan['target_run_id'],
                  'stage': self.plan['stage'], 'status': 'complete'}
        calls = []
        def wait_for_result(call, receipt, *, component):
            calls.append((call, receipt, component))
            return result
        with patch.object(operator, 'inspect_package', side_effect=self.verify) as inspect, \
             patch.object(operator, 'client', return_value=modal), \
             patch.object(ModalQwenTransport, '_wait_for_result', side_effect=wait_for_result):
            collected = operator.collect(self.package, root=Path(self.temp.name)/'now-different-worktree')
            again = operator.collect(self.package)
        self.assertEqual(collected['call_id'], 'fc-saved123')
        self.assertEqual(again['status'], 'ALREADY_COLLECTED')
        self.assertEqual(len(calls), 1)
        self.assertTrue(all(call.kwargs.get('require_worktree') is False for call in inspect.call_args_list))
        self.assertEqual(modal.FunctionCall.from_id.call_count, 1)

    def test_collect_failure_records_same_call_and_retry_does_not_resubmit(self):
        write_once(self.execution/'admission.json', operator._admission(self.plan))
        write_once(self.execution/'submission.json', {
            'call_id': 'fc-saved123', 'bundle_id': self.plan['bundle_id'],
            'run_id': self.plan['target_run_id'], 'stage': self.plan['stage'],
            'wait_policy': 'poll_same_call',
        })
        modal, _, _, _ = self.fake_modal()
        from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
        waiting = Mock(side_effect=TimeoutError('still pending'))
        with patch.object(operator, 'inspect_package', side_effect=self.verify), \
             patch.object(operator, 'client', return_value=modal), \
             patch.object(ModalQwenTransport, '_wait_for_result', waiting):
            for _ in range(2):
                with self.assertRaises(TimeoutError):
                    operator.collect(self.package)
        self.assertEqual(waiting.call_count, 2)
        self.assertEqual(modal.FunctionCall.from_id.call_count, 2)
        self.assertEqual(modal.Function.from_name.call_count, 0)
        self.assertFalse((self.execution/'submission.json').read_text().find('resend') >= 0)
        self.assertEqual(len(list(self.execution.glob('collect-failure-*.json'))), 2)


if __name__ == '__main__':
    unittest.main()
