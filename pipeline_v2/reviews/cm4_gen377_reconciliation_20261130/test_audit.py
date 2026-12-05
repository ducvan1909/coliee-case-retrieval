"""Offline final-request validation and negative binding checks; no dispatch."""
from copy import deepcopy
import json
from unittest import TestCase, main
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest
from . import audit as module


class LastRawChecks(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events = Ledger(module.WORK/'native/session').read()
        cls.state = RunState(cls.events)
        cls.spec = read_json(module.WORK/'cloud-spec.json')
        cls.raw = read_json(module.EVIDENCE/'gpu/provider-result.json')

    def test_actual_bound_raw_passes_without_mutating_terminal_ledger(self):
        path = module.WORK/'native/session/events.sqlite3'
        before = digest(path)
        proof = module.last_raw_binding(self.events, self.state, self.spec)
        self.assertEqual(proof['candidate_id'], '023642.txt')
        self.assertEqual(proof['hypothetical_validated_decision']['decision'], 'not_select')
        self.assertEqual(proof['hypothetical_validated_decision']['citation_relation'], 'unresolved')
        self.assertFalse(proof['action_executed_in_ledger'])
        self.assertEqual(proof['manifest_vs_durable_context_differences'], ['pair_progress'])
        self.assertEqual(digest(path), before)
        self.assertEqual(self.state.final['stop_detail'], 'transport_unknown')

    def test_duplicate_role_refs_rejected_even_if_json_and_provider_envelope_valid(self):
        raw = deepcopy(self.raw)
        action = json.loads(raw['text'])
        action['args']['b_refs'] = [action['args']['b_refs'][0]]*2
        raw['text'] = json.dumps(action)
        original = module.read_json
        def altered(path):
            return raw if path == module.EVIDENCE/'gpu/provider-result.json' else original(path)
        with patch.object(module, 'read_json', side_effect=altered):
            with self.assertRaises(AssertionError):
                module.last_raw_binding(self.events, self.state, self.spec)

    def test_foreign_role_ref_rejected_by_admitted_schema(self):
        raw = deepcopy(self.raw)
        action = json.loads(raw['text'])
        action['args']['a_refs'] = ['r-not-in-admitted-schema']
        raw['text'] = json.dumps(action)
        original = module.read_json
        def altered(path):
            return raw if path == module.EVIDENCE/'gpu/provider-result.json' else original(path)
        from jsonschema import ValidationError
        with patch.object(module, 'read_json', side_effect=altered):
            with self.assertRaises(ValidationError):
                module.last_raw_binding(self.events, self.state, self.spec)


if __name__ == '__main__':
    main()
