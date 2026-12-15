"""Differential offline checks for the narrow budget view and durable resume."""
from copy import deepcopy
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import controller_budget as boundary
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import StateView
from pipeline_v2.experiments.context_manager_v2.tests import test_engine as fixtures


class LegacyView:
    def __init__(self, view):
        self.view = view

    def __getattr__(self, name):
        return getattr(self.view, name)


def fixture():
    usage = dict(requests=1, actions=1, charged_input_tokens=10, charged_output_tokens=2)
    state = SimpleNamespace(usage=lambda: usage, in_flight=None, active_action=None,
                            last_receipt=None, requests={'request-1': dict(admitted_input_tokens=10,
                            output_token_cap=2, payload={'nested': [1, 2]})},
                            receipts={'request-1': dict(input_tokens=10, output_tokens=2)})
    runtime = SimpleNamespace(generation=1, valid=True, state=state)
    budget = SimpleNamespace(max_payload_tokens=10, max_output_tokens=2,
                             max_requests=2, max_actions=2, max_input_tokens=20, max_total_tokens=24)
    return runtime, usage, budget


def outcome(state, budget, **kwargs):
    try:
        return ('result', boundary._usage_reason(state, budget, **kwargs))
    except Exception as exc:
        return ('exception', type(exc), str(exc))


class ReviewBudgetViewTests(unittest.TestCase):
    def test_differential_boundaries_and_error_precedence(self):
        mutations = [lambda r,u,b: None]
        for name in ('in_flight', 'active_action'):
            mutations.append(lambda r,u,b,n=name: setattr(r.state, n, True))
        for name in ('unknown_receipts', 'unknown_input_token_requests',
                     'unknown_output_token_requests', 'unknown_provider_latency_requests',
                     'unresolved_unknown_receipts'):
            mutations.append(lambda r,u,b,n=name: u.update({n: 1}))
        for name, value in [('charged_input_tokens', 21), ('charged_output_tokens', 15),
                            ('requests', 2), ('actions', 2)]:
            mutations.append(lambda r,u,b,n=name,v=value: u.update({n:v}))
        for name, value in [('input_tokens',11), ('output_tokens',3), ('input_tokens',None),
                            ('input_tokens','invalid')]:
            mutations.append(lambda r,u,b,n=name,v=value: r.state.receipts['request-1'].update({n:v}))
        mutations.extend([
            lambda r,u,b: r.state.requests.clear(),
            lambda r,u,b: r.state.requests['request-1'].pop('admitted_input_tokens'),
            lambda r,u,b: r.state.requests['request-1'].pop('output_token_cap'),
            lambda r,u,b: r.state.receipts.update({'missing-request': {}}),
            lambda r,u,b: r.state.receipts.update({'later': None}),
            lambda r,u,b: setattr(b, 'max_input_tokens', None),
            lambda r,u,b: setattr(b, 'max_total_tokens', None),
        ])
        for index, mutate in enumerate(mutations):
            for provider in (False, True):
                for kwargs in ({}, {'action':True}, {'next_input':10,'next_output':2},
                               {'next_input':11,'next_output':2}, {'next_input':10,'next_output':3},
                               {'next_input':True,'next_output':0}, {'next_input':0,'next_output':-1}):
                    with self.subTest(index=index, provider=provider, kwargs=kwargs):
                        runtime, usage, budget = fixture()
                        mutate(runtime, usage, budget)
                        view = StateView(runtime)
                        self.assertEqual(outcome(view,budget,provider_usage=provider,**kwargs),
                                         outcome(LegacyView(view),budget,provider_usage=provider,**kwargs))

    def test_invalid_receipt_precedes_unknown_usage(self):
        from pipeline_v2.agent_harness.contracts import WorkflowPaused
        runtime, usage, budget = fixture()
        usage['unknown_receipts'] = 1
        with patch('pipeline_v2.experiments.context_manager_v2.grammar_compat.invalid_request_receipt', return_value=True):
            for state in (StateView(runtime), LegacyView(StateView(runtime))):
                with self.assertRaises(WorkflowPaused):
                    boundary._usage_reason(state,budget,provider_usage=True)
                self.assertEqual(boundary._usage_reason(state,budget),'controller_usage_unknown')

    def test_short_circuit_missing_fields_and_later_request(self):
        for provider in (False, True):
            runtime, _, budget = fixture()
            runtime.state.receipts['request-1']['input_tokens'] = 11
            runtime.state.requests['request-1'].pop('output_token_cap')
            runtime.state.receipts['missing'] = {}
            self.assertEqual(boundary._usage_reason(StateView(runtime),budget,provider_usage=provider),
                             'controller_admission_overage')
        runtime, _, budget = fixture()
        runtime.state.requests['request-1'].pop('admitted_input_tokens')
        self.assertIsNone(boundary._usage_reason(StateView(runtime),budget,provider_usage=True))

    def test_failed_retry_history_survives_replay_and_still_counts(self):
        from pipeline_v2.agent_harness.ledger import RunState
        events = []
        for request_id, retry_of, status in [('failed-request',None,'error'),
                                             ('retry-request','failed-request','success')]:
            events.extend([
                dict(kind='request_admitted',request_id=request_id,retry_of=retry_of,
                     admitted_input_tokens=10,output_token_cap=2,payload='fixture',
                     consumed_refs=[],remaining_excerpts=[],excerpts=[],current_payload_source_refs=[]),
                dict(kind='request_result',request_id=request_id,status=status,received_response=True,
                     input_tokens=10,output_tokens=2,transport_elapsed_ms=3,provider_latency_ms=2),
            ])
        continuous = RunState()
        for event in events: continuous.apply(deepcopy(event))
        replayed = RunState(deepcopy(events))
        self.assertEqual(continuous.usage(),replayed.usage())
        self.assertEqual(replayed.usage()['requests'],2)
        self.assertEqual(replayed.usage()['retries'],1)
        self.assertEqual(replayed.usage()['charged_input_tokens'],20)
        self.assertEqual(replayed.usage()['charged_output_tokens'],4)
        _, _, budget = fixture()
        budget.max_total_tokens = 30
        for state in (continuous,replayed):
            runtime = SimpleNamespace(generation=1,valid=True,state=state)
            view = StateView(runtime)
            for provider in (False,True):
                for projected in (view,LegacyView(view),state):
                    self.assertEqual(boundary._usage_reason(projected,budget,next_input=0,
                                     next_output=0,provider_usage=provider),'controller_request_cap')
            # Historical failed receipts remain part of the overage check.
            state.receipts['failed-request']['input_tokens'] = 11
            for provider in (False,True):
                for projected in (view,LegacyView(view),state):
                    self.assertEqual(boundary._usage_reason(projected,budget,provider_usage=provider),
                                     'controller_admission_overage')

    def test_detachment_generation_and_invalidation(self):
        runtime, _, _ = fixture()
        view = StateView(runtime)
        runtime.state.requests['request-1']['output_token_cap'] = [2]
        detached = view.request_budget_limits('request-1')
        detached['output_token_cap'].append(3)
        self.assertEqual(runtime.state.requests['request-1']['output_token_cap'],[2])
        self.assertEqual(set(detached), {'admitted_input_tokens','output_token_cap'})
        bound = view.request_budget_limits
        runtime.generation += 1
        with self.assertRaises(HarnessError): bound('request-1')
        fresh = StateView(runtime)
        runtime.valid = False
        with self.assertRaises(HarnessError): fresh.request_budget_limits('request-1')

    def test_budget_path_never_copies_payload(self):
        class NoCopy:
            def __deepcopy__(self, memo):
                raise AssertionError('payload copy')
        runtime, _, budget = fixture()
        runtime.state.requests['request-1']['payload'] = NoCopy()
        self.assertIsNone(boundary._usage_reason(StateView(runtime),budget))
        with self.assertRaisesRegex(AssertionError,'payload copy'):
            boundary._usage_reason(LegacyView(StateView(runtime)),budget)

    def test_isolated_engine_resume_matches_legacy(self):
        def run(directory):
            fixture_engine = fixtures.EngineTests()
            engine, _ = fixture_engine.make(directory)
            boundary.install_controller_budget(engine, provider_usage=True)
            old = engine.state()
            prepared = engine.prepare()
            with self.assertRaises(HarnessError): old.request_budget_limits(prepared['request_id'])
            identity = (prepared['request_id'],fingerprint(prepared['payload']),
                        fingerprint(prepared['manifest']['schema']))
            engine.reply(prepared['request_id'],fixture_engine.action(prepared,'search_cases_by_issue'),
                         telemetry=SimpleNamespace(input_tokens=1,output_tokens=1,latency_ms=1))
            engine.execute_pending()
            def stable_usage():
                return {key:value for key,value in engine.state().usage().items()
                        if key not in ('observed_transport_elapsed_ms', 'observed_tool_elapsed_ms')}
            before = (stable_usage(),
                      len(engine.state().requests), deepcopy(engine.context()))
            # Reopen isolated durable ledger, preserving all historical usage.
            reopened, _ = fixture_engine.make(directory)
            self.assertEqual(reopened.state().usage(), engine.state().usage())
            self.assertEqual(reopened._runtime.prefix_sha256, engine._runtime.prefix_sha256)
            boundary.install_controller_budget(reopened, provider_usage=True)
            following = reopened.prepare()
            return (identity, before, {key:value for key,value in reopened.state().usage().items()
                    if key not in ('observed_transport_elapsed_ms', 'observed_tool_elapsed_ms')}, reopened.context(),
                    following['request_id'], fingerprint(following['payload']),
                    fingerprint(following['manifest']['schema']))
        with TemporaryDirectory() as first, TemporaryDirectory() as second:
            new = run(first)
            with patch.object(boundary,'StateView',type('UnmatchedState',(),{})):
                old = run(second)
            self.assertEqual(new,old)


if __name__ == '__main__':
    unittest.main()
