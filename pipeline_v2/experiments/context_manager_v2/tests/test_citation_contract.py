"""Citation-only decisions: scoped evidence, no assessment selector and no extra negative call."""
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import json
import base64
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import citation_contract, query_review, passage_review
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures


class CitationContractTests(unittest.TestCase):
    def make(self, directory):
        helper = fixtures.PassageReviewTests()
        constructor = fixtures.Engine
        with patch.object(fixtures, 'Engine', lambda *a, **kw: constructor(
                *a, **kw, decision_contract=citation_contract.VERSION)):
            engine, tools = helper.make_engine(directory)
        engine.identity_check_enabled = True
        helper.start(engine)
        engine.survey_first = True
        helper.survey_then_open(engine, 'B_A')
        return engine, tools

    def roles(self, prepared):
        branch = next(b for b in prepared['manifest']['schema']['anyOf']
                      if b['properties']['action']['const'] == 'request_identity_check')
        fields = branch['properties']['args']['properties']
        return {role: fields[role]['items'].get('enum', [])[:1]
                for role in ('a_refs', 'b_identity_refs', 'b_rule_refs')}

    def freeze(self, engine, status='bound', empty_identity=False):
        roles = self.roles(engine.prepare(admit=False))
        roles['b_rule_refs'] = []
        if empty_identity:
            roles['b_identity_refs'] = []
        engine.step({'action': 'request_identity_check', 'args': {**roles, 'target_status': status}})
        frozen = engine.prepare(admit=False)
        role_view = frozen['payload']['m6']['identity_check']['roles']
        return frozen, role_view

    def finish(self, engine, frozen, roles, relation):
        action = {'action': 'conclude_candidate', 'args': {
            'citation_relation': relation, 'a_refs': roles['a_refs'],
            'identity_refs': roles['b_identity_refs'], 'b_refs': roles['b_rule_refs'],
            'reason': 'Local fixture checks citation protocol, not semantic truth.'}}
        self.assertTrue(Draft202012Validator(frozen['manifest']['schema']).is_valid(action))
        engine.step(action)
        return engine.context()

    def test_positive_without_doctrine_refs_commits_no_assessment_and_stop_keeps_edge(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            frozen, roles = self.freeze(engine)
            context = self.finish(engine, frozen, roles, 'cites_B')
            self.assertEqual(citation_contract.reduce(context)['prediction'], ['B_A'])
            self.assertEqual(engine.state().assessments, {})
            engine.harness.selector = lambda *_: (_ for _ in ()).throw(AssertionError('legacy selector'))
            engine.stop('operator_stop_file')
            self.assertEqual(engine.state().final['prediction'], ['B_A'])
            self.assertFalse(engine.state().final['fallback'])

    def test_unbound_unresolved_after_open_allows_both_B_roles_empty(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            frozen, roles = self.freeze(engine, 'unbound', empty_identity=True)
            context = self.finish(engine, frozen, roles, 'unresolved')
            result = citation_contract.reduce(context)
            self.assertEqual(result['prediction'], [])
            self.assertEqual(result['unresolved_citation_decisions'], 1)
            engine.stop('operator_stop_file')
            self.assertEqual(engine.state().final['unresolved_citation_decisions'], 1)

    def test_unbound_positive_is_rejected_and_old_output_fields_not_offered(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            frozen, roles = self.freeze(engine, 'unbound')
            fields = frozen['manifest']['schema']['anyOf'][0]['properties']['args']['properties']
            self.assertEqual(set(fields), {'citation_relation', 'a_refs', 'identity_refs', 'b_refs', 'reason'})
            engine.step({'action': 'conclude_candidate', 'args': {
                'citation_relation': 'cites_B', 'a_refs': roles['a_refs'],
                'identity_refs': roles['b_identity_refs'], 'b_refs': [], 'reason': 'Not bound.'}})
            self.assertFalse(engine.context().get('citation_edges'))

    def test_direct_negative_uses_existing_final_without_identity_call(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            prepared = engine.prepare(admit=False)
            branch = next(b for b in prepared['manifest']['schema']['anyOf']
                          if b['properties']['action']['const'] == 'conclude_candidate')
            fields = branch['properties']['args']['properties']
            self.assertEqual(fields['citation_relation']['enum'], ['cites_other', 'unresolved'])
            roles = self.roles(prepared)
            before = engine.state().usage()['requests']
            engine.step({'action': 'conclude_candidate', 'args': {
                'citation_relation': 'cites_other', 'a_refs': roles['a_refs'],
                'identity_refs': roles['b_identity_refs'], 'b_refs': [],
                'reason': 'Local direct-negative protocol fixture.'}})
            self.assertEqual(engine.state().usage()['requests'], before + 1)
            edge = next(iter(engine.context()['citation_edges'].values()))
            self.assertEqual(edge['target_status'], 'bound')
            self.assertEqual(edge['citation_relation'], 'cites_other')

    def test_other_target_negative_cannot_delete_positive_same_B(self):
        context = {'citation_edges': {
            'positive': {'contract_version': citation_contract.VERSION, 'status': 'final',
                         'candidate_id': 'B', 'citation_relation': 'cites_B', 'hypothesis_id': 'target1'},
            'negative': {'contract_version': citation_contract.VERSION, 'status': 'final',
                         'candidate_id': 'B', 'citation_relation': 'cites_other', 'hypothesis_id': 'target2'}}}
        self.assertEqual(citation_contract.reduce(context)['prediction'], ['B'])

    def test_contract_property_is_immutable_after_constructor(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            with self.assertRaises(AttributeError):
                engine.decision_contract = citation_contract.LEGACY

    def test_frozen_source_is_rechecked_without_legacy_selector_on_completion(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            frozen, roles = self.freeze(engine)
            self.finish(engine, frozen, roles, 'cites_B')
            reader = engine.store.raw_reader
            engine.store.raw_reader = lambda case: b'changed source' if case == 'B_A' else reader(case)
            with self.assertRaises(HarnessError):
                engine.harness._validate_stop(engine._state(), {'reason': 'failure'})

    def test_resume_contract_is_pinned_and_edges_rebuild_without_duplicate(self):
        with TemporaryDirectory() as directory:
            engine, tools = self.make(directory)
            frozen, roles = self.freeze(engine)
            self.finish(engine, frozen, roles, 'cites_B')
            before = deepcopy(engine.context()['citation_edges'])
            engine._runtime.invalidate()
            self.assertEqual(engine.context()['citation_edges'], before)
            self.assertEqual(citation_contract.reduce(engine.context())['prediction'], ['B_A'])
            helper = fixtures.PassageReviewTests()
            with self.assertRaises(HarnessError):
                helper.make_engine(directory, tools=tools)  # legacy constructor cannot resume new profile

    def test_received_A_regions_use_existing_read_and_preserve_pending_requests(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            prepared = engine.prepare(admit=False)
            regions = prepared['payload']['m6']['query_source_regions']
            region = next(row for row in regions if 'span_bytes' in row)
            engine.step({'action': 'read_query_citation_context', 'args': {'target_ref': region['target_ref']}})
            self.assertIsNotNone(engine.context()['passage_session'].get('extra_target'))
            self.assertTrue(any(row['role'] == 'a_refs'
                                for row in engine.context()['passage_session']['review_evidence']['read_requests']))

    def test_final_unresolved_is_not_reported_as_resolved_query(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            frozen, roles = self.freeze(engine, 'unbound', empty_identity=True)
            self.finish(engine, frozen, roles, 'unresolved')
            query = query_review.active(engine._events(), engine.context())
            self.assertIn('B_A', query_review.unresolved_candidates(query, engine.state()))
            self.assertGreaterEqual(query_review.progress(query, engine.state())['unresolved'], 1)

    def test_all_final_insufficient_decisions_allow_workflow_completion_and_keep_semantic_counts(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            frozen, roles = self.freeze(engine, 'unbound', empty_identity=True)
            self.finish(engine, frozen, roles, 'unresolved')
            fixtures.PassageReviewTests().survey_then_open(engine, 'B_B')
            frozen, roles = self.freeze(engine, 'unbound', empty_identity=True)
            self.finish(engine, frozen, roles, 'unresolved')
            before = deepcopy(engine.context()['candidate_conclusions'])
            engine.step(lambda p: fixtures.choose(p, 'conclude_search_query', reason='Every candidate has a final insufficient-evidence decision.'))
            query, = query_review.queries(engine._events(), engine.context()).values()
            self.assertEqual(query['conclusion']['outcome'], 'partially_resolved')
            self.assertTrue(query_review.workflow_complete(query))
            self.assertEqual(query_review.workflow_pending(query), [])
            self.assertIsNone(query_review.active(engine._events(), engine.context()))
            final = engine.harness._validate_stop(engine._state(), {'reason': 'complete'})
            self.assertEqual(final['stop_reason'], 'complete')
            self.assertTrue(final['workflow_complete'])
            self.assertEqual(final['semantic_review_status'], 'insufficient_evidence')
            self.assertEqual(final['unresolved_citation_decisions'], 2)
            self.assertEqual(final['pending_candidate_pair_count'], 0)
            self.assertEqual(final['unfinished_search_query_count'], 0)
            self.assertEqual(engine.context()['candidate_conclusions'], before)
            engine._runtime.invalidate()
            self.assertIsNone(query_review.active(engine._events(), engine.context()))
            self.assertEqual(engine.context()['candidate_conclusions'], before)

    def test_old_partial_query_conclusion_cannot_hide_pending_candidates(self):
        with TemporaryDirectory() as directory:
            engine, _ = self.make(directory)
            context = deepcopy(engine.context())
            query = query_review.active(engine._events(), context)
            context.setdefault('query_conclusions', {})[query['query_id']] = {
                'outcome':'partially_resolved', 'reason':'Archived early conclusion.',
                'unresolved_candidate_ids':list(query['candidate_ids']), 'remaining_source_need':''}
            original = deepcopy(context)
            restored = query_review.active(engine._events(), context)
            self.assertEqual(restored['query_id'], query['query_id'])
            self.assertEqual(restored['phase'], 'reviewing')
            self.assertEqual(query_review.workflow_pending(restored), query['candidate_ids'])
            self.assertEqual(context, original, 'Read projection must not rewrite an archived conclusion')
            before = len(engine._events())
            with self.assertRaisesRegex(HarnessError, 'pending candidate'):
                passage_review.execute(engine, None, engine.state(), context, restored,
                    {'action':'conclude_search_query','args':{'reason':'Hide the pending cases.'}}, {}, 'invalid')
            self.assertEqual(len(engine._events()), before)

    def test_actual_terminal_partial_keeps_all41_pairs_queued_without_rejudging188_final(self):
        directory=Path('pipeline_v2/reviews/cm4_clean_partial_20261201/inputs')
        if not (directory/'clean_tail302.json').exists():
            self.skipTest('Requires preserved terminal partial artifacts')
        rows=json.loads((directory/'clean_tail302.json').read_bytes())
        context=json.loads(base64.b64decode(rows[2][1]['bytes']))['cm_context']
        traces=[json.loads(line)for line in (directory/'clean_trace.jsonl').read_text(encoding='utf-8').splitlines()if line.strip()]
        guard=next(row for row in reversed(traces)if row['event']=='progress_guard_checkpoint')
        events=SimpleNamespace(runtime=SimpleNamespace(queries=guard['query_review']))
        original=deepcopy(context)
        queries=query_review.queries(events,context)
        self.assertEqual(sum(len(query_review.workflow_pending(row))for row in queries.values()),41)
        self.assertIsNotNone(query_review.active(events,context))
        self.assertEqual(citation_contract.reduce(context)['unresolved_citation_decisions'],188)
        self.assertEqual(context,original)
        self.assertTrue(all(row['phase']=='reviewing'for row in queries.values()if query_review.workflow_pending(row)))

    def test_empty_role_schema_has_no_empty_enum_for_structured_decoder(self):
        fields = citation_contract.final_fields(['a'], [], [])
        self.assertNotIn('enum', fields['identity_refs']['items'])
        schema = {'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False}
        self.assertTrue(Draft202012Validator(schema).is_valid({
            'citation_relation': 'unresolved', 'a_refs': ['a'], 'identity_refs': [], 'b_refs': [],
            'reason': 'Insufficient source identity evidence.'}))


if __name__ == '__main__':
    unittest.main()
