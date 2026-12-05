from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json
from pipeline_v2.experiments.cm4_modal_runtime import continuation


class UnknownPolicyTests(unittest.TestCase):
    def setUp(self):
        self.block = {'gate_ref': 'old', 'need_id': 'n', 'query_sha256': sha256(b'query').hexdigest(),
                      'source_hash': 'source', 'source_case': 'A.txt', 'source_span_bytes': [10, 20],
                      'stable_source_id': 'stable', 'status': 'unknown', 'resend_authorized': False,
                      'reason': 'Unknown external receipt'}

    def context(self, **changes):
        row = {'source_hash': 'source', 'paragraph': {'case_id': 'A.txt'},
               'proposition': {'text': 'new query', 'span_bytes': [40, 50]},
               'visible_span_bytes': [40, 50], 'status': 'approved'}
        row.update(changes)
        return {'source_gate': {'new': row}}

    def test_unknown_is_blocked_after_gate_revision_or_grouping(self):
        for changes in ({'stable_source_id': 'stable'}, {'group_members': ['new', 'old']},
                        {'proposition': {'text': 'query', 'span_bytes': [40, 50]}},
                        {'visible_span_bytes': [19, 25]},
                        {'a_supports': [{'role': 'citation', 'text': 'support', 'span_bytes': [15, 18]}]}):
            with self.subTest(changes=changes):
                self.assertTrue(continuation.row_blocked(self.context(**changes), 'new', self.block))
        self.assertFalse(continuation.row_blocked(self.context(), 'new', self.block))
        self.assertFalse(continuation.row_blocked(self.context(source_hash='other', visible_span_bytes=[10, 20]), 'new', self.block))

    def test_finish_cannot_bypass_unknown_by_defer_and_wrappers_restore(self):
        from pipeline_v2.experiments.context_manager_v2 import survey_policy
        original_permit, original_finish = survey_policy.permit, survey_policy.can_finish
        engine = SimpleNamespace(_feedback=lambda context: {'last_action': {}})
        close = continuation.install_unknown_policy(engine, {'block': self.block})
        try:
            self.assertFalse(survey_policy.can_finish({'survey': {'phase': 'retrieval'}}, ()))
            self.assertEqual(engine._feedback({})['external_execution_blocks'][0]['status'], 'unknown')
            self.assertIsNone(survey_policy.permit({'source_gate': {'old': {}}}, 'old'))
        finally:
            close()
        self.assertIs(survey_policy.permit, original_permit)
        self.assertIs(survey_policy.can_finish, original_finish)

    def test_registry_nonquery_rows_do_not_raise_or_block_unrelated_work(self):
        for row in (None, {}, {'proposition': None}, {'proposition': {}},
                    {'status': 'unresolved', 'proposition': None, 'signal': None, 'a_supports': None},
                    {'status': 'hidden', 'proposition': None, 'paragraph': None, 'group_members': None},
                    {'proposition': {'text': None}, 'visible_span_bytes': [None, None]},
                    {'proposition': {'text': ''}, 'a_supports': [None, {}]}):
            with self.subTest(row=row):
                self.assertFalse(continuation.row_blocked({'source_gate': {'new': row}}, 'new', self.block))
        self.assertFalse(continuation.row_blocked({'source_gate': {}}, 'missing', self.block))

    def test_nonquery_rows_still_protect_unknown_identity_and_anchor(self):
        for row in ({'proposition': None}, {'group_members': ['old'], 'proposition': None},
                    {'stable_source_id': 'stable', 'proposition': None}):
            key = 'old' if row == {'proposition': None} else 'new'
            self.assertTrue(continuation.row_blocked({'source_gate': {key: row}}, key, self.block))
        context = self.context(proposition=None, visible_span_bytes=[10, 20], status='unresolved')
        self.assertTrue(continuation.row_blocked(context, 'new', self.block))
        context['source_gate']['new']['source_hash'] = 'different'
        self.assertFalse(continuation.row_blocked(context, 'new', self.block))

    def test_cumulative_controller_caps_charge_prefix_once(self):
        baseline = {'requests': 220, 'actions': 215, 'retries': 0,
                    'charged_input_tokens': 1023077, 'charged_output_tokens': 27131}
        remaining = {'max_requests': 1109, 'max_actions': 1109, 'max_retries': 0,
                     'max_input_tokens': 9804672, 'max_total_tokens': 11026256,
                     'max_output_tokens': 1024, 'max_payload_tokens': 8500}
        caps = continuation.cumulative_controller_budget(baseline, remaining)
        self.assertEqual(caps['max_requests'], 1329)
        self.assertEqual(caps['max_actions'], 1324)
        self.assertEqual(caps['max_input_tokens'], 10827749)
        self.assertEqual(caps['max_total_tokens'], 12076464)
        self.assertEqual(remaining['max_requests'], 1109)


class RecordedParentTests(unittest.TestCase):
    """Actual immutable prefix, with a disposable child and no provider objects."""
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[4]
        cls.manifest_path = cls.root/'cache/cm4-modal-overlay-20261129-diskfix/manifest.json'
        if not cls.manifest_path.exists():
            raise unittest.SkipTest('Archived real bundle manifest is not available in this checkout')
        cls.manifest = read_json(cls.manifest_path)
        cls.descriptor = continuation.describe(cls.root, cls.manifest)
        cls.parent_path = cls.root/cls.descriptor['parent_events_path']
        cls.parent = Ledger(cls.parent_path.parent).read()

    def make_child(self, directory):
        ledger = Ledger(Path(directory)/'session')
        initial = deepcopy(self.parent[0])
        initial.pop('seq')
        initial['config']['budget'] = deepcopy(self.descriptor['cumulative_controller_budget'])
        with ledger.writer() as db:
            Ledger.append(db, **initial)
        runtime = SimpleNamespace(valid=True)
        runtime.invalidate = lambda: setattr(runtime, 'valid', False)
        return SimpleNamespace(harness=SimpleNamespace(ledger=ledger), _runtime=runtime,
                               context=lambda: deepcopy(next(e['cm_context'] for e in reversed(ledger.read())
                                                             if 'cm_context' in e)))

    def test_actual_prefix_quarantine_preserves_decisions_usage_and_evidence_idempotently(self):
        original_hash = digest(self.parent_path)
        baseline = RunState(self.parent)
        old_context = next(e['cm_context'] for e in reversed(self.parent) if 'cm_context' in e)
        with TemporaryDirectory(dir=self.root/'cache') as temporary:
            engine = self.make_child(temporary)
            report = continuation.seed_engine(engine, self.root, self.manifest, self.descriptor)
            events = engine.harness.ledger.read()
            state = RunState(events)
            self.assertEqual(len(events), 871)
            self.assertEqual(report['provider_calls'], 0)
            self.assertFalse(engine._runtime.valid)
            self.assertEqual(events[1:870], self.parent[1:])
            self.assertIsNone(state.active_action)
            self.assertEqual(state.usage(), baseline.usage())
            for name in ('catalog', 'delivered', 'current', 'candidates', 'assessments', 'active_assessments',
                         'pending_assessments', 'pending', 'source_requests', 'source_hashes'):
                self.assertEqual(getattr(state, name), getattr(baseline, name), name)
            context = engine.context()
            for name in ('candidate_conclusions', 'query_conclusions', 'source_gate', 'survey'):
                self.assertEqual(context[name], old_context[name], name)
            self.assertEqual(len(context['external_execution_blocks']), 1)
            self.assertEqual(context['source_gate'][self.descriptor['block']['gate_ref']]['status'], 'approved')
            before = digest(engine.harness.ledger.path/'events.sqlite3')
            self.assertEqual(continuation.seed_engine(engine, self.root, self.manifest, self.descriptor), report)
            self.assertEqual(digest(engine.harness.ledger.path/'events.sqlite3'), before)
        self.assertEqual(digest(self.parent_path), original_hash)

    def test_descriptor_or_initial_source_drift_fails_before_import(self):
        with TemporaryDirectory(dir=self.root/'cache') as temporary:
            engine = self.make_child(temporary)
            bad = deepcopy(self.descriptor)
            bad['block']['reserved_input_tokens'] += 1
            with self.assertRaises(ValueError):
                continuation.seed_engine(engine, self.root, self.manifest, bad)
            self.assertEqual(len(engine.harness.ledger.read()), 1)


if __name__ == '__main__':
    unittest.main()
