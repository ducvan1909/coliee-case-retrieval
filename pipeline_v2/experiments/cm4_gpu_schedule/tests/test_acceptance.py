"""Independent offline acceptance using recorded legal evidence, never fake legal text."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.m6_hybrid import observation

ROOT = Path(__file__).resolve().parents[4]


def read(path):
    return json.loads(Path(path).read_bytes())


class SchedulingAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = read(next((ROOT / 'cache/c3full/jobs').glob('*/spec.json')))
        cls.native = Path(cls.spec['job_dir'])
        db = sqlite3.connect((cls.native / 'session/events.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)
        try:
            cls.events = [{'seq': seq, **json.loads(raw)} for seq, raw in db.execute('SELECT seq,record FROM events ORDER BY seq')]
        finally:
            db.close()
        cls.context = next(e['cm_context'] for e in reversed(cls.events) if e.get('cm_context'))
        cls.searches = [e for e in cls.events[507:] if e['kind'] == 'action_result'
                        and e.get('result', {}).get('observation', {}).get('cm4_passage_review')]
        cls.diags = {read(p)['m3_request_id']: read(p) for p in (cls.native / 'retrieval_diagnostics').glob('*.json')}
        cls.rank_results = [read(p) for p in (cls.native / 'reranker').glob('*/result.json')]

    def setUp(self):
        for name in ('connect', 'connect_ex'):
            mocked = patch.object(socket.socket, name, side_effect=AssertionError('Network forbidden in acceptance'))
            mocked.start(); self.addCleanup(mocked.stop)

    @staticmethod
    def raw_reader(case):
        return (ROOT / 'data/task1_train_files_2026/cases' / case).read_bytes()

    def test_four_recorded_searches_match_frozen_original_and_split_path(self):
        old_path = Path(self.spec['snapshot_root']) / 'pipeline_v2/experiments/context_manager_v2/dual_search.py'
        module_spec = importlib.util.spec_from_file_location('recorded_original_dual_search', old_path)
        old = importlib.util.module_from_spec(module_spec); module_spec.loader.exec_module(old)
        self.assertEqual(len(self.searches), 4)
        for event in self.searches:
            action = next(e['action'] for e in self.events if e['kind'] == 'action_started' and e['action_id'] == event['action_id'])
            expected = event['result']['observation']
            branch = expected['dual_retrieval']['branches']['source']
            diagnostic = self.diags[branch['request_id']]
            scores = {row['hit_ref']: row['score'] for row in expected['dual_retrieval']['scored_passages']}
            def fallback(case, query):
                rows = []
                for row in expected['dual_retrieval']['scored_passages']:
                    for origin in row['origins']:
                        if row['case_id'] == case and origin['branch'] == 'case_local':
                            rows.append({key: row[key] for key in ('case_id', 'source_hash', 'span_bytes')} |
                                        {key: origin[key] for key in ('rank', 'score', 'open_ref')})
                return rows
            calls = []
            def execute(current):
                self.assertEqual(current['args']['text'], diagnostic['query'])
                recorded = deepcopy(diagnostic['result'])
                # Canonical JSON sorts object keys; restore the native channel traversal order.
                for hit in recorded['hits']:
                    hit['channels'] = {name: hit['channels'][name] for name in
                                       ('case_bm25', 'passage_bm25', 'dense_passage') if name in hit['channels']}
                value = observation(recorded, current['args']['_m6_need'])
                value.observation['cm4_branch_action_id'] = branch['action_id']
                return value
            def rerank(query, documents):
                calls.append((query, documents))
                prepared = DualSearch(lambda *_: self.fail('prepare called reranker'), fallback=fallback).prepare(action, execute, self.raw_reader)
                self.assertEqual(documents, prepared['documents'])
                return [scores[row['hit_ref']] for row in prepared['passages']]
            original = old.DualSearch(rerank, fallback=fallback)(action, execute, self.raw_reader)
            current = DualSearch(rerank, fallback=fallback)(action, execute, self.raw_reader)
            split = DualSearch(lambda *_: self.fail('hidden prepare must not invoke reranker'), fallback=fallback)
            prepared = split.prepare(action, execute, self.raw_reader)
            replayed = split.finish(prepared, [scores[row['hit_ref']] for row in prepared['passages']])
            self.assertEqual(original, current)
            self.assertEqual(original, replayed)
            self.assertEqual(original.observation, expected)
            self.assertEqual(len(calls), 2)
            mutated = deepcopy(prepared); mutated['documents'][0] += ' '
            with self.assertRaises(Exception): split.finish(mutated, [0.] * len(prepared['passages']))

    def test_native_history_is_not_changed_by_hidden_computation(self):
        from pipeline_v2.experiments.cm4_gpu_schedule.core import freeze
        before = deepcopy(self.context)
        feasibility = read(ROOT / 'pipeline_v2/reviews/cm4_gpu_scheduling_plan_20261129/feasibility.json')
        blocked = [item['source_need_ref'] for item in feasibility['items'] if item.get('blocked_unknown')]
        # The active action is independently authoritative if the feasibility format changes.
        active = self.events[-1]['action']['args']['_m6_need']['source_gate_ref']
        blocked = list(set(blocked + [active]))
        plan = freeze(self.context, '065831.txt', self.raw_reader('065831.txt'),
                      {'fixture_index': 'sealed-recorded-index'}, blocked_refs=blocked)
        self.assertEqual(self.context, before)
        self.assertEqual(len(plan['items']), 20)
        self.assertEqual(len(plan['blocked_items']), 1)
        self.assertNotIn(active, {item['source_need_ref'] for item in plan['items']})
        self.assertEqual(sum(item['input_tokens'] for item in plan['items']), 1908)

    def test_hidden_cache_no_exposure_and_stale_revision_defer_closure_rejected(self):
        from pipeline_v2.experiments.cm4_gpu_schedule.core import freeze
        from pipeline_v2.experiments.cm4_gpu_schedule.cache import HiddenCache, CachedDualSearch
        active = self.events[-1]['action']['args']['_m6_need']['source_gate_ref']
        context = deepcopy(self.context); before = deepcopy(context)
        plan = freeze(context, '065831.txt', self.raw_reader('065831.txt'),
                      {'fixture_index': 'sealed-recorded-index'}, blocked_refs=[active], count=4)
        item = plan['items'][0]
        # Empty compute fixture tests cache state transitions without inventing legal passages.
        result = ToolResult({'query_case': '065831.txt', 'm6_source_need': item['action']['args']['_m6_need'],
                             'hits': [], 'dual_retrieval': {'scored_passages': []}}, candidates=())
        with TemporaryDirectory() as temp:
            cache = HiddenCache(temp, plan); cache.put(item['item_id'], result)
            cache.put(item['item_id'], result)  # Idempotent durable computation; no extra semantic event.
            self.assertEqual(context, before)
            foreign = deepcopy(result)
            foreign.observation['m6_source_need']['source_gate_ref'] = 'foreign-scope'
            with self.assertRaises(Exception): cache.put(item['item_id'], foreign)
            wrapper = CachedDualSearch(lambda *_: self.fail('Cache hit invoked live retrieval'), cache,
                                       lambda: context, self.raw_reader, bindings=lambda: plan['bindings'])
            published = wrapper(item['action'], lambda *_: self.fail('Cache hit invoked branch'), self.raw_reader)
            self.assertEqual(published, result)
            self.assertEqual(context, before)
            self.assertEqual(wrapper.hits, 1)
            with self.assertRaises(Exception):
                cache.lookup(item['action'], context, self.raw_reader, {'fixture_index': 'changed-index'})
            for change in ('revision', 'defer', 'closure', 'query'):
                current = deepcopy(context); action = deepcopy(item['action'])
                if change == 'revision': current['source_gate'][item['source_need_ref']]['decision_revision'] += 1
                elif change == 'defer': current['source_gate'][item['source_need_ref']]['status'] = 'search_deferred'
                elif change == 'closure': current['survey']['completion'] = 'foreign-closure'
                else: action['args']['text'] += ' '
                self.assertIsNone(cache.lookup(action, current, self.raw_reader), change)
            self.assertEqual(context, before)

    def test_journal_missing_reservation_cannot_bypass_token_cap(self):
        from pipeline_v2.experiments.cm4_gpu_schedule.journal import RPCJournal
        with TemporaryDirectory() as temp:
            journal = RPCJournal(temp, {'embedding': {'max_requests': 2, 'max_input_tokens': 0}})
            called = []
            with self.assertRaises(Exception):
                journal.submit('a' * 64, 'embedding', {'texts': ['mechanical RPC fixture']},
                               {'logical_items': 1}, lambda _: called.append(1) or SimpleNamespace(object_id='fc-fake'))
            self.assertFalse(called)

    def test_journal_crash_before_call_id_never_resubmits_and_mixed_results_survive(self):
        from pipeline_v2.experiments.cm4_gpu_schedule.journal import RPCJournal
        with TemporaryDirectory() as temp:
            limits = {'embedding': {'max_requests': 3, 'max_input_tokens': 30}}
            journal = RPCJournal(temp, limits); spawned = []; gets = []
            def crash(_): spawned.append('crash'); raise RuntimeError('Synthetic interruption after durable admission')
            with self.assertRaises(RuntimeError): journal.submit('b' * 64, 'embedding', {'fixture': 1}, {'input_tokens': 10, 'logical_items': 1}, crash)
            with self.assertRaises(Exception): RPCJournal(temp, limits).submit('b' * 64, 'embedding', {'fixture': 1}, {'input_tokens': 10, 'logical_items': 1}, crash)
            self.assertEqual(spawned, ['crash'])
            key = 'c' * 64
            def spawn(_): spawned.append('success'); return SimpleNamespace(object_id='fc-offline-only')
            journal.submit(key, 'embedding', {'fixture': 2}, {'input_tokens': 10, 'logical_items': 1}, spawn)
            def wait(call, receipt):
                self.assertEqual(receipt['call_id'], 'fc-offline-only')
                gets.append(call); return {'input_tokens': 10, 'output_tokens': 0, 'remote_elapsed_seconds': .2}
            raw = RPCJournal(temp, limits).collect(key, lambda cid: cid, lambda _: None, wait=wait)
            replayed = RPCJournal(temp, limits).collect(key, lambda _: self.fail('Completed call resolved again'), lambda _: None, wait=lambda *_: self.fail('Completed call polled again'))
            self.assertEqual(raw, replayed); self.assertEqual(gets, ['fc-offline-only'])
            self.assertEqual(spawned, ['crash', 'success'])
            usage = journal.usage()['embedding']
            self.assertEqual(usage['physical_requests'], 2)
            self.assertEqual(usage['unknown_calls'], 1)
            self.assertEqual(usage['known_input_tokens'], 10)

    def test_journal_same_call_pending_and_invalid_known_usage_not_zeroed(self):
        from pipeline_v2.experiments.cm4_gpu_schedule.journal import RPCJournal
        with TemporaryDirectory() as temp:
            journal = RPCJournal(temp, {'embedding': {'max_requests': 2, 'max_input_tokens': 20}})
            key = 'd' * 64; count = []
            def get(timeout):
                count.append(timeout)
                if len(count) == 1: raise TimeoutError('Synthetic pending interval')
                return {'input_tokens': 10, 'remote_elapsed_seconds': .125}
            call = SimpleNamespace(object_id='fc-local-pending', get=get)
            journal.submit(key, 'embedding', {'fixture': 1}, {'input_tokens': 10, 'logical_items': 1}, lambda _: call)
            result = journal.collect(key, lambda cid: call if cid == call.object_id else self.fail('Foreign call ID'), lambda _: None)
            self.assertEqual(len(count), 2)
            self.assertEqual(result['input_tokens'], 10)
            bad = 'e' * 64
            journal.submit(bad, 'embedding', {'fixture': 2}, {'input_tokens': 10, 'logical_items': 1}, lambda _: SimpleNamespace(object_id='fc-local-invalid'))
            def reject(_): raise ValueError('Mechanical invalid-provider-result fixture')
            with self.assertRaises(ValueError): journal.collect(bad, lambda _: None, reject, wait=lambda *_: {'input_tokens': 7})
            with self.assertRaises(Exception): journal.collect(bad, lambda _: self.fail('Invalid call re-resolved'), lambda _: None)
            usage = journal.usage()['embedding']
            self.assertEqual(usage['known_input_tokens'], 17)
            self.assertEqual(usage['invalid_calls'], 1)
            self.assertEqual(usage['unknown_provider_time_calls'], 1)

    def test_complete_wave_overlaps_cpu_and_reopens_without_rpc_or_exposure(self):
        from pipeline_v2.experiments.cm4_gpu_schedule.core import freeze
        from pipeline_v2.experiments.cm4_gpu_schedule.runner import WaveRunner, PhaseLease
        active = self.events[-1]['action']['args']['_m6_need']['source_gate_ref']
        context = deepcopy(self.context); before = deepcopy(context)
        plan = freeze(context, '065831.txt', self.raw_reader('065831.txt'),
                      {'embedding': {'fixture': 'offline'}, 'reranker': {'fixture': 'offline'}},
                      blocked_refs=[active], count=4)
        plan['runtime'] = {'limits': {'embedding': {'max_requests': 10, 'max_input_tokens': 10000},
                                     'reranker': {'max_requests': 4, 'max_reserved_tokens': 100000}},
                           'reranker_function_id': 'offline-only'}
        order = []; calls = {}; updates = []
        class EmptySession:
            def prepare_lexical(self, query, case, limit): order.append('lexical'); return {'query': query}
            def search_with_attested_query_vector(self, query, case, attestation, limit, prepared):
                order.append('dense')
                return {'channels': {}, 'query_case': case, 'request_id': 'offline-search', 'hits': []}
        def submit(payload):
            order.append('submit'); cid = 'fc-offline-' + str(len(calls))
            calls[cid] = {'input_tokens': sum(item['input_tokens'] for item in plan['items']
                                             if item['query'] in payload['texts']), 'remote_elapsed_seconds': .01}
            return SimpleNamespace(object_id=cid)
        embed = SimpleNamespace(submit=submit, resolve=lambda cid: cid, validate=lambda raw, payload: None)
        rank = SimpleNamespace(submit=lambda _: self.fail('Empty passage set invoked reranker'),
                               resolve=lambda _: self.fail('No rank result expected'), validate=lambda *_: None)
        def wait(call, receipt): order.append('collect'); return calls[call]
        with TemporaryDirectory() as temp:
            runner = WaveRunner(temp, plan, EmptySession(), self.raw_reader, None, embed, rank,
                                lease=PhaseLease(lambda phase, config: updates.append((phase, config))), wait=wait)
            result = runner.run(batch_size=2)
            self.assertFalse(result['errors']); self.assertEqual(result['materialized'], 4)
            self.assertEqual(order[:2], ['submit', 'submit'])
            self.assertLess(order.index('lexical'), order.index('collect'))
            self.assertEqual(len(calls), 2)
            runner.run(batch_size=2)
            self.assertEqual(len(calls), 2, 'Reopen must not resubmit any successful RPC')
            self.assertEqual(context, before)
            self.assertTrue(all(config['min_containers'] == 0 for _, config in updates))
            self.assertEqual([x['event'] for x in runner.lease.events], ['enter', 'exit', 'enter', 'exit'] * 2)
            try: runner.run(batch_size=1)
            except Exception: pass
            self.assertEqual(len(calls), 2, 'Changing partition must not resubmit items under new physical keys')


if __name__ == '__main__':
    unittest.main()
