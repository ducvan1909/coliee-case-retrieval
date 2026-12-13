"""Offline migration transaction tests with real SQLite ledgers and fake runtime.

The fake runtime cannot submit inference; integration with the real CM4 engine
is separately exercised against the sealed event-27 fixture.
"""
from contextlib import contextmanager, ExitStack, closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import fingerprint, HarnessError
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_local_runtime import migration as m
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


class MigrationTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(dir='cache')
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.code_name = 'pipeline_v2/runtime_fixture.py'
        path = self.root / self.code_name
        path.parent.mkdir(parents=True)
        path.write_bytes(b'new reviewed runtime')
        self.old = sha256(b'previous runtime').hexdigest()
        self.new = storage.digest(path)
        self.policy = {'version': m.POLICY_VERSION, 'changes': {
            self.code_name: [{'from': self.old, 'to': self.new}]}}
        policy_path = self.root / m.POLICY
        policy_path.parent.mkdir(parents=True)
        policy_path.write_text(json.dumps(self.policy), encoding='utf-8')
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(m.train_run, '_require_runtime_checkout'))
        self.stack.enter_context(patch.object(m.train_run, '_runtime_inputs', return_value=(
            {'mode': 'fixture'}, {'helper': 'bound'}, {}, {self.code_name: self.new})))
        self.stack.enter_context(patch.object(m.plans, 'prepare', side_effect=self.prepare))
        self.stack.enter_context(patch.object(m.runner, 'execute', side_effect=self.preflight))
        self.stack.enter_context(patch.object(m.runner, 'runtime', side_effect=self.runtime))

    def plan(self, query_id, pin, history=None):
        row = next(row for row in self.parent['cases'] if row['query_id'] == query_id)
        result = {'query_id': query_id, 'source_sha256': row['source_sha256'],
                  'entry': self.parent['entry'], 'helper_bindings': self.parent['helper_bindings'],
                  'acceptance_scope': 'full_case_v1', 'manifest': {'code': {self.code_name: pin}, 'files': {}},
                  'fresh': history is None, 'inherited_state': history is not None}
        if history:
            result['history_source'] = history
        return result

    def prepare(self, root, directory, query_id, *, config, bindings, history_source=None):
        storage.write(directory / 'PLAN.json', self.plan(query_id, self.new, history_source))

    def header(self, plan):
        return {'config': {'baseline': [], 'identity': {'query_id': plan['query_id'],
                    'query_source_hash': plan['source_sha256'], 'profile_fingerprint': fingerprint(plan)},
                    'cm23': {'run_binding': {'local_plan': plan}, 'code': plan['manifest']['code']}},
                'full_query': None, 'initial_result': {'observation': {}, 'candidates': [],
                    'source_requests': [], 'source_hashes': {}, 'excerpts': []}}

    @contextmanager
    def runtime(self, root, case, plan, **kwargs):
        ledger = Ledger(case / 'work/native/session')
        if not ledger.read():
            with ledger.writer() as db:
                ledger.append(db, 'run_created', **self.header(plan))
        def preview(admit=False):
            self.assertFalse(admit)
            return {'status': 'ready', 'manifest': {'request_id': fingerprint([str(case), len(RunState(ledger.read()).requests) + 1])}}
        engine = SimpleNamespace(state=lambda: RunState(ledger.read()), prepare=preview, events=ledger.read)
        yield engine, None, None, None

    def preflight(self, root, case, *, mode, check_qdrant):
        self.assertEqual(mode, 'preflight')
        with self.runtime(root, case, storage.read(case / 'PLAN.json')):
            storage.write(case / 'PREFLIGHT.json', {'status': 'fixture'})

    def append_request(self, case, number):
        ledger = Ledger(case / 'work/native/session')
        request_id = fingerprint([str(case), number])
        manifest = {'request_id': request_id, 'payload_sha256': sha256(b'{}').hexdigest(),
                    'schema': {}, 'schema_sha256': fingerprint({}), 'excerpts_sha256': fingerprint([])}
        relative = 'manifests/' + request_id + '.json'
        path = case / 'work/native/session' / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(manifest))
        with ledger.writer() as db:
            ledger.append(db, 'request_admitted', request_id=request_id, retry_of=None, admitted_input_tokens=10,
                output_token_cap=4, consumed_refs=[], remaining_excerpts=[], excerpts=[], current_payload_source_refs=[],
                payload='{}', cm_manifest_path=relative, cm_manifest_sha256=fingerprint(manifest))
            ledger.append(db, 'request_result', request_id=request_id, status='success', received_response=True,
                schema_validation='passed', telemetry_error=None, input_tokens=10, output_tokens=2,
                transport_elapsed_ms=3, provider_latency_ms=None)
            ledger.append(db, 'action_started', request_id=request_id, action_id=request_id,
                executes_tool=False, action_fingerprint=request_id)
            ledger.append(db, 'action_result', action_id=request_id, result=None, reload_refs=[],
                invalidated_assessments=[], reason=None, assessments=[], final=None)
        folder = case / 'work/native/openrouter_requests' / request_id
        folder.mkdir(parents=True)
        body = {'response_format': {'json_schema': {'schema': {}}}}
        (folder / 'attempt.json').write_text(json.dumps({'request_id': request_id, 'body': body,
            'body_sha256': fingerprint(body), 'reserved_cost_usd': '0.1',
            'payload_sha256': manifest['payload_sha256'], 'schema_sha256': manifest['schema_sha256']}))
        (folder / 'response.json').write_text(json.dumps({'status_code': 200, 'http_elapsed_ms': 3,
            'body': json.dumps({'id': request_id, 'usage': {}})}))

    def source(self, count=1, completed=0, query_ids=('000031.txt', '000092.txt')):
        self.source_dir = m.train_run.run_path(self.root, 'source')
        rows = []
        for index, query_id in enumerate(query_ids, 1):
            raw = ('query case ' + query_id).encode()
            path = self.root / 'data/task1_train_files_2026/cases' / query_id
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            rows.append({'query_id': query_id, 'source_sha256': sha256(raw).hexdigest(),
                         'bytes': len(raw), 'run_relative': f'cases/{index:04d}-{Path(query_id).stem}'})
        selection = {'query_ids': list(query_ids), 'cases': rows, 'input_pins': {}}
        self.parent = {'version': m.train_run.VERSION, 'root': str(self.root), 'directory': str(self.source_dir),
            'name': 'source', 'scope': 'full_case_v1', 'cases': rows, 'selection': selection,
            'entry': {'mode': 'fixture'}, 'helper_bindings': {'helper': 'bound'},
            'config_path': 'runtime', 'input_pins': {}, 'source_pins': {self.code_name: self.old}}
        storage.write(self.source_dir / 'RUN.json', self.parent)
        for index, row in enumerate(rows):
            if index > completed:
                break
            case = self.source_dir / row['run_relative']
            plan = self.plan(row['query_id'], self.old)
            storage.write(case / 'PLAN.json', plan)
            with self.runtime(self.root, case, plan):
                pass
            for number in range(count):
                self.append_request(case, number)
            if index < completed:
                with Ledger(case / 'work/native/session').writer() as db:
                    Ledger.append(db, 'run_stopped', final={'workflow_complete': True})
                state = RunState(m.events(case))
                storage.write(case / 'RESULT.json', {'state': {'config': state.config, 'usage': state.usage(),
                    'final': state.final}})
        return self.source_dir

    def test_multiple_checkpoint_lengths_and_query_selections(self):
        for count, queries, completed in [(1, ('000031.txt', '000092.txt'), 0),
                (3, ('000012.txt', '000245.txt', '000035.txt'), 1)]:
            with self.subTest(count=count):
                # Use an independent source identity per fixture.
                if hasattr(self, 'source_dir'):
                    self.source_dir.rename(self.source_dir.with_name('previous'))
                source = self.source(count, completed, queries)
                before = m.events(source / self.parent['cases'][completed]['run_relative'])
                value = m.migrate(self.root, 'source')
                target = Path(value['run'])
                proof = storage.read(target / 'RUN.json')['migration']
                self.assertEqual(proof['event_count'], 1 + count * 4)
                self.assertEqual(proof['usage']['requests'], count)
                self.assertEqual(proof['usage']['unknown_provider_latency_requests'], count)
                self.assertEqual(len(proof['completed_plans']), completed)
                self.assertEqual(m.events(target / proof['active_case'])[1:], before[1:])
                self.assertEqual(value['provider_calls'], 0)
                self.assertEqual(value['accounting_scope'], 'selected_named_run_durable_receipts')

    def test_ready_progressed_child_returns_without_journal_replay(self):
        self.source(2)
        value = m.migrate(self.root, 'source')
        target = Path(value['run'])
        proof = storage.read(target / 'RUN.json')['migration']
        self.append_request(target / proof['active_case'], 99)
        with patch.object(m.PreparationJournal, 'recover', side_effect=AssertionError('must not replay')):
            retry = m.migrate(self.root, 'source')
        self.assertEqual(retry['run'], value['run'])
        self.assertEqual(len(m.events(target / proof['active_case'])), proof['event_count'] + 4)

    def test_crash_after_fence_and_ready_payload_before_seal(self):
        for index, filename in enumerate(('RUN.json', 'MIGRATION_IMPORTED.json', m.FENCE, 'MIGRATION_READY.json')):
            with self.subTest(filename=filename):
                if hasattr(self, 'source_dir'):
                    self.source_dir.rename(self.source_dir.with_name('previous-' + str(index)))
                self.source()
                original = m.PreparationJournal._publish
                failed = []
                def crash(journal, path, raw):
                    original(journal, path, raw)
                    if path.name == filename and not failed:
                        failed.append(True)
                        raise RuntimeError('injected crash')
                with patch.object(m.PreparationJournal, '_publish', crash), self.assertRaisesRegex(RuntimeError, 'injected'):
                    m.migrate(self.root, 'source')
                value = m.migrate(self.root, 'source')
                self.assertEqual(value['status'], 'PREPARED_CONTINUATION')

    def test_rejects_unknown_review_and_model_change(self):
        self.source()
        (self.root / m.POLICY).write_text(json.dumps({'version': m.POLICY_VERSION, 'changes': {}}))
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            m.migrate(self.root, 'source')
        old = self.plan('000031.txt', self.old)
        new = self.plan('000031.txt', self.new)
        old['configuration'], new['configuration'] = {'model': 'old'}, {'model': 'new'}
        with self.assertRaisesRegex(ValueError, 'model'):
            m.compatible_plan(old, new, self.policy)

    def test_writer_conflict_blocks_before_transaction(self):
        source = self.source()
        with m.runner.writer_lock(source), self.assertRaisesRegex(RuntimeError, 'writer'):
            m.migrate(self.root, 'source')
        self.assertFalse((source / m.FENCE).exists())

    def test_journal_stores_locator_without_copy_blob_and_rejects_changed_source(self):
        source = self.source()
        value = m.migrate(self.root, 'source')
        target = Path(value['run'])
        db_path = self.root / 'cache/cm4-prepare-transactions' / target.name / 'intents.sqlite3'
        import sqlite3
        with closing(sqlite3.connect(db_path)) as db:
            self.assertGreater(db.execute('SELECT count(*) FROM copies').fetchone()[0], 0)
            self.assertEqual(db.execute("SELECT count(*) FROM writes WHERE kind='copy'").fetchone()[0], 0)
        plan = source / self.parent['cases'][0]['run_relative'] / 'PLAN.json'
        plan.write_bytes(b'changed')
        with self.assertRaisesRegex(HarnessError, 'seal'):
            m.migrate(self.root, 'source')

    def test_missing_native_manifest_blocks_before_fence(self):
        source = self.source()
        case = source / self.parent['cases'][0]['run_relative']
        admission = next(event for event in m.events(case) if event['kind'] == 'request_admitted')
        (case / 'work/native/session' / admission['cm_manifest_path']).unlink()
        with self.assertRaises(FileNotFoundError):
            m.migrate(self.root, 'source')
        self.assertFalse((source / m.FENCE).exists())

    def test_helper_inflight_blocks_before_fence(self):
        source = self.source()
        folder = source / self.parent['cases'][0]['run_relative'] / 'work/helper-rpc/calls/unsettled'
        storage.write(folder / 'admission.json', {'request_id': '1' * 64})
        with self.assertRaisesRegex(ValueError, 'Helper outcome'):
            m.migrate(self.root, 'source')
        self.assertFalse((source / m.FENCE).exists())

    def test_case_and_ledger_writer_conflicts_block_before_fence(self):
        source = self.source()
        case = source / self.parent['cases'][0]['run_relative']
        for context in (m.runner.writer_lock(case), Ledger(case / 'work/native/session').writer()):
            with context, self.assertRaises((RuntimeError, HarnessError)):
                m.migrate(self.root, 'source')
        self.assertFalse((source / m.FENCE).exists())

    def test_query_case_source_drift_is_rejected(self):
        source = self.source()
        (self.root / 'data/task1_train_files_2026/cases/000092.txt').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'source drift'):
            m.migrate(self.root, 'source')
        self.assertFalse((source / m.FENCE).exists())

    def test_two_process_migrations_and_resume_are_serialized(self):
        self.source()
        materialize = m._materialize
        attempted = []
        def competing_processes(*args, **kwargs):
            for operation in ("m.migrate(root, 'source')", "m.train_run.resume_run(root, 'source')"):
                code = ("from pathlib import Path; from pipeline_v2.experiments.cm4_local_runtime import migration as m; "
                        "m.train_run._require_runtime_checkout=lambda root: None; root=Path(__import__('sys').argv[1]); " + operation)
                result = subprocess.run([sys.executable, '-B', '-c', code, str(self.root)],
                                        capture_output=True, text=True, timeout=20)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('Another local writer', result.stderr)
                attempted.append(operation)
            return materialize(*args, **kwargs)
        with patch.object(m, '_materialize', side_effect=competing_processes):
            value = m.migrate(self.root, 'source')
        self.assertEqual(len(attempted), 2)
        self.assertEqual(value['status'], 'PREPARED_CONTINUATION')

    def test_locator_recovers_partial_payload_and_preserves_append_suffix(self):
        source = self.source()
        transaction = self.root / 'locator-journal'
        transaction.mkdir()
        target = self.root / 'locator-target'
        raw = b'original sealed bytes'
        original = source / 'immutable.bin'
        original.write_bytes(raw)
        destination = target / 'immutable.bin'
        destination.parent.mkdir()
        destination.write_bytes(raw[:5])
        with closing(m.PreparationJournal(transaction, source, target, {'fixture': True})) as journal:
            journal.copy_from(destination, original, sha256(raw).hexdigest())
            self.assertEqual(destination.read_bytes(), raw)
            trace_source = source / 'trace.jsonl'
            trace_source.write_bytes(raw)
            trace_target = target / 'trace.jsonl'
            journal.copy_from(trace_target, trace_source, sha256(raw).hexdigest())
            trace_target.write_bytes(raw + b'\npreview suffix')
            journal.recover()
            self.assertEqual(trace_target.read_bytes(), raw + b'\npreview suffix')
            original.write_bytes(b'x' * len(raw))
            with self.assertRaisesRegex(ValueError, 'recorded digest'):
                journal.recover()

    def test_unknown_controller_outcome_and_unreadable_status_block(self):
        source = self.source()
        case = source / self.parent['cases'][0]['run_relative']
        (case / 'STATUS.json').write_bytes(b'not json')
        with self.assertRaisesRegex(ValueError, 'Unreadable query case'):
            m.migrate(self.root, 'source')
        (case / 'STATUS.json').unlink()
        ledger = Ledger(case / 'work/native/session')
        with ledger.writer() as db:
            ledger.append(db, 'request_admitted', request_id='f' * 64, retry_of=None, admitted_input_tokens=10,
                output_token_cap=4, consumed_refs=[], remaining_excerpts=[], excerpts=[], current_payload_source_refs=[])
            ledger.append(db, 'request_result', request_id='f' * 64, status='unknown', received_response=False,
                input_tokens=None, output_tokens=None, transport_elapsed_ms=None, provider_latency_ms=None)
        with self.assertRaisesRegex(ValueError, 'Unknown controller outcome'):
            m.migrate(self.root, 'source')
        self.assertFalse((source / m.FENCE).exists())

    def test_terminal_failure_and_multiple_active_query_cases_block(self):
        source = self.source()
        first, second = self.parent['cases']
        case = source / second['run_relative']
        plan = self.plan(second['query_id'], self.old)
        storage.write(case / 'PLAN.json', plan)
        with self.runtime(self.root, case, plan):
            pass
        self.append_request(case, 0)
        with self.assertRaisesRegex(ValueError, 'Multiple active'):
            m.migrate(self.root, 'source')
        case = source / first['run_relative']
        plan = storage.read(case / 'PLAN.json')
        storage.write(case / 'RESULT.json', {'state': {'config': {'cm23': {'run_binding': {'local_plan': plan}}},
            'final': {'workflow_complete': False}}})
        with self.assertRaisesRegex(ValueError, 'Terminal query case is incomplete'):
            m.migrate(self.root, 'source')
        self.assertFalse((source / m.FENCE).exists())

    def test_nonempty_sqlite_sidecar_blocks_before_copy(self):
        source = self.source()
        case = source / self.parent['cases'][0]['run_relative']
        sidecar = case / 'work/native/session/events.sqlite3-wal'
        sidecar.write_bytes(b'unsettled WAL payload')
        with self.assertRaisesRegex(ValueError, 'nonempty ledger sidecar'):
            m.migrate(self.root, 'source')
        self.assertFalse((source / m.FENCE).exists())


if __name__ == '__main__':
    unittest.main()
