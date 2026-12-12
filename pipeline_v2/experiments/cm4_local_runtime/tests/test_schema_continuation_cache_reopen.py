"""Offline checks for durable cache reconciliation after a worker restart."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.experiments.cm4_local_runtime import schema_recovery
from pipeline_v2.experiments.cm4_modal_runtime.compute import integration, storage
from pipeline_v2.experiments.cm4_modal_runtime.compute.cache import HiddenCache
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CacheRegistry
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2 import survey_policy, source_gate
from pipeline_v2.agent_harness.ledger import Ledger

ROOT = Path(__file__).resolve().parents[4]
RUNS = ROOT / 'cache/cm4-runs'


class DurableCacheReopenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        candidates = sorted(
            (path for path in RUNS.glob('selected10-*')
             if path.is_dir() and (path / 'SCHEMA_IMPORTED.json').is_file()),
            key=lambda path: (path / 'RUN.json').stat().st_mtime_ns
            if (path / 'RUN.json').is_file() else -1,
            reverse=True,
        )
        for candidate in candidates:
            try:
                descriptor = schema_recovery.validate_import(ROOT, candidate)
            except (OSError, ValueError, KeyError, TypeError):
                continue
            cls.run_directory = candidate
            cls.descriptor = descriptor
            break
        else:
            raise unittest.SkipTest('No verified schema continuation artifact is available')

    def test_materialized_hit_is_reconciled_from_success_receipt_after_reopen(self):
        item_id = 'item-1'
        observation = {'dual_retrieval': {'retrieval_query': 'citation text',
                                           'hits': [{'case_id': '049568.txt'}]}}
        decision = {
            'stable_source_id': 'stable-1', 'decision_revision': 1, 'source_hash': 'hash-1',
            'source_ref': 'ref-1', 'paragraph_handle': 'para-1',
            'proposition': {'text': 'find cited source', 'span_bytes': [0, 12]},
            'a_supports': [], 'status': 'approved', 'decision': 'source_needed',
            'query_contract': 'source_query_v1',
            'embedding_query_budget': None,
        }
        decision['retrieval_query'] = 'find cited source'
        gate_ref = 'gate-1'
        need_id = 'need-1'
        closure_id = 'closure-1'
        closure_entry = {
            'decision': decision,
            'decision_fingerprint': survey_policy.decision_identity(decision),
            'query_text': source_gate.query_text(decision),
        }
        context = {
            'survey': {'policy': survey_policy.POLICY, 'phase': 'retrieval', 'completion': closure_id,
                       'closures': [{'closure_id': closure_id, 'permits': {gate_ref: closure_entry}}],
                       'consumed': {}},
            'source_gate': {gate_ref: dict(decision)}, 'need_id': need_id, 'candidate_id': None, 'mode': 'query',
            'pair_progress': {}, 'stage': 'ready',
        }
        action = {'action': 'search_corpus', 'args': {'_m6_need': {
            'source_gate_ref': gate_ref, 'source_need_id': need_id}}}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            binding = {'closure_id': closure_id}
            item = {'item_id': item_id, 'source_need_ref': gate_ref, 'action': action,
                    'decision_fingerprint': closure_entry['decision_fingerprint'],
                    'binding': binding}
            plan = {'query_case': '024310.txt', 'bindings': {'offline': 'fixed'}, 'items': [item]}
            cache_dir = root / 'wave'
            cache = HiddenCache(cache_dir, plan)
            result = cache.path(item_id)
            result.parent.mkdir(parents=True)
            storage.write(result, {'item_id': item_id, 'plan_sha256': cache.plan_hash,
                                   'binding': binding, 'observation': observation})
            registry = CacheRegistry(plan['bindings'])
            registry.add(cache)
            self.assertIn(gate_ref, registry.ready(context))
            ledger = Ledger(root / 'native/session')
            with ledger.writer() as db:
                Ledger.append(db, 'action_started', action_id='act-1', request_id='req-1',
                              action=action, cm_context=context)
            engine = Engine.__new__(Engine)
            engine.gate_enabled = True
            engine._transition_result(context, action, {
                'status': 'success', 'action_id': 'act-1',
                'result': {'observation': observation},
            })
            self.assertIn(gate_ref, context['survey']['consumed'])
            with ledger.writer() as db:
                Ledger.append(db, 'action_result', action_id='act-1', request_id='req-1',
                              status='success', result={'observation': observation}, cm_context=context)
            storage.write(root / 'context.json', context)
            reopened_context = storage.read(root / 'context.json')
            restarted_cache = HiddenCache(cache_dir, plan)
            restarted_registry = CacheRegistry(plan['bindings'])
            restarted_registry.add(restarted_cache)
            self.assertEqual(restarted_registry.ready(reopened_context), {})
            events = ledger.read()
            summary = integration.reconcile(restarted_cache, events)
        self.assertEqual(summary['materialized'], 1)
        self.assertEqual(summary['consumed_from_matching_native_receipts'], 1)
        self.assertEqual(summary['materialized_not_yet_consumed'], 0)
        self.assertEqual(summary['ambiguous_receipt_matches'], [])

    def test_imported_run_reopens_with_original_prefix_and_no_drift(self):
        descriptor = self.descriptor
        case = self.run_directory / schema_recovery.FIRST_CASE
        events = schema_recovery._events(case)
        event_count = descriptor['event_count']
        self.assertGreaterEqual(len(events), event_count)
        self.assertEqual(events[1:event_count],
                         schema_recovery._events(ROOT / descriptor['source_directory'] /
                                                 schema_recovery.FIRST_CASE)[1:event_count])
