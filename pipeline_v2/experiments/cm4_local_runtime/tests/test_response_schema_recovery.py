"""Real parser/reply pause and append-only recovery transaction regressions."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, WorkflowPaused, fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.agent_harness.schema import ResponseSchemaError, parse_model_response
from pipeline_v2.experiments.cm4_local_runtime import migration as m, response_schema_recovery as recovery
from pipeline_v2.experiments.cm4_local_runtime.tests import test_migration as fixtures
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.context_manager_v2 import action_contract
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.tests import test_engine

# Exact model text from the incident; source IDs and checkpoint lengths play
# no part in the adapter. This fixture intentionally remains invalid JSON.
MALFORMED = '{\n  "action": "open_candidate_passages",\n  "args": {\n    "candidate_ref":{\n  "action": "open_candidate_passages",\n  "args": {\n    "candidate_ref": "r2"\n  }\n}'


class ReplyPauseTests(unittest.TestCase):
    def test_exact_raw_parser_exception_and_cause(self):
        with self.assertRaises(ResponseSchemaError) as caught:
            parse_model_response(MALFORMED)
        self.assertEqual(str(caught.exception), 'invalid_json')
        self.assertIsInstance(caught.exception.__cause__, json.JSONDecodeError)
        self.assertEqual((caught.exception.__cause__.lineno, caught.exception.__cause__.colno), (9, 2))

    def test_real_reply_restart_and_prepare_pause_without_terminal_or_new_admission(self):
        fixture = test_engine.EngineTests()
        with TemporaryDirectory(dir='cache') as temporary:
            engine, _ = fixture.make(Path(temporary))
            engine.action_contract_enabled = True
            request = engine.prepare()
            with self.assertRaises(WorkflowPaused):
                engine.reply(request['request_id'], MALFORMED)
            native = engine.events()
            self.assertEqual(native[-1]['error'], 'scripted_rejected:ResponseSchemaError')
            self.assertEqual(native[-1]['raw_model_reply'], MALFORMED)
            self.assertIsNone(engine.state().final)
            self.assertEqual(engine.state().actions, 0)
            self.assertNotIn('run_stopped', {event['kind'] for event in native})
            reopened, _ = fixture.make(Path(temporary))
            reopened.action_contract_enabled = True
            with self.assertRaises(WorkflowPaused):
                reopened.prepare(admit=False)
            self.assertEqual(reopened.events(), native)

    def test_gate_rejects_unreceived_unknown_telemetry_and_other_errors(self):
        receipt = {'status': 'malformed', 'received_response': True, 'schema_validation': 'rejected',
                   'error': 'response_rejected:ResponseSchemaError', 'telemetry_error': None}
        self.assertTrue(action_contract.rejected_model_schema(receipt))
        for field, value in [('received_response', False), ('status', 'unknown'), ('telemetry_error', 'bad'),
                             ('error', 'response_rejected:HarnessError')]:
            with self.subTest(field=field):
                self.assertFalse(action_contract.rejected_model_schema({**receipt, field: value}))

    def test_duplicate_key_and_nonfinite_parser_variants(self):
        for raw, error in [('{"action":1,"action":2}', 'duplicate_json_key'), ('{"value":NaN}', 'nonfinite_json_number')]:
            with self.subTest(error=error):
                self.assertEqual(recovery.parser_error(raw, {}), {'exception': 'ResponseSchemaError', 'detail': error})

    def test_real_engine_authorization_once_then_next_malformed_reply_pauses_again(self):
        fixture = test_engine.EngineTests()
        with TemporaryDirectory(dir='cache') as temporary:
            base = Path(temporary)
            prototype, raw_sources = fixture.make(base / 'prototype')
            old_host = dict(zip(recovery.HOST_FILES, next(iter(recovery.REVIEWED_AFFECTED_HOSTS))))
            local_plan = {'manifest': {'code': old_host}, 'options': {'action_contract_enabled': True}}
            def create(path, plan):
                return Engine(path, identity=prototype.harness.identity, tools=test_engine.Tools(),
                    count_tokens=test_engine.count, raw_reader=lambda query_id: raw_sources[query_id],
                    counter_binding='fixture-count-v1', action_contract_enabled=True, run_binding={'local_plan': plan})
            source = create(base / 'source', local_plan)
            admitted = source.prepare()
            with self.assertRaises(WorkflowPaused):
                source.reply(admitted['request_id'], MALFORMED)
            native = source.events()
            admission = next(event for event in native if event['kind'] == 'request_admitted')
            receipt = native[-1]
            manifest = admitted['manifest']
            rule = {'version': recovery.VERSION, 'source_prefix_count': len(native),
                'source_prefix_sha256': fingerprint(native), 'source_suffix_sha256': fingerprint(native[1:]),
                'request_id': admitted['request_id'], 'admission_seq': admission['seq'],
                'admission_sha256': fingerprint(admission), 'receipt_seq': receipt['seq'], 'receipt_sha256': fingerprint(receipt),
                'terminal_seq': None, 'terminal_sha256': None, 'raw_reply_sha256': sha256(MALFORMED.encode()).hexdigest(),
                'manifest_sha256': fingerprint(manifest), 'schema_sha256': manifest['schema_sha256'],
                'admitted_schema': manifest['schema'], 'parser_error': recovery.parser_error(MALFORMED, manifest['schema']),
                'reviewed_host': old_host, 'source_result_sha256': None, 'event_kind': recovery.EVENT_PAUSED}
            rule['authorization_id'] = fingerprint(rule)
            descriptor = {'event_count': len(native), 'source_events_sha256': fingerprint(native),
                'response_schema_recovery': rule, 'original_case_code': old_host, 'reviewed_code': old_host,
                'compatibility': {'changes': {}}}
            child_plan = {**local_plan, 'history_source': descriptor}
            child_path = base / 'child'
            child = create(child_path, child_plan)
            ledger = child.harness.ledger
            with ledger.writer() as db:
                with closing(sqlite3.connect(source.harness.ledger.path / 'events.sqlite3')) as reader:
                    rows = reader.execute('SELECT seq,record FROM events WHERE seq>1 ORDER BY seq').fetchall()
                with db:
                    db.executemany('INSERT INTO events(seq,record) VALUES (?,?)', rows)
                recovery.append_recovery(ledger, db, descriptor)
            child._continuation_authorization = lambda state: recovery.continuation_allowed(state, descriptor)
            before = child.state().usage()
            preview = child.prepare(admit=False)
            reopened = create(child_path, child_plan)
            reopened._continuation_authorization = lambda state: recovery.continuation_allowed(state, descriptor)
            again = reopened.prepare(admit=False)
            self.assertEqual(preview['manifest']['request_id'], again['manifest']['request_id'])
            self.assertNotEqual(preview['manifest']['request_id'], receipt['request_id'])
            self.assertEqual(reopened.state().usage(), before)
            next_request = reopened.prepare()
            self.assertFalse(recovery.continuation_allowed(reopened.state(), descriptor))
            with self.assertRaises(WorkflowPaused):
                reopened.reply(next_request['request_id'], MALFORMED)
            restarted = create(child_path, child_plan)
            restarted._continuation_authorization = lambda state: recovery.continuation_allowed(state, descriptor)
            with self.assertRaises(WorkflowPaused):
                restarted.prepare()
            self.assertIsNone(restarted.state().final)
            self.assertEqual(restarted.state().usage()['requests'], before['requests'] + 1)


class RecoveryTransactionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.MigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.old_host = dict(zip(recovery.HOST_FILES, next(iter(recovery.REVIEWED_AFFECTED_HOSTS))))
        self.new_host = {}
        checkout = Path(__file__).resolve().parents[4]
        for name in recovery.HOST_FILES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((checkout / name).read_bytes())
            self.new_host[name] = storage.digest(path)
            if self.old_host[name] != self.new_host[name]:
                self.fixture.policy['changes'][name] = [{'from': self.old_host[name], 'to': self.new_host[name]}]
        (self.root / m.POLICY).write_text(json.dumps(self.fixture.policy))
        self.original_plan = self.fixture.plan
        def plan(query_id, pin, history=None):
            value = self.original_plan(query_id, pin, history)
            value['manifest']['code'].update(self.new_host if history else self.old_host)
            value['options'] = {'action_contract_enabled': True}
            return value
        self.fixture.plan = plan
        original_append = self.fixture.append_request
        def append_request(case, number):
            append = Ledger.append
            def with_action(db, kind, **fields):
                if kind == 'action_started':
                    fields.setdefault('action', {'action': 'read_source', 'args': {}})
                elif kind == 'action_result':
                    fields.setdefault('status', 'success')
                return append(db, kind, **fields)
            with patch.object(Ledger, 'append', side_effect=with_action):
                return original_append(case, number)
        self.fixture.append_request = append_request
        self.target_code = {self.fixture.code_name: self.fixture.new, **self.new_host}
        self.fixture.stack.enter_context(patch.object(m.train_run, '_runtime_inputs', return_value=(
            {'mode': 'fixture'}, {'helper': 'bound'}, {}, self.target_code)))

    def source(self, *, count=1, terminal=True, queries=('000431.txt', '000872.txt', '000019.txt'), completed=0):
        source = self.fixture.source(count, completed=completed, query_ids=queries)
        self.fixture.parent['source_pins'].update(self.old_host)
        run_path = source / 'RUN.json'
        raw = storage.encode(self.fixture.parent)
        run_path.write_bytes(raw)
        run_path.with_name('RUN.json.sha256').write_bytes(sha256(raw).hexdigest().encode())
        self.active = self.fixture.parent['cases'][completed]['run_relative']
        case = source / self.active
        ledger = Ledger(case / 'work/native/session')
        request_id = fingerprint([str(case), 'rejected'])
        manifest = {'request_id': request_id, 'schema': {'type': 'object'}, 'schema_sha256': fingerprint({'type': 'object'}),
                    'payload_sha256': sha256(b'{}').hexdigest(), 'excerpts_sha256': fingerprint([])}
        relative = 'manifests/' + request_id + '.json'
        path = ledger.path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(manifest))
        with ledger.writer() as db:
            Ledger.append(db, 'request_admitted', request_id=request_id, retry_of=None, admitted_input_tokens=12,
                output_token_cap=1024, payload='{}', consumed_refs=[], remaining_excerpts=[], excerpts=[],
                current_payload_source_refs=[], cm_manifest_path=relative, cm_manifest_sha256=fingerprint(manifest))
            Ledger.append(db, 'request_result', request_id=request_id, status='malformed', received_response=True,
                schema_validation='rejected', telemetry_error=None, action=None, input_tokens=12, output_tokens=34,
                transport_elapsed_ms=4, provider_latency_ms=None, error='response_rejected:ResponseSchemaError',
                raw_model_reply=MALFORMED, transport_metadata={'finish_reason': 'stop', 'call_id': 'fixture-call', 'retry_index': 0})
            if terminal:
                Ledger.append(db, 'run_stopped', final={'stop_reason': 'failure', 'stop_detail': 'response_rejected',
                    'workflow_complete': False, 'fallback': False})
        folder = case / 'work/native/openrouter_requests' / request_id
        folder.mkdir(parents=True)
        body = {'response_format': {'json_schema': {'schema': manifest['schema']}}}
        (folder / 'attempt.json').write_text(json.dumps({'request_id': request_id, 'body': body,
            'body_sha256': fingerprint(body), 'payload_sha256': manifest['payload_sha256'],
            'schema_sha256': manifest['schema_sha256'], 'reserved_cost_usd': '0.1'}))
        (folder / 'response.json').write_text(json.dumps({'status_code': 200, 'http_elapsed_ms': 4,
            'body': json.dumps({'id': 'fixture-call', 'choices': [{'finish_reason': 'stop', 'message': {'content': MALFORMED}}],
                                'usage': {'prompt_tokens': 12, 'completion_tokens': 34}})}))
        native = ledger.read()
        if terminal:
            state = RunState(native)
            storage.write(case / 'RESULT.json', {'state': {'config': state.config, 'usage': state.usage(), 'final': state.final}})
        return source, native

    def test_two_checkpoints_and_cohorts_preserve_full_prefix_terminal_and_usage(self):
        for index, (count, terminal, queries, completed) in enumerate([
            (1, True, ('000431.txt', '000872.txt', '000019.txt'), 1),
            (3, False, ('000012.txt', '000245.txt'), 0)]):
            with self.subTest(count=count):
                if index:
                    self.fixture.source_dir.rename(self.fixture.source_dir.with_name('previous'))
                source, native = self.source(count=count, terminal=terminal, queries=queries, completed=completed)
                source_digest = storage.digest(source / self.active / 'work/native/session/events.sqlite3')
                value = m.migrate(self.root, 'source', storage_mode='copy')
                target = Path(value['run'])
                child = m.events(target / self.active)
                self.assertEqual(child[1:len(native)], native[1:])
                self.assertEqual(len(child), len(native) + 1)
                self.assertEqual(child[-1]['kind'], recovery.EVENT_TERMINAL if terminal else recovery.EVENT_PAUSED)
                self.assertEqual(RunState(child).usage(), RunState(native).usage())
                self.assertIsNone(RunState(child).final)
                self.assertFalse((target / self.active / 'RESULT.json').exists())
                self.assertEqual(storage.digest(source / self.active / 'work/native/session/events.sqlite3'), source_digest)
                self.assertEqual(value['provider_calls'], 0)
                self.assertEqual(m.migrate(self.root, 'source')['run'], str(target))

    def test_cold_and_cached_replay_and_authorization_consumption(self):
        source, native = self.source()
        value = m.migrate(self.root, 'source')
        target = Path(value['run'])
        manifest = storage.read(target / 'RUN.json')
        ledger = Ledger(target / self.active / 'work/native/session')
        runtime = RuntimeSnapshot(ledger).sync()
        cold = RunState(ledger.read())
        self.assertEqual(runtime.state.snapshot(), cold.snapshot())
        self.assertTrue(recovery.continuation_allowed(cold, manifest['migration']))
        prefix = ledger.read()
        tail_ledger = Ledger(self.root / 'cached-tail')
        with tail_ledger.writer() as db:
            with db:
                db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',
                    [(event['seq'], storage.encode({key: value for key, value in event.items() if key != 'seq'})) for event in prefix[:-1]])
        tail = RuntimeSnapshot(tail_ledger).sync()
        context_before = deepcopy(tail.context)
        with tail_ledger.writer() as db:
            event = prefix[-1]
            with db:
                db.execute('INSERT INTO events(seq,record) VALUES (?,?)',
                    (event['seq'], storage.encode({key: value for key, value in event.items() if key != 'seq'})))
        tail.sync(force=True)
        self.assertEqual(tail.state.snapshot(), cold.snapshot())
        self.assertEqual(tail.state.response_schema_authorizations, cold.response_schema_authorizations)
        self.assertEqual(tail.context, context_before)
        self.assertEqual(tail.stats['full_reads'], 1)
        self.assertEqual(tail.stats['tail_reads'], 1)
        self.fixture.append_request(target / self.active, 99)
        runtime.sync(force=True)
        cold = RunState(ledger.read())
        self.assertEqual(runtime.state.snapshot(), cold.snapshot())
        self.assertEqual(runtime.state.response_schema_authorizations, cold.response_schema_authorizations)
        self.assertFalse(recovery.continuation_allowed(cold, manifest['migration']))

    def test_pure_replay_rejects_tamper_duplicate_and_arbitrary_terminal_reset(self):
        source, native = self.source()
        target = Path(m.migrate(self.root, 'source')['run'])
        child = m.events(target / self.active)
        for mutation in ('descriptor', 'authorization', 'duplicate', 'terminal', 'context', 'extra'):
            wrong = deepcopy(child)
            if mutation == 'descriptor':
                wrong[-1]['descriptor_sha256'] = '0' * 64
            elif mutation == 'authorization':
                wrong[-1]['authorization_id'] = '0' * 64
            elif mutation == 'duplicate':
                wrong.append({**wrong[-1], 'seq': len(wrong) + 1})
            elif mutation == 'terminal':
                wrong[-2]['final']['workflow_complete'] = True
            elif mutation == 'context':
                wrong[-1]['cm_context'] = {'candidate_id': 'reset'}
            else:
                wrong[-1]['unexpected'] = True
            with self.subTest(mutation=mutation), self.assertRaises((HarnessError, ValueError)):
                RunState(wrong)
            if mutation in ('descriptor', 'authorization', 'context', 'extra'):
                state = RunState(wrong[:-1])
                before = state.snapshot()
                with self.assertRaises((HarnessError, ValueError)):
                    state.apply(wrong[-1])
                self.assertEqual(state.snapshot(), before)
            with self.subTest(cached=mutation), self.assertRaises((HarnessError, ValueError)):
                runtime = RuntimeSnapshot(Ledger(target / self.active / 'work/native/session'))
                for event in wrong:
                    runtime._apply(event, already_applied=False)

    def test_second_generic_migration_retains_exact_inherited_recovery_authority(self):
        source, native = self.source()
        first = Path(m.migrate(self.root, 'source')['run'])
        first_manifest = storage.read(first / 'RUN.json')
        self.fixture.append_request(first / self.active, 99)
        source_prefix = m.events(first / self.active)
        old_pin = self.fixture.new
        (self.root / self.fixture.code_name).write_bytes(b'second runtime after parser recovery')
        self.fixture.new = storage.digest(self.root / self.fixture.code_name)
        self.target_code[self.fixture.code_name] = self.fixture.new
        self.fixture.policy['changes'][self.fixture.code_name].append({'from': old_pin, 'to': self.fixture.new})
        (self.root / m.POLICY).write_text(json.dumps(self.fixture.policy))
        second = Path(m.migrate(self.root, first.name)['run'])
        descriptor = storage.read(second / 'RUN.json')['migration']
        child = m.events(second / self.active)
        self.assertNotIn('response_schema_recovery', descriptor)
        authority = descriptor['inherited_recovery_authorities'][fingerprint(first_manifest['migration'])]
        self.assertEqual(authority['contract'], recovery.authority_contract(first_manifest['migration']))
        self.assertEqual(child[1:], source_prefix[1:])
        self.assertEqual(RunState(child).usage(), RunState(source_prefix).usage())
        self.assertEqual(RuntimeSnapshot(Ledger(second / self.active / 'work/native/session')).sync().state.snapshot(), RunState(child).snapshot())
        self.assertTrue(next(iter(RunState(child).response_schema_authorizations.values()))['consumed'])
        self.assertIsNone(RunState(child).final)
        for mutation in ('missing', 'contract', 'event'):
            altered = deepcopy(child)
            chain = altered[0]['config']['cm23']['run_binding']['local_plan']['history_source']['inherited_recovery_authorities']
            key = fingerprint(first_manifest['migration'])
            if mutation == 'missing':
                chain.pop(key)
            elif mutation == 'contract':
                chain[key]['contract']['response_schema_recovery']['source_result_sha256'] = '0' * 64
            else:
                chain[key]['event_sha256'] = '0' * 64
            with self.subTest(authority=mutation), self.assertRaises((HarnessError, ValueError)):
                RunState(altered)

    def test_migrate_unconsumed_prepared_recovery_preserves_one_authorization(self):
        self.source()
        first = Path(m.migrate(self.root, 'source')['run'])
        prefix = m.events(first / self.active)
        old_pin = self.fixture.new
        (self.root / self.fixture.code_name).write_bytes(b'upgrade before any recovery admission')
        self.fixture.new = storage.digest(self.root / self.fixture.code_name)
        self.target_code[self.fixture.code_name] = self.fixture.new
        self.fixture.policy['changes'][self.fixture.code_name].append({'from': old_pin, 'to': self.fixture.new})
        (self.root / m.POLICY).write_text(json.dumps(self.fixture.policy))
        second = Path(m.migrate(self.root, first.name)['run'])
        descriptor = storage.read(second / 'RUN.json')['migration']
        child = m.events(second / self.active)
        self.assertEqual(len(child), len(prefix))
        self.assertEqual(child[1:], prefix[1:])
        self.assertNotIn('response_schema_recovery', descriptor)
        state = RunState(child)
        self.assertEqual(len(state.response_schema_authorizations), 1)
        self.assertTrue(recovery.continuation_allowed(state, descriptor))
        self.assertEqual(state.usage(), RunState(prefix).usage())
        self.fixture.append_request(second / self.active, 99)
        self.assertFalse(recovery.continuation_allowed(RunState(m.events(second / self.active)), descriptor))
        self.assertEqual(RuntimeSnapshot(Ledger(second / self.active / 'work/native/session')).sync().state.snapshot(),
                         RunState(m.events(second / self.active)).snapshot())

    def test_crash_after_append_before_marker_retry_appends_once(self):
        source, native = self.source()
        original = recovery.append_recovery
        failed = []
        def crash(*args, **kwargs):
            result = original(*args, **kwargs)
            if not failed:
                failed.append(True)
                raise RuntimeError('injected after recovery event')
            return result
        with patch.object(recovery, 'append_recovery', side_effect=crash), self.assertRaisesRegex(RuntimeError, 'injected'):
            m.migrate(self.root, 'source')
        value = m.migrate(self.root, 'source')
        child = m.events(Path(value['run']) / self.active)
        self.assertEqual(len(child), len(native) + 1)
        self.assertEqual(sum(event['kind'] in recovery.EVENTS for event in child), 1)

    def test_crash_publication_matrix_retries_without_duplicate_recovery(self):
        for index, name in enumerate(('MIGRATION_IMPORTED.json', 'RESPONSE_SCHEMA_RECOVERY_AUDIT.json', m.FENCE, 'MIGRATION_READY.json')):
            with self.subTest(artifact=name):
                if index:
                    self.fixture.source_dir.rename(self.fixture.source_dir.with_name('previous-' + str(index)))
                source, native = self.source()
                publish = m.PreparationJournal._publish
                failed = []
                def crash(journal, path, raw):
                    publish(journal, path, raw)
                    if path.name == name and not failed:
                        failed.append(True)
                        raise RuntimeError('publication crash')
                with patch.object(m.PreparationJournal, '_publish', crash), self.assertRaisesRegex(RuntimeError, 'publication'):
                    m.migrate(self.root, 'source')
                value = m.migrate(self.root, 'source')
                child = m.events(Path(value['run']) / self.active)
                self.assertEqual(len(child), len(native) + 1)
                self.assertEqual(sum(event['kind'] in recovery.EVENTS for event in child), 1)

    def test_recovery_source_lock_serializes_competing_migrate_and_resume_processes(self):
        self.source()
        materialize = m._materialize
        attempted = []
        def competing(*args, **kwargs):
            for operation in ("m.migrate(root,'source')", "m.train_run.resume_run(root,'source')"):
                code = ("from pathlib import Path;import sys;from pipeline_v2.experiments.cm4_local_runtime import migration as m;"
                        "m.train_run._require_runtime_checkout=lambda root:None;root=Path(sys.argv[1]);" + operation)
                result = subprocess.run([sys.executable, '-B', '-c', code, str(self.root)],
                                        capture_output=True, text=True, timeout=20)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Another local writer', result.stderr)
                attempted.append(operation)
            return materialize(*args, **kwargs)
        with patch.object(m, '_materialize', side_effect=competing):
            value = m.migrate(self.root, 'source')
        self.assertEqual(len(attempted), 2)
        child = m.events(Path(value['run']) / self.active)
        self.assertEqual(sum(event['kind'] in recovery.EVENTS for event in child), 1)

    def test_http_blank_id_and_plan_model_mismatch_cannot_qualify(self):
        source, native = self.source()
        case = source / self.active
        receipt = native[-2]
        path = case / 'work/native/openrouter_requests' / receipt['request_id'] / 'response.json'
        response = json.loads(path.read_bytes())
        original = json.loads(response['body'])
        for mutation in ('blank', 'idtype', 'idblank', 'model', 'reasoning'):
            wrong = deepcopy(native)
            body = deepcopy(original)
            if mutation == 'blank':
                body['choices'][0]['message']['content'] = '  '
                wrong[-2]['raw_model_reply'] = '  '
            elif mutation in ('idtype', 'idblank'):
                body['id'] = 42 if mutation == 'idtype' else '  '
                wrong[-2]['transport_metadata']['call_id'] = body['id']
            elif mutation == 'model':
                body.update(model='foreign-model', provider='chutes')
                wrong[-2]['transport_metadata'].update(reported_model='foreign-model', provider='chutes')
                plan = storage.read(case / 'PLAN.json')
                plan['effective_controller'] = {'transport': {'model': 'pinned-model', 'provider': 'chutes'}}
                raw = storage.encode(plan)
                (case / 'PLAN.json').write_bytes(raw)
                (case / 'PLAN.json.sha256').write_bytes(sha256(raw).hexdigest().encode())
            else:
                body['choices'][0]['message']['reasoning'] = 'not allowed'
            path.write_text(json.dumps({**response, 'body': json.dumps(body)}))
            with self.subTest(envelope=mutation), self.assertRaises(ValueError):
                recovery.inspect(case, wrong)

    def test_orphan_action_result_between_admission_and_receipt_rejected_cold_and_cached(self):
        source, native = self.source()
        target = Path(m.migrate(self.root, 'source')['run'])
        child = m.events(target / self.active)
        receipt_seq = native[-2]['seq']
        orphan = {'kind': 'action_result', 'seq': receipt_seq, 'at_utc': 'fixture', 'action_id': 'orphan-result',
                  'status': 'success', 'result': None, 'reason': None, 'reload_refs': [],
                  'invalidated_assessments': [], 'assessments': [], 'final': None}
        def insert(events):
            return [deepcopy(event) for event in events[:receipt_seq - 1]] + [deepcopy(orphan)] + [
                {**deepcopy(event), 'seq': event['seq'] + 1} for event in events[receipt_seq - 1:]]
        wrong_source = insert(native)
        with self.assertRaisesRegex(ValueError, 'immediately follow'):
            recovery.inspect(source / self.active, wrong_source)
        altered = insert(child)
        descriptor = altered[0]['config']['cm23']['run_binding']['local_plan']['history_source']
        proof = descriptor['response_schema_recovery']
        descriptor.update(event_count=len(wrong_source), source_events_sha256=fingerprint(wrong_source))
        proof.update(source_prefix_count=len(wrong_source), source_prefix_sha256=fingerprint(wrong_source),
                     source_suffix_sha256=fingerprint(wrong_source[1:]), receipt_seq=wrong_source[-2]['seq'],
                     receipt_sha256=fingerprint(wrong_source[-2]), terminal_seq=wrong_source[-1]['seq'],
                     terminal_sha256=fingerprint(wrong_source[-1]))
        proof['authorization_id'] = fingerprint({key: value for key, value in proof.items() if key != 'authorization_id'})
        altered[-1].update(authorization_id=proof['authorization_id'], descriptor_sha256=fingerprint(descriptor))
        with self.assertRaises((HarnessError, ValueError)):
            RunState(altered)
        runtime = RuntimeSnapshot(Ledger(target / self.active / 'work/native/session'))
        for event in altered[:-1]:
            runtime._apply(event, already_applied=False)
        before = runtime.state.snapshot()
        with self.assertRaises((HarnessError, ValueError)):
            runtime._apply(altered[-1], already_applied=False)
        self.assertEqual(runtime.state.snapshot(), before)

    def test_paused_fixed_host_after_prior_recovery_gets_distinct_once_authorization(self):
        source, native = self.source()
        first = Path(m.migrate(self.root, 'source')['run'])
        self.fixture.append_request(first / self.active, 99)
        old_state = RunState(native)
        old_receipt = old_state.last_receipt
        admission = deepcopy(old_state.requests[old_receipt['request_id']])
        request_id = fingerprint([str(first), 'second rejected request'])
        old_manifest = json.loads((source / self.active / 'work/native/session' / admission['cm_manifest_path']).read_bytes())
        manifest = {**old_manifest, 'request_id': request_id}
        admission.update(request_id=request_id, cm_manifest_path='manifests/' + request_id + '.json', cm_manifest_sha256=fingerprint(manifest))
        receipt = deepcopy(old_receipt)
        receipt['request_id'] = request_id
        receipt['transport_metadata']['call_id'] = 'fixture-second-call'
        ledger = Ledger(first / self.active / 'work/native/session')
        (ledger.path / admission['cm_manifest_path']).write_text(json.dumps(manifest))
        with ledger.writer() as db:
            Ledger.append(db, 'request_admitted', **{key: value for key, value in admission.items() if key not in ('kind', 'seq', 'at_utc')})
            Ledger.append(db, 'request_result', **{key: value for key, value in receipt.items() if key not in ('kind', 'seq', 'at_utc')})
        original_folder = source / self.active / 'work/native/openrouter_requests' / old_receipt['request_id']
        folder = first / self.active / 'work/native/openrouter_requests' / request_id
        folder.mkdir()
        attempt = json.loads((original_folder / 'attempt.json').read_bytes())
        attempt['request_id'] = request_id
        (folder / 'attempt.json').write_text(json.dumps(attempt))
        response = json.loads((original_folder / 'response.json').read_bytes())
        body = json.loads(response['body'])
        body['id'] = 'fixture-second-call'
        response['body'] = json.dumps(body)
        (folder / 'response.json').write_text(json.dumps(response))
        second = Path(m.migrate(self.root, first.name)['run'])
        child = RunState(m.events(second / self.active))
        self.assertEqual(len(child.response_schema_authorizations), 2)
        self.assertEqual(sum(not value['consumed'] for value in child.response_schema_authorizations.values()), 1)
        self.assertTrue(recovery.continuation_allowed(child, storage.read(second / 'RUN.json')['migration']))

    def test_terminal_other_error_and_unreviewed_host_are_rejected(self):
        source, native = self.source()
        original = deepcopy(native)
        for mutation in ('complete', 'budget', 'tool', 'action', 'telemetry', 'unreceived', 'validation', 'length', 'tokens', 'raw', 'call'):
            wrong = deepcopy(original)
            if mutation == 'complete':
                wrong[-1]['final']['workflow_complete'] = True
            elif mutation in ('budget', 'tool'):
                wrong[-1]['final']['stop_reason'] = mutation
            elif mutation == 'action':
                wrong[-2]['action'] = {'action': 'tool'}
            elif mutation == 'telemetry':
                wrong[-2]['telemetry_error'] = 'missing'
            elif mutation == 'unreceived':
                wrong[-2]['received_response'] = False
            elif mutation == 'length':
                wrong[-2]['transport_metadata']['finish_reason'] = 'length'
            elif mutation == 'tokens':
                wrong[-2]['output_tokens'] += 1
            elif mutation == 'raw':
                wrong[-2]['raw_model_reply'] = '{'
            elif mutation == 'call':
                wrong[-2]['transport_metadata']['call_id'] = 'different'
            else:
                wrong[-2]['error'] = 'response_rejected:ValidationError'
            with self.subTest(mutation=mutation), self.assertRaises((ValueError, HarnessError)):
                recovery.inspect(source / self.active, wrong)
        with self.assertRaisesRegex(ValueError, 'reviewed affected'):
            recovery.validate_host({name: '0' * 64 for name in recovery.HOST_FILES})

    def test_new_fixed_pause_host_supported_and_executed_action_helper_unknown_rejected(self):
        fixed = dict(zip(recovery.HOST_FILES, next(host for host in recovery.REVIEWED_PAUSED_HOSTS if host not in recovery.REVIEWED_AFFECTED_HOSTS)))
        recovery.validate_host(fixed, terminal=False)
        with self.assertRaises(ValueError):
            recovery.validate_host(fixed, terminal=True)
        source, native = self.source()
        receipt = native[-2]
        action = {'kind': 'action_started', 'seq': receipt['seq'] + 1, 'request_id': receipt['request_id'],
                  'action_id': 'executed-rejected', 'action': {'action': 'read_source', 'args': {}},
                  'executes_tool': False, 'action_fingerprint': 'executed-rejected'}
        wrong = [*native[:-1], action, {**native[-1], 'seq': action['seq'] + 1}]
        with self.assertRaisesRegex(ValueError, 'settled|executed action'):
            recovery.inspect(source / self.active, wrong)
        folder = source / self.active / 'work/helper-rpc/calls/unsettled'
        storage.write(folder / 'admission.json', {'request_id': 'f' * 64})
        with self.assertRaisesRegex(ValueError, 'Helper outcome'):
            m.migrate(self.root, 'source')


if __name__ == '__main__':
    unittest.main()
