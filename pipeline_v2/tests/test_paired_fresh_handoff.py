"""Offline fault injection at the fresh paired-source AG handoff boundary."""
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.reviews.cm4_paired_fresh_053591_20261205 import package
from pipeline_v2.reviews.cm4_paired_fresh_053591_20261205 import monitoring


class Owners:
    def __init__(self, values=None):
        self.values = values or {}

    def get(self, key):
        return self.values.get(key)

    def pop(self, *args, **kwargs):
        raise AssertionError('Fresh package cannot clear ownership')


class FreshHandoffTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / 'new-package'
        self.plan = {'run_id': package.RUN, 'query_id': package.QUERY,
            'configured_version': package.CONFIGURED, 'stage': 'configured-fresh',
            'monitor_policy': deepcopy(package.MONITOR_POLICY), 'upload_bytes': 1234,
            'manifest': {'sha256': 'a' * 64},
            'budgets': {name: {'max_requests': value} for name, value in
                        (('controller', 1109), ('embedding', 46), ('reranker', 24))},
            'configuration': {'target': {'storage': {'state': 'state', 'inputs': 'inputs'},
                                         'apps': {'cpu': {'app': 'fixture-cpu-app'}}}},
            'environment': 'main',
            'archive_reuse': {'source_bundle_id': 'b' * 24,
                'source_manifest': {'sha256': 'c' * 64, 'bytes': 12},
                'base_manifest': {'sha256': 'd' * 64, 'bytes': 12},
                'archive': {'bytes': 12000}}}

    def modal(self, *, occupied=False, archive_size=12000):
        class Volume:
            @staticmethod
            def from_name(name, **kwargs):
                def iterdir(path, recursive=False):
                    if name == 'state':
                        return [SimpleNamespace(path=path + '/HEAD.json')] if occupied else []
                    entry_path = path if path.endswith('/bundle.tar') else path + '/bundle.tar'
                    return [SimpleNamespace(path=entry_path, size=archive_size)]
                obj = SimpleNamespace(iterdir=iterdir)
                obj.hydrate = lambda: obj
                return obj
        return SimpleNamespace(Volume=Volume, exception=SimpleNamespace(NotFoundError=FileNotFoundError))

    def test_dry_run_is_offline_and_creates_no_execution_journal(self):
        with patch.object(package, 'inspect', return_value=self.plan), \
             patch.object(package.base, 'client', side_effect=AssertionError('No RPC in dry-run')):
            result = package.start(self.out, self.root, dry_run=True)
        self.assertEqual(result['mode'], 'DRY_RUN')
        self.assertEqual(result['deploy_roles'], ['cpu'])
        self.assertEqual(result['network_requests'], 0)
        self.assertFalse(self.out.exists())

    def test_foreign_owner_blocks_before_deploy_or_journal(self):
        owner = {'run_id': 'different-live-run'}
        owners = Owners({'global-cpu-owner': owner})
        with patch.object(package, 'inspect', return_value=self.plan), \
             patch.object(package.base, 'client', return_value=self.modal()), \
             patch.object(package.base, '_owners', return_value=owners), \
             patch.object(package.base, 'deploy_cpu', side_effect=AssertionError('No deploy')):
            with self.assertRaisesRegex(RuntimeError, 'owner held'):
                package.start(self.out, self.root)
        self.assertEqual(owners.get('global-cpu-owner'), owner)
        self.assertFalse(self.out.exists())

    def test_remote_fence_blocks_before_volume_lookup(self):
        for key in ('configured-operator:', 'configured-run:'):
            with self.subTest(key=key), \
                 patch.object(package.base, 'client', side_effect=AssertionError('No volume lookup')):
                with self.assertRaisesRegex(RuntimeError, 'fence exists'):
                    package.preflight(self.plan, self.root, self.out)(Owners({key + package.RUN: 'admitted'}))

    def test_remote_state_blocks_before_journal(self):
        with patch.object(package, 'inspect', return_value=self.plan), \
             patch.object(package.base, 'client', return_value=self.modal(occupied=True)), \
             patch.object(package.base, '_owners', return_value=Owners()), \
             patch.object(package.base, 'deploy_cpu', side_effect=AssertionError('No deploy')):
            with self.assertRaisesRegex(RuntimeError, 'state exists'):
                package.start(self.out, self.root)
        self.assertFalse(self.out.exists())

    def test_missing_archive_manifest_or_wrong_size_blocks(self):
        with patch.object(package.base, 'client', return_value=self.modal()), \
             patch.object(package.base, '_remote_identical', return_value=False):
            with self.assertRaisesRegex(RuntimeError, 'manifest is missing'):
                package.preflight(self.plan, self.root, self.out)(Owners())
        with patch.object(package.base, 'client', return_value=self.modal(archive_size=1)), \
             patch.object(package.base, '_remote_identical', return_value=True):
            with self.assertRaisesRegex(RuntimeError, 'changed size'):
                package.preflight(self.plan, self.root, self.out)(Owners())

    def test_existing_verified_archive_is_read_only(self):
        with patch.object(package.base, 'client', return_value=self.modal()), \
             patch.object(package.base, '_remote_identical', return_value=True) as check:
            result = package.preflight(self.plan, self.root, self.out)(Owners())
        self.assertEqual(result['provider_calls'], 0)
        self.assertEqual(check.call_count, 2)
        self.assertFalse(self.out.exists())

    def test_unknown_cpu_admission_never_resends(self):
        folder = self.out / 'execution'
        folder.mkdir(parents=True)
        (folder / 'admission.json').write_text('{}')
        with patch.object(package, 'inspect', return_value=self.plan), \
             patch.object(package.base, 'client', side_effect=AssertionError('No RPC')):
            with self.assertRaisesRegex(RuntimeError, 'never resend'):
                package.start(self.out, self.root)
        self.assertFalse((folder / 'submission.json').exists())

    def test_saved_call_ignores_live_source_drift_but_never_starts_work(self):
        folder = self.out / 'execution'
        folder.mkdir(parents=True)
        submission = {'call_id': 'fc-saved'}
        (folder / 'submission.json').write_text(json.dumps(submission))
        with patch.object(package, 'inspect', return_value=self.plan) as inspect, \
             patch.object(package.base, '_bound', return_value={}), \
             patch.object(package.base, '_verify_submission', return_value=submission) as verify, \
             patch.object(package.base, 'client', side_effect=AssertionError('No deployment lookup')):
            result = package.start(self.out, self.root)
        self.assertFalse(inspect.call_args.kwargs['require_worktree'])
        verify.assert_called_once()
        self.assertEqual(result['mode'], 'SAVED_CALL_ONLY')
        self.assertEqual(result['submission'], submission)

    def test_collect_never_calls_start_and_disables_worktree_check(self):
        with patch.object(package, 'inspect', return_value=self.plan) as inspect, \
             patch.object(package.base, 'collect', return_value={'result': {'status': 'partial'}}) as collect, \
             patch.object(package.base, 'export_review', return_value={'status': 'NO_TERMINAL_REVIEW'}), \
             patch.object(package.base, 'submit', side_effect=AssertionError('No submit')):
            package.collect(self.out, self.root)
        self.assertFalse(inspect.call_args.kwargs['require_worktree'])
        collect.assert_called_once_with(self.out, self.root)

    @staticmethod
    def node(call_id, *children):
        return SimpleNamespace(input_id='in-' + call_id, function_call_id=call_id,
            task_id='ta-' + call_id, status=SimpleNamespace(name='PENDING'),
            function_name='fixture', module_name='fixture', children=list(children))

    def test_graph_membership_excludes_ancestor_sibling_and_other_roots(self):
        graph = monitoring._graph([
            self.node('fc-ancestor', self.node('fc-saved', self.node('fc-child')), self.node('fc-sibling')),
            self.node('fc-unrelated')])
        self.assertEqual(set(monitoring._descendants(graph, 'fc-saved')), {'fc-saved', 'fc-child'})

    def stop_fixture(self, graph):
        folder = self.out / 'execution'
        folder.mkdir(parents=True)
        (self.out / 'BOUND_PLAN.json').write_text('{}')
        calls = []
        def lookup(call_id):
            def get_graph():
                if isinstance(graph, Exception):
                    raise graph
                return graph
            return SimpleNamespace(get_call_graph=get_graph,
                cancel=lambda **kwargs: calls.append((call_id, kwargs)),
                logs=SimpleNamespace(fetch=lambda **kwargs: []))
        modal = self.modal()
        modal.FunctionCall = SimpleNamespace(from_id=lookup)
        return calls, modal

    def test_stop_exact_saved_cpu_even_when_graph_cannot_be_fetched(self):
        calls, modal = self.stop_fixture(RuntimeError('graph temporarily unavailable'))
        with patch.object(package, 'saved', return_value=(self.plan, {'call_id': 'fc-saved'}, modal)):
            result = monitoring.stop(self.out, self.root, reason='Confirmed useless loop with exact saved request evidence')
        self.assertIn(('fc-saved', {'terminate_containers': False}), calls)
        self.assertTrue(result['unknown_children_possible'])
        self.assertFalse(result['usage_and_billing_settled'])

    def test_stop_cancels_only_root_and_proven_child_not_siblings(self):
        graph = [self.node('fc-ancestor', self.node('fc-saved', self.node('fc-child')),
                           self.node('fc-sibling')), self.node('fc-unrelated')]
        calls, modal = self.stop_fixture(graph)
        with patch.object(package, 'saved', return_value=(self.plan, {'call_id': 'fc-saved'}, modal)):
            result = monitoring.stop(self.out, self.root, reason='Confirmed useless loop with canonical need and spans')
        self.assertEqual({call_id for call_id, _ in calls}, {'fc-saved', 'fc-child'})
        self.assertTrue(all(kwargs == {'terminate_containers': False} for _, kwargs in calls))
        self.assertFalse(result['owner_release_authorized'])

    def test_monitor_keeps_cpu_log_and_checkpoint_when_graph_temporarily_absent(self):
        _, modal = self.stop_fixture([])
        folder = self.out / 'execution'
        (folder / 'operator-scope.json').write_text(json.dumps({
            'run_id': self.plan['run_id'], 'manifest_sha256': self.plan['manifest']['sha256'],
            'started_at_utc': datetime.now(timezone.utc).isoformat()}))
        checkpoint = {'sealed_generations': [], 'events': 0, 'effect_submissions': {}}
        with patch.object(package, 'saved', return_value=(self.plan, {'call_id': 'fc-saved'}, modal)), \
             patch.object(monitoring, '_checkpoint', return_value=checkpoint) as read:
            result = monitoring.once(self.out, self.root)
        read.assert_called_once()
        self.assertEqual(result['saved_call_id'], 'fc-saved')
        self.assertTrue(any(log['call_id'] == 'fc-saved' for log in result['logs']))
        self.assertFalse(result['automatic_stop_or_candidate_transition'])

    def test_trace_only_never_waits_for_call_graph_or_log_fetch(self):
        _, modal = self.stop_fixture([])
        modal.FunctionCall.from_id = lambda *args: (_ for _ in ()).throw(AssertionError('No graph/log RPC'))
        checkpoint = {'sealed_generations': [], 'events': 0, 'effect_submissions': {}}
        with patch.object(package, 'saved', return_value=(self.plan, {'call_id': 'fc-saved'}, modal)), \
             patch.object(monitoring, '_checkpoint', return_value=checkpoint) as read:
            result = monitoring.trace_only(self.out, self.root)
        read.assert_called_once()
        self.assertEqual(result['status'], 'TRACE_ONLY_LOGS_NOT_FETCHED')


if __name__ == '__main__':
    unittest.main()
