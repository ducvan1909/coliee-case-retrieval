"""Offline behavior tests for the CM4 AG launcher; no Modal calls are made."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


MODULE_PATH = Path(__file__).with_name('run_ag.py')
SPEC = importlib.util.spec_from_file_location('cm4_run_ag_under_test', MODULE_PATH)
run_ag = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(run_ag)


class RunAgTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='ag package with spaces ')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'checkout with spaces'
        self.package = self.root / 'prepared package with spaces'
        (self.package / 'execution').mkdir(parents=True)
        (self.package / 'plan.json').write_text(json.dumps({
            'profile': 'test-profile', 'environment': 'test-environment'
        }), encoding='utf-8')

    def test_fresh_plan_is_exact_safe_sequence_and_preserves_paths_as_argv(self):
        before = sorted(str(p.relative_to(self.package)) for p in self.package.rglob('*'))
        steps = run_ag.plan_steps(self.package, self.root)
        self.assertEqual([name for name, _ in steps],
                         ['preflight', 'deploy_cpu', 'upload', 'submit', 'collect'])
        commands = dict(steps)
        for name in ('preflight', 'upload', 'submit', 'collect'):
            argv = commands[name]
            self.assertEqual(argv[:4], [sys.executable, '-m', run_ag.HANDOFF, name])
            self.assertIn('--package', argv)
            package_index = argv.index('--package') + 1
            self.assertEqual(argv[package_index], str(self.package.resolve()))
            self.assertIn('--root', argv)
            self.assertEqual(argv[argv.index('--root') + 1], str(self.root.resolve()))
        self.assertEqual(commands['deploy_cpu'], [
            sys.executable, '-m', 'modal', 'deploy', '-m',
            'pipeline_v2.deployments.modal_cm4_runtime.app'])
        after = sorted(str(p.relative_to(self.package)) for p in self.package.rglob('*'))
        self.assertEqual(after, before, 'planning must not create execution receipts or files')

    def test_saved_submission_or_result_collects_only_even_if_worktree_changed(self):
        # A modified worktree is deliberately irrelevant once a call was admitted.
        (self.root / 'source.py').write_text('edited after admission', encoding='utf-8')
        for marker in ('submission.json', 'result.json'):
            with self.subTest(marker=marker):
                for child in (self.package / 'execution').iterdir():
                    child.unlink()
                (self.package / 'execution' / marker).write_text('{}', encoding='utf-8')
                steps = run_ag.plan_steps(self.package, self.root)
                self.assertEqual([name for name, _ in steps], ['collect'])

    def test_orphan_admission_blocks_resubmission(self):
        (self.package / 'execution' / 'admission.json').write_text('{}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'do not resubmit'):
            run_ag.plan_steps(self.package, self.root)

    def test_dry_run_has_no_child_process_or_package_mutation(self):
        before = {str(p.relative_to(self.package)): p.read_bytes()
                  for p in self.package.rglob('*') if p.is_file()}
        with patch.dict(os.environ, {'MODAL_PROFILE': 'old-profile',
                                     'MODAL_ENVIRONMENT': 'old-environment'}), \
             patch.object(run_ag.subprocess, 'run') as child:
            self.assertEqual(run_ag.main(['--package', str(self.package), '--dry-run']), 0)
        child.assert_not_called()
        after = {str(p.relative_to(self.package)): p.read_bytes()
                 for p in self.package.rglob('*') if p.is_file()}
        self.assertEqual(after, before)

    def test_child_receives_profile_environment_and_literal_argv(self):
        calls = []

        def record(argv, **kwargs):
            calls.append((argv, kwargs))
            return subprocess.CompletedProcess(argv, 0)

        with patch.object(run_ag.subprocess, 'run', side_effect=record):
            self.assertEqual(run_ag.main(['--package', str(self.package)]), 0)
        self.assertEqual(len(calls), 5)
        argv, kwargs = calls[0]
        self.assertIsInstance(argv, list)
        self.assertNotIn('shell', kwargs, 'list argv must use subprocess without a shell')
        self.assertEqual(argv[argv.index('--package') + 1], str(self.package.resolve()))
        self.assertEqual(kwargs['env']['MODAL_PROFILE'], 'test-profile')
        self.assertEqual(kwargs['env']['MODAL_ENVIRONMENT'], 'test-environment')
        self.assertEqual(kwargs['cwd'], run_ag.ROOT)

    def test_fresh_preflight_failure_stops_before_deploy(self):
        calls = []

        def fail_preflight(argv, **kwargs):
            calls.append(argv)
            raise subprocess.CalledProcessError(9, argv)

        with patch.object(run_ag.subprocess, 'run', side_effect=fail_preflight):
            self.assertEqual(run_ag.main(['--package', str(self.package)]), 9)
        self.assertEqual(len(calls), 1)
        self.assertIn('preflight', calls[0])

    def test_child_failure_stops_chain_and_retry_after_saved_submit_collects_only(self):
        first_calls = []

        def submit_then_collect_fails(argv, **kwargs):
            first_calls.append(argv)
            command = argv[3] if argv[2] == run_ag.HANDOFF else None
            if command == 'submit':
                execution = self.package / 'execution'
                (execution / 'admission.json').write_text('{}', encoding='utf-8')
                (execution / 'submission.json').write_text(
                    json.dumps({'call_id': 'fc-saved'}), encoding='utf-8')
            elif command == 'collect':
                raise subprocess.CalledProcessError(6, argv)
            return subprocess.CompletedProcess(argv, 0)

        with patch.object(run_ag.subprocess, 'run', side_effect=submit_then_collect_fails):
            self.assertEqual(run_ag.main(['--package', str(self.package)]), 6)
        self.assertEqual(len(first_calls), 5)
        self.assertEqual(first_calls[-1][3], 'collect')

        retry_calls = []
        with patch.object(run_ag.subprocess, 'run', side_effect=lambda argv, **kwargs: (
                retry_calls.append(argv) or subprocess.CompletedProcess(argv, 0))):
            self.assertEqual(run_ag.main(['--package', str(self.package)]), 0)
        self.assertEqual(len(retry_calls), 1)
        self.assertEqual(retry_calls[0][3], 'collect')


if __name__ == '__main__':
    unittest.main()
