"""Independent local acceptance boundaries; mechanical fixtures never call providers."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import Budget, HarnessError
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.experiments.cm4_citation_p3 import continuation
from pipeline_v2.experiments.cm4_citation_p3.controller_budget import _usage_reason
from pipeline_v2.experiments.cm4_citation_p3.execution import _known_cost_floor
from pipeline_v2.experiments.cm4_citation_p3.provider_budget import BudgetedReranker
from pipeline_v2.m6_hybrid import EmbeddingJournal, EmbeddingBudget, EmbeddingBudgetExceeded

ROOT = Path(__file__).resolve().parents[4]


class BudgetContinuationAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = json.loads(next((ROOT / 'cache/c3c2/jobs').glob('*/spec.json')).read_bytes())
        cls.events = continuation.read_events(Path(cls.spec['job_dir']) / 'session/events.sqlite3')
        cls.state = RunState(cls.events)

    def test_actual_checkpoint_is_complete_action_prefix_and_budget_stop(self):
        self.assertEqual(len(self.events), 508)
        self.assertEqual([(e['seq'], e['kind']) for e in self.events[-4:]],
                         [(505, 'request_result'), (506, 'action_started'), (507, 'action_result'), (508, 'run_stopped')])
        self.assertEqual(self.state.last_receipt['status'], 'success')
        self.assertEqual((self.state.final['stop_reason'], self.state.final['stop_detail']),
                         ('budget', 'controller_request_cap'))
        self.assertEqual(self.state.final['citation_decisions'], 31)
        self.assertEqual(self.state.final['source_survey']['coverage']['assessed_bytes'], 21403)
        self.assertEqual(self.state.final['source_survey']['coverage']['source_hash'],
                         '08c6f76c2686603667857d7519c2291dde5571f74455b0f33c5e841360fc136b')
        self.assertEqual(len(self.state.final['approved_source_need_ids']), 25)
        self.assertFalse(self.state.in_flight or self.state.pending_action or self.state.active_action)

    def test_actual_controller_combined_caps_and_unknown_do_not_reset(self):
        state = RunState(self.events[:-1])
        budget = Budget(max_requests=1329, max_actions=1324, max_input_tokens=10827749,
                        max_payload_tokens=8500, max_output_tokens=1024,
                        max_total_tokens=12076464, max_retries=0)
        self.assertIsNone(_usage_reason(state, budget, next_input=8500, next_output=1024))
        self.assertEqual(_usage_reason(state, budget, next_input=8501, next_output=1024), 'controller_payload_cap')
        self.assertEqual(_usage_reason(state, budget, next_input=8500, next_output=1025), 'controller_output_cap')
        state.last_receipt['input_tokens'] = None
        self.assertEqual(_usage_reason(state, budget, next_input=1, next_output=1), 'controller_usage_unknown')

    def test_actual_inherited_delta_is_zero_and_new_unknown_stays_unknown(self):
        result = json.loads(next((ROOT / 'cache/c3c2/jobs').glob('*/attempts/*/native_result.json')).read_bytes())
        components, cost = continuation.inherited_native_result(result)
        spec = {'continuation': {'inherited_count': 129, 'inherited_components': components, 'inherited_cost': cost}}
        value = continuation.delta_result(spec, {'components': deepcopy(components), 'cost': deepcopy(cost)})
        self.assertEqual(value['cost'], {'input_tokens': 0, 'output_tokens': 0, 'latency_ms': 0})
        self.assertEqual(_known_cost_floor(value), {'input_tokens': 0, 'output_tokens': 0, 'latency_ms': 0})
        fresh = deepcopy(components)
        fresh['controller']['requests'] += 1
        fresh['controller']['reported_input_tokens'] += 123
        value = continuation.delta_result(spec, {'components': fresh,
            'cost': {'input_tokens': cost['input_tokens'] + 123, 'output_tokens': None, 'latency_ms': None}})
        self.assertEqual(value['components']['controller']['requests'], 1)
        self.assertIsNone(value['cost']['output_tokens'])
        self.assertEqual(value['cost']['input_tokens'], 123)

    def test_real_embedding_reservations_allow_32_new_not_36_new(self):
        with TemporaryDirectory() as temp:
            journal = EmbeddingJournal(temp, temp, EmbeddingBudget(max_requests=36, max_input_tokens=262483))
            for index, tokens in enumerate((97, 80, 80, 82)):
                journal.append('embedding_admitted', operation=str(index), m3_request_id=str(index),
                               m3_ledger='unused', reserved_input_tokens=tokens)
            for index in range(32):
                journal.start_operation(f'{index:064x}', 'mechanical boundary fixture', '065831.txt', 1)
                journal.reserve(f'mechanical-{index}', 8192)
            self.assertEqual(journal.remaining(), {'requests': 0, 'input_tokens': 0})
            journal.start_operation(f'{99:064x}', 'mechanical boundary fixture', '065831.txt', 1)
            with self.assertRaises(EmbeddingBudgetExceeded): journal.reserve('must-not-submit', 1)

    def test_real_rerank_reservations_allow_32_new_not_36_new(self):
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            for index, tokens in enumerate((557056, 516096, 516096, 516096)):
                folder = directory / f'inherited-{index}'; folder.mkdir()
                (folder / 'budget_reservation.json').write_text(json.dumps({'request_id': folder.name,
                    'reserved_input_tokens': tokens}), encoding='utf-8')
            class MechanicalBase:
                function_id = 'offline-only'; calls = 0
                def __init__(self): self.directory = directory
                def __call__(self, query, documents): self.calls += 1; return [0.] * len(documents)
            base = MechanicalBase()
            wrapped = BudgetedReranker(base, {'max_requests': 36, 'max_reserved_tokens': 80748544}, allow_provider=True)
            for index in range(32): wrapped(f'mechanical-{index}', ['mechanical'] * 300)
            self.assertEqual(base.calls, 32)
            with self.assertRaises(HarnessError): wrapped('must-not-submit', ['mechanical'])
            self.assertEqual(base.calls, 32)


if __name__ == '__main__': unittest.main()
