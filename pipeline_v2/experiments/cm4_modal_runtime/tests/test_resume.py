"""Real 870-event parent plus explicitly SYNTHETIC four-turn smoke suffix.

The genuine cloud887 DB/raw captures are not present locally. These tests prove
the migration mechanics and rejection paths, not that genuine checkpoint20 passed.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime import resume, continuation
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest

ROOT = Path(__file__).resolve().parents[4]


def sealed(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(value, ensure_ascii=True, sort_keys=True,
                               separators=(',', ':'), allow_nan=False).encode('ascii'))
    write_once(path.with_name(path.name+'.sha256.json'), {'sha256': digest(path)})


class SourceSettingsGuardTests(unittest.TestCase):
    def test_changed_settings_unknown_block_or_campaign_rejected_before_source_ledger_read(self):
        with TemporaryDirectory(dir=ROOT/'cache') as temporary:
            root = Path(temporary)
            manifest = {'parent_spec': 'parent.json', 'remaining_budgets': {
                'embedding': {'max_requests': 23, 'max_input_tokens': 261360}},
                'blocked_queries': [{'query_sha256': 'blocked'}], 'campaign': {'unknowns': 2}}
            parent = {'query_id': 'A.txt', 'options': {}, 'model_pin': {}, 'expected_snapshot': {},
                'expected_sources': {}, 'expected_structured_outputs_policy': {},
                'settings': {'adaptive_config': {'read_limit': 2}, 'embedding_budget': {}}}
            write_once(root/'parent.json', parent)
            descriptor = {'controller_baseline': {'requests': 220},
                          'cumulative_controller_budget': {'max_requests': 1329}}
            spec = {**deepcopy(parent), 'version': continuation.VERSION,
                'manifest_sha256': 'a'*64, 'fresh_case_restart': False,
                'inherited_parent_state': True, 'allow_provider_execution': True,
                'continuation': descriptor, 'controller_budget': descriptor['cumulative_controller_budget'],
                'blocked_queries': manifest['blocked_queries'], 'campaign': manifest['campaign'],
                'old_cache_live_consumer_enabled': True}
            spec['settings']['embedding_budget'] = manifest['remaining_budgets']['embedding']
            contract = {'version': resume.SOURCE_VERSION, 'source_generation': 20, 'source_event_count': 887,
                'source_usage': {'requests': 224, 'actions': 219}, 'source_manifest_sha256': 'a'*64,
                'source_bundle_id': 'a'*24, 'source_controller_baseline': descriptor['controller_baseline'],
                'source_controller_budget': descriptor['cumulative_controller_budget'],
                'source_campaign_prior': manifest['campaign']}
            work = root/'source'
            work.mkdir()
            for field, value in (('settings', {'adaptive_config': {'read_limit': 999}}),
                                 ('blocked_queries', []), ('campaign', {'unknowns': 0})):
                altered = {**deepcopy(spec), field: value}
                (work/'cloud-spec.json').write_bytes(resume._encoded(altered))
                with self.subTest(field=field), patch.object(continuation, 'describe', return_value=descriptor):
                    with self.assertRaisesRegex(ValueError, 'Source settings, unknown block or campaign'):
                        resume.inspect_restored(root, work, manifest, contract)


class ResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest_path = ROOT/'cache/cm4-modal-overlay-20261129-mountfix/manifest.json'
        if not cls.manifest_path.exists():
            raise unittest.SkipTest('Original immutable source artifacts unavailable')
        cls.manifest = read_json(cls.manifest_path)
        cls.descriptor = continuation.describe(ROOT, cls.manifest)
        cls.parent = Ledger((ROOT/cls.descriptor['parent_events_path']).parent).read()
        cls.temp = TemporaryDirectory(dir=ROOT/'cache')
        cls.home = Path(cls.temp.name)
        cls.work = cls.home/'source-work'
        cls.ledger = Ledger(cls.work/'native/session')
        for event in cls.parent:
            with cls.ledger.writer() as db:
                Ledger.append(db, **{k: v for k, v in event.items() if k != 'seq'})
        # Keep exactly the parent timestamps/fields, not Ledger.append's new time.
        context = deepcopy(next(e['cm_context'] for e in reversed(cls.parent) if 'cm_context' in e))
        context.setdefault('external_execution_blocks', []).append(deepcopy(cls.descriptor['block']))
        context.update(stage='error', revision=context.get('revision', 0)+1)
        with cls.ledger.writer() as db:
            Ledger.append(db, 'action_result', action_id=cls.descriptor['block']['action_id'], status='unknown',
                result=None, final=None, reason='external_unknown_embedding_no_resend', local_elapsed_ms=None,
                reload_refs=[], assessments=[], pending_assessments=[], invalidated_assessments=[],
                cm_context=context, external_import=True,
                continuation_descriptor_sha256=resume._hash(cls.descriptor))
        parent_spec = read_json(ROOT/cls.manifest['parent_spec'])
        cls.source_spec = {key: deepcopy(parent_spec[key]) for key in
            ('query_id', 'settings', 'options', 'model_pin', 'expected_snapshot', 'expected_sources',
             'expected_structured_outputs_policy')}
        cls.source_spec.update(version='cm4-cloud-continuation-v1',
            manifest_sha256='188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a',
            fresh_case_restart=False, inherited_parent_state=True, allow_provider_execution=True,
            continuation=cls.descriptor, controller_budget=cls.descriptor['cumulative_controller_budget'],
            embedding_budget=cls.manifest['remaining_budgets']['embedding'],
            reranker_budget=cls.manifest['remaining_budgets']['reranker'], old_cache_live_consumer_enabled=True,
            blocked_queries=cls.manifest['blocked_queries'], campaign=cls.manifest['campaign'],
            code=cls.manifest['code'], data_root='/archived/root', workdir='/archived/work', job_dir='/archived/work/native')
        cls.source_spec['settings']['embedding_budget'] = deepcopy(cls.source_spec['embedding_budget'])
        write_once(cls.work/'cloud-spec.json', cls.source_spec)
        limits = {key: {**deepcopy(cls.manifest['remaining_budgets'][key]),
                       'max_logical_items': cls.manifest['remaining_budgets'][key]['max_requests']}
                  for key in ('embedding', 'reranker')}
        write_once(cls.work/'helper-allowance.json', limits)
        # Add one explicitly synthetic unresolved edge, retaining the69 originals.
        edge = deepcopy(next(row for row in context['citation_edges'].values()
                             if row['citation_relation'] == 'unresolved'))
        edge['synthetic_test_only'] = True
        context['citation_edges']['synthetic-smoke-edge'] = edge
        cls.requests = []
        for index, (tokens_in, tokens_out) in enumerate(zip((4167, 1937, 6889, 2000), (42, 37, 153, 37)), 1):
            request_id = sha256(('synthetic-smoke-'+str(index)).encode()).hexdigest()
            cls.requests.append(request_id)
            call_id = 'fc-synthetic-'+str(index)
            action_id = sha256(('synthetic-action-'+str(index)).encode()).hexdigest()
            schema, payload, prompt = {'type': 'object'}, '{}', 'synthetic rendered prompt '+str(index)
            model_manifest = {'schema': schema}
            manifest_relative = 'manifests/'+request_id+'.json'
            write_once(cls.work/'native/session'/manifest_relative, model_manifest)
            raw = {'text': '{"action":"synthetic"}', 'input_tokens': tokens_in, 'output_tokens': tokens_out,
                   'latency_seconds': float(index), 'finish_reason': 'stop',
                   **cls.source_spec['model_pin'], 'structured_outputs_policy': cls.source_spec['expected_structured_outputs_policy']}
            folder = cls.work/'native/raw_requests'/request_id
            sealed(folder/'attempt.json', {'request_id': request_id, 'payload_sha256': sha256(payload.encode()).hexdigest(),
                   'schema_sha256': resume._hash(schema), 'output_cap': 1024,
                   'expected_structured_outputs_policy': cls.source_spec['expected_structured_outputs_policy']})
            sealed(folder/'submission.json', {'request_id': request_id, 'call_id': call_id})
            sealed(folder/'provider_result.json', raw)
            (folder/'text.txt').write_text(raw['text'], encoding='utf-8')
            sealed(folder/'capture.json', {'provider_result_sha256': digest(folder/'provider_result.json'),
                'text_sha256': digest(folder/'text.txt'), 'text_utf8_bytes': (folder/'text.txt').stat().st_size})
            effect = cls.work/'effects'/f'{index:06d}-synthetic'
            effect_payload = {'args': [prompt, schema, 1024], 'kwargs': {}}
            write_once(effect/'attempt.json', {'component': 'controller', 'method': 'spawn',
                'payload': effect_payload, 'payload_sha256': resume._hash(effect_payload)})
            write_once(effect/'submission.json', {'call_id': call_id})
            write_once(effect/'raw.json', raw)
            write_once(effect/'returned.json', {'raw_sha256': digest(effect/'raw.json')})
            with cls.ledger.writer() as db:
                Ledger.append(db, 'request_admitted', request_id=request_id, retry_of=None, payload=payload,
                    admitted_input_tokens=tokens_in, output_token_cap=1024, consumed_refs=[], remaining_excerpts=[],
                    excerpts=[], current_payload_source_refs=[], cm_manifest_path=manifest_relative,
                    cm_manifest_sha256=resume._hash(model_manifest))
                Ledger.append(db, 'request_result', request_id=request_id, status='success', received_response=True,
                    input_tokens=tokens_in, output_tokens=tokens_out, provider_latency_ms=float(index)*1000,
                    transport_elapsed_ms=float(index)*2000, schema_validation='passed', error=None,
                    action={'action': 'synthetic', 'args': {}}, raw_model_reply=raw['text'], transport_metadata={
                        'call_id': call_id, 'rendered_prompt_sha256': sha256(prompt.encode()).hexdigest(),
                        'finish_reason': 'stop', 'compact_json_policy_verified': True, **cls.source_spec['model_pin'],
                        'raw_capture': {'directory': 'raw_requests/'+request_id,
                            'provider_result_sha256': digest(folder/'provider_result.json'),
                            'capture_sha256': digest(folder/'capture.json'), 'text_sha256': digest(folder/'text.txt')}})
                Ledger.append(db, 'action_started', request_id=request_id, action_id=action_id,
                    action_fingerprint=action_id, action={'action': 'synthetic', 'args': {}}, executes_tool=index == 1)
                Ledger.append(db, 'action_result', action_id=action_id, status='success', result=None,
                    reason=None, final=None, local_elapsed_ms=41.0 if index == 1 else 0.0,
                    reload_refs=[], assessments=[], pending_assessments=[], invalidated_assessments=[], cm_context=context)
        cls.source_events = cls.ledger.read()
        cls.source_state = RunState(cls.source_events)
        smoke = read_json(ROOT/'cache/cm4-cloud-native-smoke4-20261129/result.json')
        result = smoke['result']['result']
        result['components']['controller'] = cls.source_state.usage()
        result['new_controller']['reported_provider_latency_ms'] = 10000.0
        write_once(cls.work/'native-result.json', result)
        cls.contract = resume.source_checkpoint_contract(smoke, checkpoint_sha256='a'*64)

    @classmethod
    def tearDownClass(cls):
        if hasattr(cls, 'temp'):
            cls.temp.cleanup()

    def proved(self):
        cls = type(self)
        if not hasattr(cls, 'cached_proof'):
            cls.cached_proof = resume.inspect_restored(ROOT, self.work, self.manifest, self.contract)
        return deepcopy(cls.cached_proof)

    def test_actual_parent_plus_synthetic_suffix_inspection_preserves_caps_campaign_unknown(self):
        proof = self.proved()
        self.assertEqual(proof['source_event_count'], 887)
        self.assertEqual(proof['controller_baseline']['requests'], 224)
        self.assertEqual(proof['remaining_controller']['max_requests'], 1105)
        self.assertEqual(proof['remaining_controller']['max_input_tokens'], 9789679)
        self.assertEqual(proof['remaining_controller']['max_total_tokens'], 11010994)
        self.assertEqual(proof['campaign']['known_input_tokens'], 1637426)
        self.assertEqual(proof['campaign']['known_output_tokens'], 41605)
        self.assertEqual(proof['campaign']['charged_controller_slots'], 295)
        self.assertEqual(proof['campaign']['remaining_child_allowance']['controller'], 1105)
        self.assertEqual(proof['block']['reserved_input_tokens'], 69)

    def test_request_manifests_use_actual_gen20_session_layout_and_ignore_job_decoys(self):
        inspection = read_json(ROOT/'cache/cm4-cloud-full-resume-20261130/source-inspection.json')
        names = inspection['generation_metadata']['files']
        actual = [name for name in names if name.startswith('work/native/session/manifests/')]
        self.assertEqual(len(actual), 4)
        self.assertFalse(any(name.startswith('work/native/manifests/') for name in names))
        # A wrong-base file must never be used even if it exists.
        for event in self.source_events[871::4]:
            wrong = self.work/'native'/event['cm_manifest_path']
            wrong.parent.mkdir(parents=True, exist_ok=True)
            wrong.write_bytes(b'{"schema":{"type":"array"},"wrong_base_decoy":true}')
        try:
            proof = resume._effect_proof(self.work, self.source_events, self.contract, self.source_spec)
            proof_paths = {Path(name).as_posix() for name in proof}
            for event in self.source_events[871::4]:
                self.assertIn('native/session/'+event['cm_manifest_path'], proof_paths)
                self.assertNotIn('native/'+event['cm_manifest_path'], proof_paths)
        finally:
            for event in self.source_events[871::4]:
                (self.work/'native'/event['cm_manifest_path']).unlink()

    def test_seed_exact887_preserves_usage_and_context_and_is_idempotent(self):
        with TemporaryDirectory(dir=self.home) as temporary:
            ledger = Ledger(Path(temporary)/'native/session')
            first = deepcopy(self.source_events[0])
            first.pop('seq')
            first['config']['identity']['run_id'] = 'new-migrated-child'
            with ledger.writer() as db:
                Ledger.append(db, **first)
            invalidations = []
            engine = SimpleNamespace(harness=SimpleNamespace(ledger=ledger),
                _runtime=SimpleNamespace(invalidate=lambda: invalidations.append(True)))
            with patch.object(resume, 'inspect_restored', return_value=self.proved()):
                proof = resume.seed_engine(engine, ROOT, self.manifest, self.contract, self.work)
            events = ledger.read()
            self.assertEqual(events[1:], self.source_events[1:])
            self.assertEqual(len(events), 887)
            self.assertEqual(RunState(events).usage(), self.source_state.usage())
            self.assertEqual(resume._child_context(events), resume._child_context(self.source_events))
            self.assertEqual(proof['imported_event_count'], 887)
            before = digest(ledger.path/'events.sqlite3')
            with patch.object(resume, 'inspect_restored', return_value=self.proved()):
                self.assertEqual(resume.seed_engine(engine, ROOT, self.manifest, self.contract, self.work), proof)
            self.assertEqual(digest(ledger.path/'events.sqlite3'), before)
            self.assertEqual(invalidations, [True])

    def test_incomplete_effect_or_changed_raw_is_rejected(self):
        folder = self.work/'effects/000001-synthetic'
        returned = (folder/'returned.json').read_bytes()
        (folder/'returned.json').unlink()
        try:
            with self.assertRaises(FileNotFoundError):
                resume._effect_proof(self.work, self.source_events, self.contract, self.source_spec)
        finally:
            (folder/'returned.json').write_bytes(returned)
        raw = self.work/'native/raw_requests'/self.requests[0]/'provider_result.json'
        original = raw.read_bytes()
        raw.write_bytes(b'{}')
        try:
            with self.assertRaises(ValueError):
                resume._effect_proof(self.work, self.source_events, self.contract, self.source_spec)
        finally:
            raw.write_bytes(original)

    def test_old870_contract_or_changed_usage_cannot_seed(self):
        for key, value in (('source_event_count', 870), ('source_usage', {'requests': 220})):
            contract = {**self.contract, key: value}
            with self.subTest(key=key), self.assertRaises(ValueError):
                resume.inspect_restored(ROOT, self.work, self.manifest, contract)

    def test_authorization_requires_checkpoint_hash_and_cannot_change_budget(self):
        with TemporaryDirectory(dir=self.home) as temporary:
            # The test manifest intentionally has no code inventory; actual app
            # passes a fully pinned new bundle and validates it before this API.
            manifest = {**self.manifest, 'code': {}}
            manifest_path = Path(temporary)/'manifest.json'
            write_once(manifest_path, manifest)
            work = Path(temporary)/'target'
            pending = {**self.contract, 'source_checkpoint_sha256': None}
            with patch.object(resume, 'inspect_restored', side_effect=lambda *a, **kw: self.proved()), patch.object(
                    continuation, 'describe', return_value=self.descriptor):
                with self.assertRaises(ValueError):
                    resume.migrated_spec(ROOT, manifest_path, work, self.work, pending, authorized=True)
                spec = resume.migrated_spec(ROOT, manifest_path, work, self.work, self.contract)
                self.assertFalse(spec['allow_provider_execution'])
                self.assertEqual(spec['controller_budget']['max_requests'], 1329)
                resume.validate_migrated_spec(spec, manifest, ROOT, work)
                spec['controller_budget']['max_requests'] += 1
                with self.assertRaises(ValueError):
                    resume.validate_migrated_spec(spec, manifest, ROOT, work)

    def test_effect_payload_self_hash_is_not_enough_without_prompt_schema_and_cap_binding(self):
        path = self.work/'effects/000001-synthetic/attempt.json'
        original = path.read_bytes()
        for index, replacement in ((0, 'another prompt'), (1, {'type': 'array'}), (2, 2048)):
            value = json.loads(original)
            value['payload']['args'][index] = replacement
            value['payload_sha256'] = resume._hash(value['payload'])
            path.write_bytes(resume._encoded(value))
            try:
                with self.subTest(index=index), self.assertRaisesRegex(ValueError, 'prompt/model/output'):
                    resume._effect_proof(self.work, self.source_events, self.contract, self.source_spec)
            finally:
                path.write_bytes(original)

    def test_resealed_wrong_provider_model_still_rejected_by_authoritative_pin(self):
        folder = self.work/'native/raw_requests'/self.requests[0]
        effect = self.work/'effects/000001-synthetic'
        paths = [folder/name for name in ('provider_result.json', 'provider_result.json.sha256.json',
                                         'capture.json', 'capture.json.sha256.json')]
        paths += [effect/'raw.json', effect/'returned.json']
        originals = {path: path.read_bytes() for path in paths}
        try:
            raw = read_json(folder/'provider_result.json')
            raw['model'] = 'wrong-but-internally-consistent-model'
            (folder/'provider_result.json').write_bytes(resume._encoded(raw))
            (folder/'provider_result.json.sha256.json').write_bytes(resume._encoded(
                {'sha256': digest(folder/'provider_result.json')}))
            capture = read_json(folder/'capture.json')
            capture['provider_result_sha256'] = digest(folder/'provider_result.json')
            (folder/'capture.json').write_bytes(resume._encoded(capture))
            (folder/'capture.json.sha256.json').write_bytes(resume._encoded({'sha256': digest(folder/'capture.json')}))
            (effect/'raw.json').write_bytes(resume._encoded(raw))
            returned = read_json(effect/'returned.json')
            returned['raw_sha256'] = digest(effect/'raw.json')
            (effect/'returned.json').write_bytes(resume._encoded(returned))
            events = deepcopy(self.source_events)
            metadata = events[872]['transport_metadata']
            metadata['model'] = raw['model']
            metadata['raw_capture'].update(provider_result_sha256=digest(folder/'provider_result.json'),
                                          capture_sha256=digest(folder/'capture.json'))
            with self.assertRaisesRegex(ValueError, 'prompt/model/output'):
                resume._effect_proof(self.work, events, self.contract, self.source_spec)
        finally:
            for path, raw in originals.items():
                path.write_bytes(raw)


if __name__ == '__main__':
    unittest.main()
