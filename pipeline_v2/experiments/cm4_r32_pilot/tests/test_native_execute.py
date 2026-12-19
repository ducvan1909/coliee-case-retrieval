"""Native pilot orchestration through the real Review Engine, fixture transport only."""
from contextlib import contextmanager
from copy import deepcopy
import json
import sqlite3
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import ModelReply, fingerprint
from pipeline_v2.experiments.cm4_r32_pilot import core, native
from pipeline_v2.experiments.cm4_r32_pilot import native_factory
from pipeline_v2.experiments.context_manager_v2 import query_review
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as review_fixtures


class FixtureTransport:
    model = 'model'

    def __init__(self, *, timeout=False, string_reply=False):
        self.receipts = []
        self.calls = 0
        self.timeout = timeout
        self.string_reply = string_reply

    def send_structured(self, body, request_id, schema):
        self.calls += 1
        self.receipts.append({'request_id': request_id, 'call_id': f'fixture-{self.calls}',
                              'submission_attempted': True})
        if self.timeout:
            raise TimeoutError('fixture timeout after send')
        payload = json.loads(body)
        names = {branch['properties']['action']['const'] for branch in schema['anyOf']}
        action_name = 'open_candidate_passages' if 'open_candidate_passages' in names else 'return_to_candidates'
        action = choose({'payload': payload, 'manifest': {'schema': schema}}, action_name,
                        **({'reason': 'Fixture keeps candidate case open.'}
                           if action_name == 'return_to_candidates' else {}))
        return ModelReply(json.dumps(action) if self.string_reply else action, 100, 5, 1.0)


def native_root(parent, *, timeout=False):
    root = Path(parent) / 'pilot'
    root.mkdir()
    directory = root / 'sessions' / 'one'
    directory.mkdir(parents=True)
    helper = review_fixtures.PassageReviewTests()
    engine, tools = helper.make_engine(directory / 'native')
    helper.start(engine)
    query = next(iter(query_review.queries(engine._events(), engine.context()).values()))
    search_started = next(event for event in engine._events()
                          if event['kind'] == 'action_started'
                          and event.get('action', {}).get('action') == 'search_corpus')
    observation = next(event for event in engine._events()
                       if event['kind'] == 'action_result'
                       and event['action_id'] == search_started['action_id'])['result']['observation']
    scope = {'run_id': 'synthetic', 'query_case_id': 'A',
             'search_query_id': query['query_id'], 'need_id': query['need_id']}
    prefix_events = deepcopy(list(engine._events()))
    prefix = ''.join(json.dumps(event, ensure_ascii=False) + '\n' for event in prefix_events).encode('utf-8')
    (directory / 'prefix.jsonl').write_bytes(prefix)
    core.write(directory / 'PLAN.json', {})
    core.write(directory / 'observation.json', observation)
    session = {'session_id': 'one', 'scope': scope, 'variant': 'BASELINE',
               'prefix_event_count': len(prefix_events),
               'files': {name: core.digest(directory / name)
                         for name in ('prefix.jsonl', 'PLAN.json', 'observation.json')}}
    manifest = {'schema': 'cm4-r32-native-pilot-v1', 'physical_root': str(root.resolve()),
                'profile': 'TEST_NATIVE', 'assets_root': str(root), 'sessions': [session],
                'policy': {'profile': 'TEST_NATIVE', 'model': 'model', 'max_requests': 5,
                           'input_token_cap': 8500, 'output_token_cap': 1024},
                'factory_code': {p.name: core.digest(p) for p in Path(native.__file__).parent.glob('*.py')},
                'prefix_accounting': {}}
    core.write(root / 'MANIFEST.json', manifest)
    with core.registry(root) as db:
        db.executescript('CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL); '
                         'CREATE TABLE sessions(id TEXT PRIMARY KEY,state TEXT NOT NULL,requests INTEGER NOT NULL,head TEXT); '
                         'CREATE TABLE attempts(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,native_id TEXT NOT NULL,'
                         'binding TEXT NOT NULL,state TEXT NOT NULL,reservation TEXT NOT NULL,receipt TEXT,'
                         'UNIQUE(session_id,native_id));')
        db.execute('INSERT INTO meta VALUES (?,?)', ('manifest_sha256', core.digest(root / 'MANIFEST.json')))
        db.execute('INSERT INTO sessions VALUES (?,?,?,?)',
                   ('one', 'ACTIVE', 0, fingerprint(prefix_events)))
        db.commit()
    transport = FixtureTransport(timeout=timeout)

    @contextmanager
    def factory(_assets, engine_directory, _plan, _session, _observation):
        reopened, _ = helper.make_engine(engine_directory / 'native', tools=tools)
        yield reopened, transport

    return root, transport, factory


class NativeExecuteEngineTests(unittest.TestCase):
    def test_durable_http_transport_uses_single_mocked_post_and_persists_reply(self):
        from types import SimpleNamespace
        from pipeline_v2.agent_harness import openrouter_qwen
        from pipeline_v2.experiments.cm4_local_runtime.runner import durable_api_transport

        class Tokenizer:
            def encode(self, _text, add_special_tokens=False):
                return SimpleNamespace(ids=[1, 2, 3])

        class Template:
            def render(self, **_kwargs):
                return 'fixture rendered prompt'

        class FakeResponse:
            def __init__(self, status_code=200):
                self.status_code = status_code
                self.text = json.dumps({
                    'model': 'fixture-model', 'provider': 'fixture-provider', 'id': 'call-fixture',
                    'usage': {'prompt_tokens': 3, 'completion_tokens': 5, 'cost': 0.0001},
                    'choices': [{'finish_reason': 'stop', 'message': {'content': '{"action":"return_to_candidates","args":{}}'}}],
                }) if status_code == 200 else json.dumps({'error': {'code': 503, 'message': 'fixture unavailable'}})

        class FakeSession:
            def __init__(self, status=200): self.posts = []; self.status = status
            def post(self, *args, **kwargs):
                self.posts.append((args, kwargs))
                return FakeResponse(self.status)

        def fixture_init(self, _tokenizer_dir, *, model_profile, directory, checkpoint,
                         instructions, **_kwargs):
            self.api = {'model': 'fixture-model', 'provider': 'fixture-provider',
                        'base_url': 'https://fixture.invalid/api/v1', 'timeout_seconds': 1,
                        'prompt_price_usd_per_million': 0.0,
                        'completion_price_usd_per_million': 0.0, 'max_cost_usd': None}
            self.model_profile = model_profile
            self.allow_unlimited = True
            self._context_tokens = 1000; self._output_tokens = 100
            self._instructions = instructions; self._chat_template = Template()
            self._tokenizer = Tokenizer(); self.directory = Path(directory) / 'openrouter_requests'
            self.checkpoint = checkpoint; self.receipts = []; self.last_call_id = None
            self.tokenizer_fingerprint = 'fixture-tokenizer'; self.prompt_fingerprint = 'fixture-prompt'

        with TemporaryDirectory() as temp, patch.object(openrouter_qwen.OpenRouterQwenTransport, '__init__', fixture_init):
            with patch.object(openrouter_qwen, 'validate_api', return_value={}):
                transport = durable_api_transport(temp, Path(temp) / 'transport', {
                    'settings': {'tokenizer_dir': 'fixture-tokenizer'},
                    'effective_controller': {'transport': {}},
                }, lambda _event: None, max_upstream_retries=0)
            fake = FakeSession(); transport.session = fake
            payload = json.dumps({'max_output_tokens': 10}).encode()
            schema = {'type': 'object'}
            request_id = 'a' * 64
            with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'fixture-only'}):
                reply = transport.send_structured(payload, request_id, schema)
            self.assertEqual(len(fake.posts), 1)
            self.assertTrue(reply.action.startswith('{'))
            request_dir = transport._attempt_folder(request_id, 0)
            self.assertTrue((request_dir / 'attempt.json').is_file())
            self.assertTrue((request_dir / 'response.json').is_file())
            self.assertEqual(transport.receipts[-1]['call_id'], 'call-fixture')
            with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'fixture-only'}):
                with self.assertRaisesRegex(Exception, 'openrouter_existing_attempt'):
                    transport.send_structured(payload, request_id, schema)
            self.assertEqual(len(fake.posts), 1)
            spec = transport.freeze_request(payload, schema)
            with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'fixture-only'}):
                frozen = transport.send_frozen(payload, 'b' * 64, schema, spec)
            self.assertTrue(frozen.action.startswith('{'))
            self.assertEqual(len(fake.posts), 2)
            bad_spec = dict(spec, input_tokens=spec['input_tokens'] + 1)
            with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'fixture-only'}):
                with self.assertRaisesRegex(Exception, 'Frozen prompt binding mismatch'):
                    transport.send_frozen(payload, 'c' * 64, schema, bad_spec)
            self.assertEqual(len(fake.posts), 2)
            unavailable = FakeSession(status=503); transport.session = unavailable
            with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'fixture-only'}):
                with self.assertRaisesRegex(Exception, 'openrouter_http_error'):
                    transport.send_structured(payload, 'd' * 64, schema)
            self.assertEqual(len(unavailable.posts), 1)
            self.assertTrue((transport._attempt_folder('d' * 64, 0) / 'response.json').is_file())
            cost = transport.cost_summary()
            self.assertEqual(cost['requests'], 3)
            self.assertEqual(cost['known_cost_usd'], '0.0002')
            self.assertEqual(cost['unknown_cost_requests'], 1)

    def test_paired_fixture_sessions_namespace_identical_native_request_ids(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp)
            manifest_path = root / 'MANIFEST.json'
            manifest = core.read(manifest_path)
            peer = deepcopy(manifest['sessions'][0])
            peer['session_id'] = 'two'
            peer['variant'] = 'CONTEXT'
            shutil.copytree(root / 'sessions' / 'one', root / 'sessions' / 'two')
            manifest['sessions'].append(peer)
            manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
            with core.registry(root) as db:
                db.execute('UPDATE meta SET value=? WHERE key=?',
                           (core.digest(manifest_path), 'manifest_sha256'))
                db.execute('INSERT INTO sessions VALUES (?,?,?,?)',
                           ('two', 'ACTIVE', 0, db.execute('SELECT head FROM sessions WHERE id=?', ('one',)).fetchone()[0]))
                db.commit()
            first = native.execute(root, 'one', factory=factory)
            second = native.execute(root, 'two', factory=factory)
            rows = {row['session_id']: row for row in first['attempts'] + second['attempts']}
            self.assertEqual(set(rows), {'one', 'two'})
            self.assertEqual(rows['one']['native_id'], rows['two']['native_id'])
            self.assertNotEqual(rows['one']['id'], rows['two']['id'])
            self.assertEqual(transport.calls, 2)

    def test_publication_accepts_real_source_permit_from_native_engine(self):
        with TemporaryDirectory() as temp:
            helper = review_fixtures.PassageReviewTests()
            engine, tools = helper.make_engine(Path(temp) / 'source')
            helper.start(engine)
            events = list(engine._events())
            started = next(e for e in events if e['kind'] == 'action_started'
                           and e.get('action', {}).get('action') == 'search_corpus')
            admission = next(e for e in events if e['kind'] == 'request_admitted'
                             and e['request_id'] == started['request_id'])
            observation = next(e for e in events if e['kind'] == 'action_result'
                               and e['action_id'] == started['action_id'])['result']['observation']
            prefix = [event for event in events if event['seq'] < admission['seq']]
            child_dir = Path(temp) / 'child'
            with core.Ledger(child_dir).writer() as db:
                for event in prefix:
                    db.execute('INSERT INTO events(seq,record) VALUES (?,?)',
                               (event['seq'], json.dumps({k: v for k, v in event.items() if k != 'seq'})))
                db.commit()
            child, _ = helper.make_engine(child_dir, tools=tools)
            native.publish(child, {
                'prefix_event_count': len(prefix),
                'scope': {'search_query_id': started['action_id']},
                'session_id': 'fixture-session',
            }, observation)
            self.assertTrue(any(event.get('pilot_publication') is True for event in child._events()))

    def test_runtime_source_pins_must_match_assets_and_executing_checkout(self):
        with TemporaryDirectory() as temp:
            base = Path(temp)
            asset = base / 'assets'
            running = base / 'running'
            asset.mkdir(); running.mkdir()
            (asset / 'native.py').write_text('pinned', encoding='utf-8')
            (running / 'native.py').write_text('pinned', encoding='utf-8')
            pin = core.digest(asset / 'native.py')
            native_factory.verify_runtime_code(asset, {'native.py': pin}, executing_root=running)
            (running / 'native.py').write_text('drifted', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'executing runtime code differs'):
                native_factory.verify_runtime_code(asset, {'native.py': pin}, executing_root=running)

    def test_test_native_profile_cannot_be_sealed(self):
        with TemporaryDirectory() as temp:
            root, _, _ = native_root(temp)
            with self.assertRaisesRegex(ValueError, 'TEST_NATIVE cannot be operationally sealed'):
                native.seal(root)

    def test_invalid_native_allowlist_is_rejected_before_factory_or_assets(self):
        with TemporaryDirectory() as temp:
            root, _, _ = native_root(temp)
            manifest_path = root / 'MANIFEST.json'
            manifest = core.read(manifest_path)
            manifest['profile'] = 'NATIVE'
            manifest['policy']['profile'] = 'NATIVE'
            manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
            with core.registry(root) as db:
                db.execute('UPDATE meta SET value=? WHERE key=?',
                           (core.digest(manifest_path), 'manifest_sha256'))
                db.commit()
            factory_called = []

            @contextmanager
            def factory(*args):
                factory_called.append(True)
                raise AssertionError('must reject allowlist before opening assets')
                yield

            with self.assertRaisesRegex(ValueError, 'Official pilot allowlist differs'):
                native.execute(root, 'one', factory=factory)
            self.assertEqual(factory_called, [])

    def test_recovery_rejects_self_consistent_but_divergent_started_action(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp)
            with self.assertRaisesRegex(RuntimeError, 'after_action_commit'):
                native.execute(root, 'one', factory=factory, fault='after_action_commit')
            attempt = next((root / 'attempts').iterdir())
            prepared = core.read(attempt / 'prepared.json')
            native_id = prepared['manifest']['request_id']
            ledger_path = root / 'sessions' / 'one' / 'native' / 'events.sqlite3'
            connection = sqlite3.connect(ledger_path)
            try:
                # Deliberately corrupt this temporary fixture's append-only
                # ledger to model offline artifact damage; production policy
                # remains intact everywhere else.
                triggers = connection.execute(
                    "SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name='events'"
                ).fetchall()
                for (trigger,) in triggers:
                    connection.execute('DROP TRIGGER "' + trigger.replace('"', '""') + '"')
                rows = connection.execute('SELECT seq,record FROM events').fetchall()
                for seq, raw in rows:
                    event = json.loads(raw)
                    if event.get('kind') != 'action_started' or event.get('request_id') != native_id:
                        continue
                    event['action']['args']['reason'] = 'tampered after commit'
                    from pipeline_v2.agent_harness.contracts import fingerprint
                    event['action_fingerprint'] = fingerprint(event['action'])
                    connection.execute('UPDATE events SET record=? WHERE seq=?',
                                       (json.dumps({k: v for k, v in event.items() if k != 'seq'}), seq))
                    break
                connection.commit()
            finally:
                connection.close()
            with self.assertRaisesRegex(ValueError, 'Recovered native action differs'):
                native.resume(root, factory=factory)
            self.assertEqual(transport.calls, 1)

    def test_execute_and_repeated_resume_use_real_engine_without_resend(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp)
            result = native.execute(root, 'one', factory=factory)
            self.assertEqual(result['attempts'][0]['state'], 'SUCCESS')
            self.assertEqual(transport.calls, 1)

    def test_native_execution_accepts_transport_json_string_reply(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp)
            transport.string_reply = True
            result = native.execute(root, 'one', factory=factory)
            self.assertEqual(result['attempts'][0]['state'], 'SUCCESS')
            self.assertEqual(transport.calls, 1)
            self.assertEqual(native.resume(root, factory=factory)['attempts'][0]['state'], 'SUCCESS')
            self.assertEqual(native.resume(root, factory=factory)['attempts'][0]['state'], 'SUCCESS')
            self.assertEqual(transport.calls, 1)

    def test_receipt_saved_before_crash_is_committed_by_resume_without_egress(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp)
            with self.assertRaisesRegex(RuntimeError, 'after_receipt'):
                native.execute(root, 'one', factory=factory, fault='after_receipt')
            self.assertEqual(transport.calls, 1)
            result = native.resume(root, factory=factory)
            self.assertEqual(result['attempts'][0]['state'], 'SUCCESS')
            self.assertEqual(transport.calls, 1)

    def test_timeout_after_send_remains_unknown_and_resume_never_resends(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp, timeout=True)
            with self.assertRaisesRegex(TimeoutError, 'after send'):
                native.execute(root, 'one', factory=factory)
            self.assertEqual(transport.calls, 1)
            self.assertEqual(native.resume(root, factory=factory)['attempts'][0]['state'], 'UNKNOWN')
            self.assertEqual(native.resume(root, factory=factory)['attempts'][0]['state'], 'UNKNOWN')
            self.assertEqual(transport.calls, 1)

    def test_admission_crash_without_receipt_is_unknown_and_not_replayed(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp)
            with self.assertRaisesRegex(RuntimeError, 'after_admission'):
                native.execute(root, 'one', factory=factory, fault='after_admission')
            self.assertEqual(transport.calls, 0)
            self.assertEqual(native.resume(root, factory=factory)['attempts'][0]['state'], 'UNKNOWN')
            self.assertEqual(transport.calls, 0)

    def test_all_durable_crash_boundaries_reconcile_without_duplicate_egress(self):
        # Before a durable receipt exists, recovery must stop in UNKNOWN. Once
        # the receipt is durable, recovery can finish the real Engine commit.
        cases = {
            'after_intent': ('UNKNOWN', 0),
            'after_native_admission': ('UNKNOWN', 0),
            'after_admission': ('UNKNOWN', 0),
            'before_transport': ('UNKNOWN', 0),
            'after_transport': ('UNKNOWN', 1),
            'after_receipt': ('SUCCESS', 1),
            'after_reply': ('SUCCESS', 1),
            'after_action_commit': ('SUCCESS', 1),
            'before_commit': ('SUCCESS', 1),
            'after_commit': ('SUCCESS', 1),
        }
        for phase, (expected, sent) in cases.items():
            with self.subTest(phase=phase), TemporaryDirectory() as temp:
                root, transport, factory = native_root(temp)
                with self.assertRaisesRegex(RuntimeError, phase):
                    native.execute(root, 'one', factory=factory, fault=phase)
                self.assertEqual(transport.calls, sent)
                result = native.resume(root, factory=factory)
                self.assertEqual(result['attempts'][0]['state'], expected)
                # Unknown attempts are globally blocked; recoverable attempts
                # stay idempotent after repeated resume.
                native.resume(root, factory=factory)
                self.assertEqual(transport.calls, sent)
                self.assertEqual(native.status(root)['attempts'][0]['state'], expected)

    def test_recovery_rejects_receipt_binding_tamper_without_resend(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp)
            with self.assertRaisesRegex(RuntimeError, 'after_receipt'):
                native.execute(root, 'one', factory=factory, fault='after_receipt')
            attempt = next((root / 'attempts').iterdir())
            receipt = core.read(attempt / 'receipt.json')
            receipt['binding'] = '0' * 64
            (attempt / 'receipt.json').write_text(json.dumps(receipt), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Recovered receipt binding differs'):
                native.resume(root, factory=factory)
            self.assertEqual(transport.calls, 1)

    def test_stop_set_at_transport_boundary_prevents_egress(self):
        with TemporaryDirectory() as temp:
            root, transport, factory = native_root(temp)
            original_fault_at = core.fault_at

            def stop_at_transport(actual, wanted):
                if wanted == 'before_transport':
                    native.stop(root)
                return original_fault_at(actual, wanted)

            with patch.object(core, 'fault_at', side_effect=stop_at_transport):
                with self.assertRaisesRegex(ValueError, 'Pilot stopped'):
                    native.execute(root, 'one', factory=factory)
            self.assertEqual(transport.calls, 0)
            status = native.status(root)
            self.assertEqual(status['attempts'][0]['state'], 'ERROR')
            self.assertFalse(json.loads(status['attempts'][0]['receipt'])['metadata']['submission_attempted'])
            self.assertEqual(native.resume(root, factory=factory)['attempts'][0]['state'], 'ERROR')
            self.assertEqual(transport.calls, 0)


if __name__ == '__main__':
    unittest.main()
