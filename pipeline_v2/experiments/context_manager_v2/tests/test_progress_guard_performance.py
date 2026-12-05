"""Progress semantics, cache ownership and recoverable delta trace regressions."""
from collections import Counter
from copy import deepcopy
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.experiments.context_manager_v2 import live, query_review
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.experiments.context_manager_v2.tests import test_engine as fixtures


class MemoryLedger:
    def __init__(self, events):
        self.events = events


class ProgressGuardPerformanceTests(unittest.TestCase):
    def test_resume_preserves_auto_candidate_context_at_repair_boundary(self):
        admission = {'kind': 'request_admitted', 'request_id': 'r', 'retry_of': None,
                     'consumed_refs': [], 'remaining_excerpts': [], 'excerpts': [],
                     'current_payload_source_refs': [],
                     'cm_auto_candidate_view': {'candidate_id': 'B', 'mode': 'assessment'}}
        receipt = {'kind': 'request_result', 'request_id': 'r', 'received_response': True,
                   'status': 'error', 'cm_tool_repair': {'tool': 'read_candidate_identity'}}
        events = [admission, receipt]
        state = RunState()
        context = {'mode': 'query', 'stage': 'ready', 'candidate_id': None, 'offset': 0}
        continuous = live.LoopGuard()
        continuous.observe(state, context)
        state.apply(deepcopy(admission))
        context.update(admission['cm_auto_candidate_view'])
        state.apply(deepcopy(receipt))
        expected = continuous.observe(state, context)
        resumed = live._prime_guard(SimpleNamespace(_events=lambda: events), live.LoopGuard())
        self.assertEqual(resumed, expected)
        self.assertEqual(resumed['cycles'], 1)

    def test_resume_does_not_retroactively_observe_next_prepare_import(self):
        admission = {'kind': 'request_admitted', 'request_id': 'r', 'retry_of': None,
                     'consumed_refs': [], 'remaining_excerpts': [], 'excerpts': [],
                     'current_payload_source_refs': []}
        result = {'kind': 'action_result', 'seq': 1, 'action_id': 'native',
                  'status': 'success', 'result': None, 'reload_refs': [],
                  'invalidated_assessments': [], 'reason': None,
                  'assessments': [], 'final': None, 'local_elapsed_ms': None}
        start = {'kind': 'action_started', 'seq': 2, 'action_id': 'imported',
                 'executes_tool': False, 'external_import': {'origin': 'frozen'},
                 'action': {'action': 'search_corpus', 'args': {}}, 'request_id': None}
        imported = {**result, 'seq': 3, 'action_id': 'imported',
                    'external_import': {'origin': 'frozen'},
                    'cm_context': {'mode': 'results', 'source_gate': {'s': {
                        'source_hash': 'digest', 'paragraph_handle': 'p',
                        'decision': 'no_search_needed', 'status': 'screened',
                        'visible_span_bytes': [0, 10]}}}}
        events = [admission, result, start, imported]
        state = RunState()
        context = {'mode': 'query', 'stage': 'ready', 'candidate_id': None, 'offset': 0}
        continuous = live.LoopGuard()
        continuous.observe(state, context)
        for event in (admission, result):
            state.apply(deepcopy(event))
        expected = continuous.observe(state, context)
        resumed = live._prime_guard(SimpleNamespace(_events=lambda: events), live.LoopGuard())
        self.assertEqual(resumed, expected)
        self.assertEqual(resumed['cycles'], 2)
        self.assertEqual(resumed['screened_query_bytes'], 0)

    def test_resume_keeps_initial_import_survey_progress(self):
        imported = {'kind': 'action_result', 'seq': 1, 'action_id': 'imported',
                    'external_import': {'origin': 'frozen'}, 'status': 'success',
                    'result': None, 'reload_refs': [], 'invalidated_assessments': [],
                    'reason': None, 'assessments': [], 'final': None, 'local_elapsed_ms': None,
                    'cm_context': {'mode': 'query', 'source_gate': {'s': {
                        'source_hash': 'digest', 'paragraph_handle': 'p',
                        'decision': 'no_search_needed', 'status': 'screened',
                        'visible_span_bytes': [0, 10]}}}}
        guard = live.LoopGuard()
        outcome = live._prime_guard(SimpleNamespace(_events=lambda: [imported]), guard)
        self.assertEqual(outcome['screened_query_bytes'], 10)
        self.assertIsNotNone(guard.previous)

    def test_incremental_substantive_matches_full_reducer_at_every_event(self):
        fixture = fixtures.EngineTests()
        with TemporaryDirectory() as directory:
            engine, _ = fixture.make(directory)
            fixture.search_read(engine)
            engine.step(lambda p: fixture.action(p, 'assess_case_link'))
            events = engine.events()
        runtime = RuntimeSnapshot(MemoryLedger(events))
        runtime.valid = True
        reference = RunState()
        expected_guard, actual_guard = live.LoopGuard(), live.LoopGuard()
        context = {'mode': 'query', 'stage': 'ready', 'candidate_id': None, 'offset': 0}
        self.assertEqual(expected_guard.observe(reference, context),
                         actual_guard.observe(runtime.state, context, observation=runtime.guard_observation()))
        for event in events:
            reference.apply(deepcopy(event))
            runtime._apply(event, already_applied=False)
            self.assertEqual(runtime.guard_observation(), live.substantive(reference), event['seq'])
            if event.get('cm_context'):
                context = event['cm_context']
            for key in ('cm_auto_query_view', 'cm_auto_candidate_view'):
                context = {**context, **event.get(key, {})}
            if event['kind'] == 'action_result':
                self.assertEqual(expected_guard.observe(reference, context),
                                 actual_guard.observe(runtime.state, context,
                                                      observation=runtime.guard_observation()))
        detached = runtime.guard_observation()
        detached['fetched'].clear()
        self.assertEqual(runtime.guard_observation(), live.substantive(reference))
        self.assertEqual(runtime.state.final, reference.final)

    def test_state_collection_getters_are_bounded_by_fields_not_ref_count(self):
        state = RunState()
        state.catalog = {str(i): {'case_id': 'B', 'source_hash': 'hash',
                                 'span_bytes': [i, i + 1], 'text': 'x'} for i in range(50)}
        state.delivered = set(state.catalog)
        state.assessments = {str(i): {'candidate_id': 'B', 'status': 'accepted',
                                     'a_context_refs': [], 'b_passage_refs': [str(i)]}
                             for i in range(50)}
        counts = Counter()

        class Counted:
            def __getattr__(self, field):
                counts[field] += 1
                return deepcopy(getattr(state, field))

        self.assertEqual(live.substantive(Counted()), live.substantive(state))
        self.assertTrue(counts)
        self.assertTrue(all(n == 1 for n in counts.values()), counts)
        counts.clear()
        query = {'candidate_ids': ['B'] * 50, 'need_id': 'need', 'query_id': 'q',
                 'phase': 'reviewing', 'survey_exposed': [], 'raw_exposed': [],
                 'conclusion': None, 'passage_review': False, 'priorities': {}, 'issue': 'rule'}
        query_review.progress(query, Counted())
        self.assertTrue(all(n <= 1 for n in counts.values()), counts)

    def test_delta_trace_reconstructs_exact_queries_including_edited_refs(self):
        fixture = fixtures.EngineTests()
        with TemporaryDirectory() as directory:
            engine, _ = fixture.make(directory)
            fixture.search_read(engine)
            runtime = engine._runtime
            context = engine.context()
            cache, reconstructed = {}, {}

            def check(checkpoint=False):
                result = query_review.trace_queries(runtime.events, context, cache, checkpoint=checkpoint)
                if result['kind'] == 'snapshot':
                    reconstructed.clear()
                for key in result['removed_query_ids']:
                    reconstructed.pop(key, None)
                reconstructed.update(deepcopy(result['queries']))
                self.assertEqual(reconstructed, query_review.queries(runtime.events, context))
                exported = deepcopy(result)
                result['queries'].clear()  # exported deltas never own the cache
                return exported

            self.assertEqual(check()['kind'], 'snapshot')
            self.assertEqual(check()['queries'], {})
            qid = next(iter(runtime.queries))
            context.setdefault('query_conclusions', {})[qid] = {'reason': 'initial', 'refs': ['ref-a']}
            check()
            context['query_conclusions'][qid]['reason'] = 'edited'
            context['query_conclusions'][qid]['refs'].append('ref-b')
            check()
            runtime.projection_epoch += 1
            self.assertEqual(check()['kind'], 'snapshot')
            runtime.queries.clear()
            check()

    def test_failed_trace_does_not_consume_delta_or_lineage_cursor(self):
        fixture = fixtures.EngineTests()
        with TemporaryDirectory() as directory:
            engine, _ = fixture.make(directory)
            fixture.search_read(engine)
            guard = live.LoopGuard()
            state, context = engine.state(), engine.context()
            outcome = guard.observe(state, context)

            class FailedTrace:
                def emit(self, *args, **kwargs):
                    raise OSError('write failed')

            with self.assertRaises(OSError):
                live._trace_progress(engine, guard, FailedTrace(), 'warn', state, context, outcome)
            self.assertEqual(guard._query_trace_cache, {})
            self.assertIsNone(guard._trace_prefix_seq)
            rows = []
            trace = SimpleNamespace(emit=lambda name, **fields: rows.append(fields))
            live._trace_progress(engine, guard, trace, 'warn', state, context, outcome)
            self.assertEqual(rows[0]['query_review_kind'], 'snapshot')
            self.assertEqual(rows[0]['query_review'], query_review.queries(engine._events(), context))
            self.assertIsNotNone(rows[0]['ledger_seq'])
            self.assertIsNotNone(rows[0]['ledger_prefix_sha256'])


if __name__ == '__main__':
    unittest.main()
