from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_need_diagnostic import core
from pipeline_v2.experiments.cm4_need_diagnostic.retrieval import query_inventory


class Owners(dict):
    def put(self, key, value, skip_if_exists=False):
        if key in self:
            return False
        self[key] = value
        return True


class EffectTests(unittest.TestCase):
    def setUp(self):
        self.plan = {'run_id': 'needdiag-fixture', 'effects': [1],
                     'execution': {'configuration': {'target': {'function_ids': {'controller': 'fu-test'}}}}}
        self.owners = Owners()
        self.spawn_count = 0

    def method(self, role, kind):
        def spawn(*args):
            self.spawn_count += 1
            return SimpleNamespace(object_id='fc-test')
        return SimpleNamespace(object_id='fu-test', spawn=spawn)

    def call(self, directory, **changes):
        kwargs = {'validator': lambda raw: None, 'owners': self.owners, 'method_factory': self.method,
                  'resolve': lambda ident: ident, 'wait': lambda call, telemetry: {'answer': 42}}
        kwargs.update(changes)
        return core.effect(self.plan, directory, 'probe', 'controller', 'generate', ['prompt'], **kwargs)

    def test_completed_effect_is_reused_without_new_spawn(self):
        with TemporaryDirectory() as tmp:
            self.call(tmp)
            self.call(tmp)
            self.assertEqual(self.spawn_count, 1)

    def test_unknown_spawn_never_resends(self):
        def broken(role, kind):
            def spawn(*args):
                self.spawn_count += 1
                raise ConnectionError('lost call id')
            return SimpleNamespace(object_id='fu-test', spawn=spawn)
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ConnectionError):
                self.call(tmp, method_factory=broken)
            with self.assertRaisesRegex(ValueError, 'never resend'):
                self.call(tmp)
            self.assertEqual(self.spawn_count, 1)
            self.assertTrue((Path(tmp) / 'effects/probe/spawn-error.json').exists())

    def test_collection_loss_uses_same_saved_call(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ConnectionError):
                self.call(tmp, wait=lambda *args: (_ for _ in ()).throw(ConnectionError()))
            self.call(tmp, collect_only=True)
            self.assertEqual(self.spawn_count, 1)
            self.assertTrue((Path(tmp) / 'effects/probe/collection-error-0001.json').exists())

    def test_invalid_raw_is_terminal_and_preserved(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                self.call(tmp, validator=lambda raw: (_ for _ in ()).throw(ValueError('bad response')))
            with self.assertRaisesRegex(ValueError, 'no automatic retry'):
                self.call(tmp)
            self.assertEqual(self.spawn_count, 1)
            self.assertTrue((Path(tmp) / 'effects/probe/raw.json').exists())

    def test_collect_does_not_admit_new_effect(self):
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'cannot start'):
                self.call(tmp, collect_only=True)
            self.assertEqual(self.spawn_count, 0)

    def test_remote_fence_and_receipt_tampering_fail_closed(self):
        with TemporaryDirectory() as tmp:
            self.call(tmp)
            key = core.FENCE + self.plan['run_id'] + ':effect:probe'
            self.owners[key]['args'] = ['changed']
            with self.assertRaises(ValueError):
                self.call(tmp)
            self.assertEqual(self.spawn_count, 1)

    def test_saved_raw_and_receipt_call_tampering_fail_closed(self):
        import json
        for name in ('raw', 'receipt'):
            with self.subTest(name=name), TemporaryDirectory() as tmp:
                self.owners = Owners()
                self.call(tmp)
                path = Path(tmp) / 'effects/probe' / (name + '.json')
                value = core.read_json(path)
                if name == 'raw':
                    value['answer'] = 13
                else:
                    value['call_id'] = 'fc-foreign'
                path.write_text(json.dumps(value), encoding='utf-8')
                before = self.spawn_count
                with self.assertRaisesRegex(ValueError, 'receipt binding'):
                    self.call(tmp)
                self.assertEqual(self.spawn_count, before)


class PacketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packets = core.read_json(core.ROOT / 'pipeline_v2/reviews/cm4_need_diagnostic_20261205/packets.json')

    def test_frozen_packets_source_provenance_and_scope(self):
        self.assertEqual(len(core.validate_packets(self.packets, core.ROOT)), 4)

    def test_evaluator_annotations_never_enter_prompts(self):
        packets = deepcopy(self.packets)
        for packet in packets:
            packet['target_case_ids'] = ['987654.txt']
            packet['reference']['notes'] = 'PRIVATE_EVALUATOR_NOTES'
            packet['reference']['search_queries'] = ['PRIVATE_ORACLE_QUERY']
            for arm in ('N', 'C', 'S', 'U'):
                prompt = core.prompt_for(packet, arm, core.ROOT)
                for forbidden in ('987654.txt', 'PRIVATE_EVALUATOR_NOTES', 'PRIVATE_ORACLE_QUERY', 'target_case_ids'):
                    self.assertNotIn(forbidden, prompt)

    def test_reference_binding_uses_actual_source_composer(self):
        for packet in self.packets:
            result = {'decision': 'search_needed', 'proposition_ref': packet['reference']['proposition_ref'],
                      'supports': packet['reference']['supports'], 'retrieval_query': 'A source-grounded query.'}
            bound = core.bind_selection(packet, result, 'S', core.ROOT, check_budget=False)
            self.assertEqual(bound['source_query_sha256'], core.sha256(bound['source_query'].encode()).hexdigest())
            raw = (core.ROOT / packet['source_path']).read_bytes()
            choices = {c['id']: c for c in packet['expanded_choices']}
            primary = core.slice_text(raw, choices[result['proposition_ref']]['span_bytes'])
            additional = [core.slice_text(raw, choices[s['ref']]['span_bytes']) for s in result['supports']]
            expected = '\n'.join([primary, *dict.fromkeys(text for text in additional if text not in primary)])
            self.assertEqual(bound['source_query'], expected)
            if packet['reference']['supports']:
                result['supports'] = []
                with self.assertRaisesRegex(ValueError, 'frozen S'):
                    core.bind_selection(packet, result, 'S', core.ROOT, check_budget=False)

    def test_choice_outside_visibility_rejected(self):
        packets = deepcopy(self.packets)
        packets[0]['original_spans'] = [[1, 2]]
        with self.assertRaisesRegex(ValueError, 'outside visible'):
            core.validate_packets(packets, core.ROOT)

    def test_wrong_hash_and_audit_pin_rejected(self):
        for field in ('source_sha256', 'audit_sha256'):
            packets = deepcopy(self.packets)
            if field == 'source_sha256':
                packets[0][field] = '0' * 64
            else:
                packets[0]['provenance'][field] = '0' * 64
            with self.assertRaises(ValueError):
                core.validate_packets(packets, core.ROOT)

    def test_focal_scope_rejects_stale_context_as_proposition(self):
        packet = self.packets[0]
        scope = packet['task_scope']['span_bytes']
        outside = next(c for c in packet['expanded_choices'] if not scope[0] <= c['span_bytes'][0] < c['span_bytes'][1] <= scope[1])
        result = {'decision': 'search_needed', 'proposition_ref': outside['id'], 'supports': [], 'retrieval_query': 'query'}
        with self.assertRaisesRegex(ValueError, 'outside focal'):
            core.bind_selection(packet, result, 'C', core.ROOT, check_budget=False)

    def test_null_context_controls_have_identical_prompt_and_schema(self):
        for packet in self.packets:
            if packet['original_spans'] == packet['expanded_spans'] and packet['original_choices'] == packet['expanded_choices']:
                self.assertEqual(core.prompt_for(packet, 'N', core.ROOT), core.prompt_for(packet, 'C', core.ROOT))
                self.assertEqual(core.schema_for(packet, 'N'), core.schema_for(packet, 'C'))

    def test_inventory_deduplicates_source_and_written_query(self):
        plan = {'packets': [], 'max_embedding_calls': 56}
        report = {'plan_sha256': core.fingerprint(plan), 'rows': [{'status': 'success', 'id': 'x', 'packet_id': 'p',
                    'binding': {'decision': 'search_needed', 'query_case_id': '053591.txt',
                                'source_query': 'same text', 'retrieval_query': 'same text'}}]}
        rows = query_inventory(plan, report)
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]['origins']), 2)


class ReportTests(unittest.TestCase):
    def test_malformed_raw_null_list_keeps_invalid_receipt_and_unknown_usage(self):
        meta = {'id': 'p-N-1', 'packet_id': 'p', 'arm': 'N', 'repeat': 1}
        probe = {'id': meta['id'], 'rendered_prompt': 'prompt', 'schema': {'type': 'object'}, 'max_output_tokens': 10}
        plan = {'run_id': 'needdiag-malformed', 'effects': [meta], 'packets': [], 'max_embedding_calls': 56,
                'execution': {'probes': [probe], 'configuration': {'target': {'function_ids': {'controller': 'fu-test'}}}}}
        for raw in (None, ['invalid raw object']):
            with self.subTest(raw=raw), TemporaryDirectory() as tmp:
                owners = Owners()
                method = SimpleNamespace(object_id='fu-test', spawn=lambda *args: SimpleNamespace(object_id='fc-test'))
                with self.assertRaises(ValueError):
                    core.effect(plan, tmp, meta['id'], 'controller', 'generate', ['prompt', probe['schema'], 10],
                                lambda value: (_ for _ in ()).throw(ValueError('invalid transport raw')),
                                owners, lambda *args: method, lambda x: x, lambda *args: raw)
                with patch.object(core, 'validate_plan', lambda *args: plan):
                    result = core.report(plan, tmp)
                self.assertEqual(result['rows'][0]['status'], 'invalid')
                self.assertEqual(result['unknown_usage_calls'], 1)
                self.assertEqual(core.read_json(Path(tmp) / 'effects' / meta['id'] / 'raw.json'), raw)

    def test_embedding_usage_unknowns_and_invalid_negative_counters(self):
        meta = {'id': 'p-N-1', 'packet_id': 'p', 'arm': 'N', 'repeat': 1}
        probe = {'id': meta['id'], 'rendered_prompt': 'prompt', 'schema': {'type': 'object'}, 'max_output_tokens': 10}
        plan = {'run_id': 'needdiag-reportfixture', 'effects': [meta], 'packets': [], 'max_embedding_calls': 56,
                'execution': {'probes': [probe], 'configuration': {'target': {'function_ids': {
                    'controller': 'fu-controller', 'embedding': 'fu-embedding'}}}}}
        owners = Owners()
        count = [0]
        def methods(role, kind):
            def spawn(*args):
                count[0] += 1
                return SimpleNamespace(object_id=f'fc-{count[0]}')
            return SimpleNamespace(object_id='fu-' + role, spawn=spawn)
        with TemporaryDirectory() as tmp:
            directory = Path(tmp)
            # Invalid paid controller output still contributes known finite usage.
            with self.assertRaises(ValueError):
                core.effect(plan, directory, meta['id'], 'controller', 'generate', ['prompt', probe['schema'], 10],
                            lambda raw: (_ for _ in ()).throw(ValueError()), owners, methods, lambda x: x,
                            lambda call, telemetry: {'input_tokens': -4, 'output_tokens': 3, 'latency_seconds': -1})
            texts = ['known embedding', 'unknown embedding']
            inventory = [{'query_sha256': core.sha256(t.encode()).hexdigest(), 'text': t, 'origins': []} for t in texts]
            core.write_once(directory / 'retrieval-inventory.json', {'plan_sha256': core.fingerprint(plan), 'inventory': inventory})
            for index, row in enumerate(inventory):
                ident = 'emb-' + row['query_sha256'][:32]
                def wait(call, telemetry, index=index):
                    if index:
                        raise ConnectionError('collection uncertain')
                    return {'input_tokens': 12, 'remote_elapsed_seconds': 2.5}
                try:
                    core.effect(plan, directory, ident, 'embedding', 'generate', [[row['text']], 'query'],
                                lambda raw: None, owners, methods, lambda x: x, wait)
                except ConnectionError:
                    pass
            with patch.object(core, 'validate_plan', lambda *args: plan):
                result = core.report(plan, directory)
            self.assertEqual(result['controller_admissions'], 1)
            self.assertEqual(result['known_input_tokens'], 0)
            self.assertEqual(result['known_output_tokens'], 3)
            self.assertEqual(result['known_provider_seconds'], 0)
            self.assertEqual(result['unknown_usage_calls'], 1)
            usage = result['embedding_usage']
            self.assertEqual(usage['admissions'], 2)
            self.assertEqual(usage['known_input_tokens'], 12)
            self.assertEqual(usage['known_provider_seconds'], 2.5)
            self.assertEqual(usage['unknown_calls'], 1)
            self.assertEqual(usage['unknown_usage_calls'], 1)
            self.assertIsNone(usage['money_cost'])


if __name__ == '__main__':
    unittest.main()
