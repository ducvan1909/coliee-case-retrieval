"""Independent behavioral checks for label-free R2.4 budget simulations."""
from copy import deepcopy
from hashlib import sha256
import json
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    ShortlistScope, bind_baseline_shortlist, select_baseline_shortlist,
)
from pipeline_v2.reviews.cm4_quality_r2_3.expansion_policy import bind_scored_pool
from pipeline_v2.reviews.cm4_quality_r2_4.budget_policy import (
    CONFIG, allocate_foresight, build_query_input, measure_tradeoff, sequential_step,
)


class BudgetPolicyTests(unittest.TestCase):
    def scope(self, sq='sq-1', query='query-1', run='run-1'):
        return ShortlistScope(run, query, sq, 'prep-binding')

    @staticmethod
    def row(case, score, ordinal, passage=0, text='0123456789'):
        digest = sha256(case.encode('utf-8')).hexdigest()
        preview_bytes = text.encode('utf-8')
        span = [ordinal * 100 + passage * 20,
                ordinal * 100 + passage * 20 + len(preview_bytes)]
        ref = fingerprint([case, digest, span])
        return {
            'case_id': case, 'source_hash': digest, 'span_bytes': span,
            'hit_ref': ref, 'score': score, 'case_rank': ordinal + passage,
            'open_ref': {'case_id': case, 'source_hash': digest,
                         'passage_ids': [f'{case}:{span[0]}']},
            'origins': [{'branch': 'issue', 'channel': 'dense_passage',
                         'rank': ordinal + passage,
                         'open_ref': {'case_id': case, 'source_hash': digest}}],
            'preview': {'text': text, 'span_bytes': [span[0], span[1],],
                        'text_sha256': sha256(preview_bytes).hexdigest()},
        }

    def rows(self, specs=None):
        specs = specs or [
            ('A', .999), ('A', .998), ('B', .997), ('C', .990),
            ('D', .984), ('D', .983), ('E', .982), ('F', .981),
            ('G', .980), ('H', .979), ('NEW-K', .970), ('NEW-L', .960),
        ]
        return [self.row(case, score, i + 1, passage=i if case == 'A' else 0)
                for i, (case, score) in enumerate(specs)]

    def make_input(self, sq='sq-1', event_seq=1, rows=None, query='query-1', run='run-1'):
        scope = self.scope(sq, query, run)
        raw = self.rows() if rows is None else rows
        ranked = select_baseline_shortlist(raw, review_limit=10)
        bound = bind_baseline_shortlist(ranked, scope=scope, review_limit=10)
        pool = bind_scored_pool(bound, bound.baseline.ranked_passages, scope=scope)
        return build_query_input(bound, pool, scope=scope, event_seq=event_seq)

    def test_formula_trace_and_prefix_spend_invariant(self):
        query = self.make_input()
        selection, state = sequential_step(query, variant='r24a')
        trace, rows = selection.trace, query.pool.passages
        low, high = min(r['score'] for r in rows), max(r['score'] for r in rows)
        z = [(r['score'] - low) / (high - low) for r in rows]
        t = min(1., max(0., (.985 - low) / (high - low)))
        seed_cases = set(selection.seed.candidate_case_ids)
        b0_cases = set(query.bound_baseline.baseline.candidate_case_ids)
        groups, seen = [], set()
        for i, row in enumerate(rows):
            case = row['case_id']
            if case in seed_cases or case in seen:
                continue
            seen.add(case)
            hits = ([hit for hit in query.bound_baseline.baseline.hits if hit['case_id'] == case]
                    if case in b0_cases else [row])
            groups.append((1 / (1 + abs(z[i] - t)), len(hits)))
        demand = sum(p / cost for p, cost in groups[:20])
        weights = [value + 1e-12 for value in z]
        concentration = sum((w / sum(weights)) ** 2 for w in weights)
        surplus = len(query.bound_baseline.baseline.hits) - len(selection.seed.hits)
        quota = min(20 - len(selection.seed.hits), int(surplus * demand / (1 + demand)))
        self.assertAlmostEqual(trace['demand'], demand, places=12)
        self.assertAlmostEqual(trace['concentration'], concentration, places=12)
        self.assertEqual(trace['quota'], quota)
        self.assertEqual(trace['selected_hits'], len(selection.seed.hits) + trace['added_hit_cost'])
        self.assertLessEqual(trace['selected_hits'], trace['b0_hits'] + trace['bank_before'])
        self.assertEqual(state['bank'], state['cumulative_b0'] - state['spent'])

    def test_checkpoint_resume_and_suffix_invariance(self):
        q1 = self.make_input('sq-1', 1)
        q2 = self.make_input('sq-2', 2, rows=self.rows([
            ('J', .999), ('K', .998), ('L', .997), ('M', .990), ('N', .984),
            ('O', .983), ('P', .982), ('Q', .981), ('R', .980), ('S', .979)]))
        q1_before = deepcopy(q1)
        _, state1 = sequential_step(q1, variant='r24b')
        self.assertEqual(q1, q1_before)
        result2, state2 = sequential_step(q2, state1, variant='r24b')
        resumed_checkpoint = json.loads(json.dumps(state1))
        resumed, resumed_state = sequential_step(q2, resumed_checkpoint, variant='r24b')
        self.assertEqual((resumed, resumed_state), (result2, state2))
        suffix_a = self.make_input('sq-3a', 3)
        suffix_b = self.make_input('sq-3b', 3, rows=self.rows([
            ('T', .999), ('U', .998), ('V', .997), ('W', .990), ('X', .984),
            ('Y', .983), ('Z', .982), ('AA', .981), ('AB', .980), ('AC', .979)]))
        state2_before_suffix = deepcopy(state2)
        sequential_step(suffix_a, state2, variant='r24b')
        sequential_step(suffix_b, state2, variant='r24b')
        self.assertEqual(state2, state2_before_suffix)
        branch_a_q2, branch_a_state2 = sequential_step(q2, deepcopy(state1), variant='r24b')
        branch_b_q2, branch_b_state2 = sequential_step(q2, deepcopy(state1), variant='r24b')
        self.assertEqual((branch_a_q2, branch_a_state2), (branch_b_q2, branch_b_state2))
        branch_a_q3, _ = sequential_step(suffix_a, branch_a_state2, variant='r24b')
        branch_b_q3, _ = sequential_step(suffix_b, branch_b_state2, variant='r24b')
        self.assertNotEqual(suffix_a.binding, suffix_b.binding)
        self.assertIsNotNone(branch_a_q3)
        self.assertIsNotNone(branch_b_q3)
        self.assertNotEqual(branch_a_q3, branch_b_q3)
        # Future inputs do not enter checkpoint hashes or prior selections.
        self.assertEqual(state2, sequential_step(q2, state1, variant='r24b')[1])

    def test_scope_order_and_checkpoint_tampering_rejected(self):
        q1, q2 = self.make_input('sq-1', 1), self.make_input('sq-2', 2)
        _, state = sequential_step(q1, variant='r24a')
        for query, variant in [
            (self.make_input('sq-3', 3, query='other-query'), 'r24a'),
            (self.make_input('sq-3', 3, run='other-run'), 'r24a'),
            (q1, 'r24a'), (q2, 'r24b'),
        ]:
            with self.subTest(query=query.bound_baseline.scope, variant=variant):
                with self.assertRaises(HarnessError):
                    sequential_step(query, state, variant=variant)
        bad = deepcopy(state); bad['bank'] += 1
        with self.assertRaises(HarnessError):
            sequential_step(q2, bad, variant='r24a')
        bad = deepcopy(state); bad['bank'] += 1
        bad['binding'] = fingerprint({'config': CONFIG,
                                      'state': {key: value for key, value in bad.items()
                                                if key != 'binding'}})
        with self.assertRaises(HarnessError):
            sequential_step(q2, bad, variant='r24a')
        _, next_state = sequential_step(q2, state, variant='r24a')
        self.assertLessEqual(next_state['spent'], next_state['cumulative_b0'])
        self.assertEqual(next_state['bank'], next_state['cumulative_b0'] - next_state['spent'])

    def test_restored_b0_group_is_all_or_nothing(self):
        # Seven hits belong to one dropped B0 candidate. Its full cost cannot be
        # replaced by a single passage if quota is smaller than the group.
        specs = [('A', .999), ('B', .998), ('C', .997)] + [
            ('D', .984 - i * .001) for i in range(7)]
        query = self.make_input(rows=self.rows(specs))
        result, _ = sequential_step(query, variant='r24a')
        d_hits = [hit for hit in query.bound_baseline.baseline.hits if hit['case_id'] == 'D']
        self.assertEqual(len(d_hits), 7)
        self.assertLess(result.trace['quota'], len(d_hits))
        restored = [group for group in result.added_groups if group['candidate_case'] == 'D']
        if restored:
            self.assertEqual(restored[0]['kind'], 'RESTORED_B0')
            self.assertEqual(restored[0]['cost'], len(d_hits))
            self.assertEqual(restored[0]['hits'], d_hits)
            self.assertEqual(restored[0]['source_ranks'], list(range(4, 11)))
        else:
            self.assertEqual(result.trace['added_hit_cost'] < len(d_hits), True)
        self.assertTrue(all(group['cost'] == len(group['hits']) for group in result.added_groups))

    def test_new_candidate_group_keeps_source_hit_rank_ref_and_binding(self):
        query = self.make_input()
        selection, _ = sequential_step(query, variant='r24a')
        pool = query.pool.passages
        b0_cases = set(query.bound_baseline.baseline.candidate_case_ids)
        for group in selection.added_groups:
            if group['kind'] != 'NEW_CANDIDATE':
                continue
            self.assertNotIn(group['candidate_case'], b0_cases)
            self.assertEqual(group['cost'], 1)
            self.assertEqual(len(group['hits']), 1)
            rank = group['source_ranks'][0]
            self.assertGreater(rank, 10)
            self.assertEqual(group['hits'][0], pool[rank - 1])
            self.assertEqual(group['hits'][0]['hit_ref'], pool[rank - 1]['hit_ref'])
            self.assertTrue(group['binding'])
            self.assertEqual(group['read_permission'], 'UNKNOWN')
            self.assertNotEqual(group['kind'], 'RESTORED_B0')

    def test_foresight_is_query_case_bounded_and_separate_from_sequential(self):
        q1, q2 = self.make_input('sq-1', 1), self.make_input('sq-2', 2)
        first, checkpoint = sequential_step(q1, variant='r24a')
        foresight = allocate_foresight([q1, q2], variant='r24a')
        self.assertEqual(len(foresight), 2)
        self.assertTrue(all(item.status == 'SIMULATED_FORESIGHT' for item in foresight))
        budget = sum(len(q.bound_baseline.baseline.hits) for q in (q1, q2))
        spent = sum(item.trace['selected_hits'] for item in foresight)
        self.assertLessEqual(spent, budget)
        self.assertEqual({item.trace['query_case_budget'] for item in foresight}, {budget})
        with self.assertRaises(HarnessError):
            allocate_foresight([q1, self.make_input('sq-2', 2, query='other-query')])
        with self.assertRaises(HarnessError):
            allocate_foresight([q1, self.make_input('sq-2', 2, run='other-run')])
        next_result, next_state = sequential_step(self.make_input('sq-2', 2), checkpoint, variant='r24a')
        self.assertEqual(first.status, 'SIMULATED_SEQUENTIAL')
        self.assertEqual(next_result.status, 'SIMULATED_SEQUENTIAL')
        self.assertEqual(next_state['processed'][0], checkpoint['processed'][0])

    def test_tradeoff_stays_separate_and_is_not_a_positive_gate(self):
        saturated = self.rows([
            ('A', .999), ('B', .998), ('C', .997), ('D', .996), ('E', .995),
            ('F', .994), ('G', .993), ('H', .992), ('I', .991), ('J', .990)])
        query = self.make_input(rows=saturated)
        trade = measure_tradeoff(query)
        sequential, state = sequential_step(query, variant='r24a')
        self.assertFalse(trade['eligible_positive_gate'])
        self.assertIn(trade['status'], ('SIMULATED_TRADEOFF', 'NO_NEW_CANDIDATE', 'GROUP_DOES_NOT_FIT'))
        self.assertEqual(sequential.status, 'SIMULATED_SEQUENTIAL')
        self.assertEqual(state['spent'], sequential.trace['selected_hits'])
        b0_refs = {hit['hit_ref'] for hit in query.bound_baseline.baseline.hits}
        self.assertTrue(all(hit['hit_ref'] in b0_refs for hit in trade['removed_hits']))

    def test_invalid_scores_empty_equal_and_deterministic(self):
        query = self.make_input()
        for value in (True, None, float('nan'), float('inf'), float('-inf'), [], {}):
            rows = deepcopy(query.pool.passages); rows[0]['score'] = value
            with self.subTest(value=repr(value)), self.assertRaises(HarnessError):
                bind_scored_pool(query.bound_baseline, rows, scope=query.bound_baseline.scope)
        result1, state1 = sequential_step(query, variant='r24c')
        result2, state2 = sequential_step(query, variant='r24c')
        self.assertEqual((result1, state1), (result2, state2))
        empty = self.make_input('empty', 1, rows=[])
        empty_result, empty_state = sequential_step(empty, variant='r24a')
        self.assertEqual(empty_result.added_groups, [])
        self.assertEqual(empty_state['bank'], 0)
        equal = self.make_input('equal', 1, rows=self.rows([
            (case, .99) for case in 'ABCDEFGHIJ']))
        degenerate, _ = sequential_step(equal, variant='r24a')
        self.assertEqual(degenerate.added_groups, [])
        full = self.make_input('full', 1, rows=self.rows([
            ('A', .999), ('B', .998), ('C', .997), ('D', .996), ('E', .995),
            ('F', .994), ('G', .993), ('H', .992), ('I', .991), ('J', .990)]))
        full_result, full_state = sequential_step(full, variant='r24a')
        self.assertEqual(len(full_result.seed.hits), 10)
        self.assertEqual(full_result.added_groups, [])
        self.assertEqual(full_state['bank'], 0)

    def test_bound_input_and_checkpoint_inputs_are_not_mutated(self):
        query = self.make_input()
        query_before = deepcopy(query)
        first, state = sequential_step(query, variant='r24a')
        state_before = deepcopy(state)
        query2 = self.make_input('sq-2', 2)
        query2_before = deepcopy(query2)
        sequential_step(query2, state, variant='r24a')
        self.assertEqual(query, query_before)
        self.assertEqual(query2, query2_before)
        self.assertEqual(state, state_before)
        self.assertIsNotNone(first)
        tampered = deepcopy(query.pool)
        object.__setattr__(tampered, 'binding', 'not-the-pool-binding')
        with self.assertRaises(HarnessError):
            build_query_input(query.bound_baseline, tampered,
                              scope=query.bound_baseline.scope, event_seq=1)

    def test_recursive_post_review_keys_rejected_but_literal_source_text_is_valid(self):
        for key in ('gold', 'prediction', 'verdict', 'citation_relation', 'citation_edges',
                    'pair_traces', 'tp', 'fp', 'fn', 'usage', 'cost_usd', 'GoLd'):
            rows = self.rows()
            rows[0]['origins'][0]['debug'] = {'nested': {key: 'poison-marker'}}
            scope = self.scope()
            baseline = bind_baseline_shortlist(
                select_baseline_shortlist(rows, review_limit=10), scope=scope, review_limit=10)
            pool = bind_scored_pool(baseline, baseline.baseline.ranked_passages, scope=scope)
            with self.subTest(key=key), self.assertRaises(HarnessError):
                build_query_input(baseline, pool, scope=scope, event_seq=1)

        rows = self.rows()
        rows[0] = self.row('A', .999, 1, text='literal gold verdict usage')
        query = self.make_input(rows=rows)
        selection, _ = sequential_step(query, variant='r24a')
        self.assertEqual(query.pool.passages[0]['preview']['text'], 'literal gold verdict usage')
        self.assertIsNotNone(selection)


if __name__ == '__main__':
    unittest.main()
