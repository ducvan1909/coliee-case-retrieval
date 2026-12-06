import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock, patch

SPEC = importlib.util.spec_from_file_location('need_guard', Path(__file__).with_name('run_ag.py'))
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.plan = {'run_id': 'needdiag-fixture', 'execution': {'profile': 'testprofile', 'configuration': {
            'target': {'workspace': 'testworkspace', 'environment': 'main', 'storage': {'owners': 'owners'}}}}}

    def test_blocked_owner_no_scan_no_journal_no_writes_or_provider(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            journal = root / 'journal'
            scan, controller, retrieval = Mock(), Mock(), Mock()
            with patch.object(guard, 'write_once') as write:
                with self.assertRaisesRegex(RuntimeError, 'global-cpu-owner'):
                    guard.execute(self.plan, journal, root=root, owner_factory=lambda p: {'global-cpu-owner': {'run': 'active'}},
                                  session_factory=scan, controller_runner=controller, retrieval_runner=retrieval)
                write.assert_not_called()
            scan.assert_not_called()
            controller.assert_not_called()
            retrieval.assert_not_called()
            self.assertFalse(journal.exists())
            self.assertEqual(list(root.iterdir()), [])

    def test_blocked_owner_also_rejects_resume(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            journal = root / 'journal'
            journal.mkdir()
            (journal / 'admission.json').write_text('{}')
            scan = Mock()
            with self.assertRaisesRegex(RuntimeError, 'global-cpu-owner'):
                guard.execute(self.plan, journal, root=root, collect_only=True,
                              owner_factory=lambda p: {'global-cpu-owner': 'active'}, session_factory=scan)
            scan.assert_not_called()
            self.assertEqual([p.name for p in journal.iterdir()], ['admission.json'])

    def test_preadmission_error_is_outside_execution_journal(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            journal = root / 'execution'
            session = Mock()
            def broken(*args, **kwargs):
                raise RuntimeError('pre-admission controller error')
            with self.assertRaisesRegex(RuntimeError, 'pre-admission'):
                guard.execute(self.plan, journal, root=root, owner_factory=lambda p: {},
                              session_factory=lambda *args: session, controller_runner=broken)
            self.assertFalse(journal.exists())
            self.assertEqual(len(list((root / 'cache/cm4-need-diagnostic-preflight/needdiag-fixture').glob('AG-error-guard-*.json'))), 1)
            session.close.assert_called_once()

    def test_owner_changed_during_scan_blocks_before_controller(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            owners = {}
            session, controller = Mock(), Mock()
            def scan(*args):
                owners['global-cpu-owner'] = 'new task'
                return session
            with self.assertRaisesRegex(RuntimeError, 'global-cpu-owner'):
                guard.execute(self.plan, root / 'journal', root=root, owner_factory=lambda p: owners,
                              session_factory=scan, controller_runner=controller)
            controller.assert_not_called()
            self.assertFalse((root / 'journal').exists())
            session.close.assert_called_once()

    def test_success_passes_identical_readonly_owners_to_both_stages(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            journal = root / 'execution'
            owners, session = {}, Mock()
            def controller(*args, **kwargs):
                self.assertIs(kwargs['owners'], owners)
                journal.mkdir()
                (journal / 'admission.json').write_text('{}')
                return {'status': 'CONTROLLER_COMPLETE_REVIEW_PENDING'}
            def retrieval(*args, **kwargs):
                self.assertIs(kwargs['owners'], owners)
                self.assertIs(kwargs['session_factory'](None, None), session)
                return {'status': 'RETRIEVAL_COMPLETE_FOR_VALID_CELLS_REVIEW_PENDING'}
            result = guard.execute(self.plan, journal, root=root, owner_factory=lambda p: owners,
                session_factory=lambda *args: session, controller_runner=controller, retrieval_runner=retrieval,
                reporter=lambda *args, **kwargs: {'status': 'CONTROLLER_COMPLETE_REVIEW_PENDING'})
            self.assertEqual(result['status'], 'COMPLETE_MANUAL_REVIEW_PENDING')
            session.close.assert_called_once()

    def test_missing_store_fails_closed_without_creating_store(self):
        method = Mock(side_effect=RuntimeError('missing'))
        modal = SimpleNamespace(Dict=SimpleNamespace(from_name=method), Workspace=SimpleNamespace(
            from_context=lambda: SimpleNamespace(hydrate=lambda: SimpleNamespace(name='testworkspace'))))
        config = SimpleNamespace(_profile='testprofile')
        with patch.dict(sys.modules, {'modal': modal, 'modal.config': config}):
            with self.assertRaisesRegex(RuntimeError, 'Owner store unavailable'):
                guard.readonly_owners(self.plan)
        self.assertIs(method.call_args.kwargs['create_if_missing'], False)

    def test_collect_without_admission_does_not_scan_or_admit(self):
        with TemporaryDirectory() as tmp:
            scan = Mock()
            with self.assertRaisesRegex(RuntimeError, 'No admitted'):
                guard.execute(self.plan, Path(tmp) / 'journal', root=Path(tmp), collect_only=True,
                              owner_factory=lambda p: {}, session_factory=scan)
            scan.assert_not_called()
            self.assertFalse((Path(tmp) / 'journal').exists())

    def test_dry_run_verifies_package_without_auth_owner_scan_or_execution(self):
        plan = {'run_id': 'needdiag-fixture', 'execution': {'configuration': {'models': {
            'controller': {'model': 'Qwen/Qwen3.8-27B-FP8'}}}}}
        with patch.object(guard, 'verify_package', return_value=plan) as verify, \
             patch.object(guard, 'execute') as execute, \
             patch.object(guard, 'readonly_owners') as owners, \
             patch('pipeline_v2.experiments.cm4_need_diagnostic.__main__.configure_auth') as auth:
            guard.main(['--dry-run'])
            verify.assert_called_once_with()
            execute.assert_not_called()
            owners.assert_not_called()
            auth.assert_not_called()


if __name__ == '__main__':
    unittest.main()
