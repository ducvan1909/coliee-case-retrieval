from contextlib import ExitStack, nullcontext
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import json
import gc

from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_local_runtime import schema_prepare_transaction as transaction
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage

REAL_PREPARE = transaction.schema_recovery.prepare
REAL_EVENTS = transaction.schema_recovery._events


class PreparationRetryTests(unittest.TestCase):
    def test_copy_intent_can_be_sealed_only_with_identical_bytes(self):
        directory = self.root / 'journal-copy'
        directory.mkdir()
        journal = transaction.PreparationJournal(directory, self.source, self.target, self.descriptor)
        self.addCleanup(journal.close)
        path = self.target / 'allowance.json'
        value = {'max_requests': None}
        journal.remember(path, storage.encode(value), 'copy')
        journal.write(path, value)
        self.assertEqual(storage.read(path), value)
        journal.remember(path, storage.encode(value), 'copy')
        with self.assertRaisesRegex(ValueError, 'intent changed'):
            journal.write(path, {'max_requests': 10})

    def setUp(self):
        self.temporary = TemporaryDirectory(dir='cache')
        self.addCleanup(self.temporary.cleanup)
        self.addCleanup(gc.collect)
        self.root = Path(self.temporary.name).resolve()
        self.source = self.root / 'cache/cm4-runs/parent'
        self.target = self.root / 'cache/cm4-runs/child'
        self.source.mkdir(parents=True)
        self.relative = 'work/raw-response.json'
        self.raw = b'complete immutable helper response'
        original = self.source / transaction.schema_recovery.FIRST_CASE / self.relative
        original.parent.mkdir(parents=True)
        original.write_bytes(self.raw)
        self.proof = {'copied_files': {self.relative: sha256(self.raw).hexdigest()}, 'source_files': {}}
        self.descriptor = {'version': transaction.schema_recovery.VERSION,
                           'target_directory': str(self.target), **self.proof}
        self.fault = None
        self.triggered = False
        self.stack = self.enterContext(ExitStack())
        self.stack.enter_context(patch.object(transaction.schema_recovery, 'inspect_source',
                                              return_value=({}, [], self.proof)))
        self.stack.enter_context(patch.object(transaction.schema_recovery, '_events', return_value=[]))
        self.stack.enter_context(patch.object(transaction.train_run, 'read_run',
                                              side_effect=lambda path, **kwargs: storage.read(path / 'RUN.json')))
        self.stack.enter_context(patch.object(transaction.schema_recovery, 'prepare',
                                              side_effect=self.original_prepare))

    def stop(self, point):
        if self.fault == point and not self.triggered:
            self.triggered = True
            raise InterruptedError(point)

    def original_prepare(self, root, parent, name):
        self.target.mkdir(parents=True, exist_ok=True)
        self.stop('empty')
        storage.write(self.target / 'RUN.json', {'schema_recovery': self.descriptor})
        storage.write(self.target / 'PLAN.json', {'query_id': '024310.txt'})
        destination = self.target / transaction.schema_recovery.FIRST_CASE / self.relative
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open('xb') as stream:
                stream.write(self.raw[:5])
                self.stop('copy')
                stream.write(self.raw[5:])
        if destination.read_bytes() != self.raw:
            raise ValueError('Partial copy was not recovered')
        storage.write(self.target / 'SCHEMA_IMPORTED.json', {'events': 171})
        self.stop('import')
        storage.write(self.target / 'SCHEMA_REHEARSAL.json', {'status': 'ready'})
        self.stop('rehearsal')
        storage.write(self.source / transaction.schema_recovery.FENCE,
                      {'target_directory': str(self.target)})
        return {'status': 'prepared'}

    def invoke(self):
        return transaction.prepare(self.root, 'parent', 'child')

    def assert_complete(self):
        self.assertEqual(storage.read(self.target / 'RUN.json'), {'schema_recovery': self.descriptor})
        self.assertEqual(storage.read(self.target / 'PLAN.json'), {'query_id': '024310.txt'})
        self.assertEqual((self.target / transaction.schema_recovery.FIRST_CASE / self.relative).read_bytes(),
                         self.raw)
        self.assertEqual(storage.read(self.target / 'SCHEMA_IMPORTED.json'), {'events': 171})
        self.assertEqual(storage.read(self.target / 'SCHEMA_REHEARSAL.json'), {'status': 'ready'})

    def test_copy_import_and_rehearsal_interruptions_converge(self):
        for fault in ('copy', 'import', 'rehearsal'):
            with self.subTest(fault=fault):
                self.fault, self.triggered = fault, False
                with self.assertRaises(InterruptedError):
                    self.invoke()
                self.assertEqual(self.invoke(), {'status': 'prepared'})
                self.assert_complete()

    def assert_publication_fault_recovers(self, fault):
        original_publish = transaction.PreparationJournal._publish
        paths = {'payload': self.target / 'RUN.json',
                 'seal': self.target / 'PLAN.json.sha256',
                 'fence_payload': self.source / transaction.schema_recovery.FENCE,
                 'fence_seal': self.source / (transaction.schema_recovery.FENCE + '.sha256')}
        path = paths[fault]
        def publish(journal, destination, raw):
            if destination == path and not self.triggered:
                self.triggered = True
                if fault in ('seal', 'fence_seal'):
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(raw[:8])
                else:
                    original_publish(journal, destination, raw)
                raise InterruptedError(fault)
            return original_publish(journal, destination, raw)
        with patch.object(transaction.PreparationJournal, '_publish', publish):
            with self.assertRaises(InterruptedError):
                self.invoke()
        self.assertEqual(self.invoke(), {'status': 'prepared'})
        self.assert_complete()

    def test_payload_interruption_converges(self):
        self.assert_publication_fault_recovers('payload')

    def test_partial_seal_interruption_converges(self):
        self.assert_publication_fault_recovers('seal')

    def test_fence_payload_interruption_converges(self):
        self.assert_publication_fault_recovers('fence_payload')

    def test_fence_partial_seal_interruption_converges(self):
        self.assert_publication_fault_recovers('fence_seal')

    def test_two_empty_target_interruptions_converge(self):
        for _ in range(2):
            self.fault, self.triggered = 'empty', False
            with self.assertRaises(InterruptedError):
                self.invoke()
        self.fault = None
        self.assertEqual(self.invoke(), {'status': 'prepared'})
        self.assert_complete()

    def test_other_target_fence_is_rejected_before_child_writes(self):
        storage.write(self.source / transaction.schema_recovery.FENCE, {'target_directory': 'other'})
        with self.assertRaisesRegex(ValueError, 'another continuation'):
            self.invoke()
        self.assertFalse(self.target.exists())

    def test_unknown_existing_artifact_is_not_repaired(self):
        self.target.mkdir()
        (self.target / 'RUN.json').write_bytes(b'unknown')
        with self.assertRaises(FileNotFoundError):
            self.invoke()
        self.assertEqual((self.target / 'RUN.json').read_bytes(), b'unknown')

    def test_new_native_effect_blocks_before_copy_replay(self):
        self.invoke()
        copied = self.target / transaction.schema_recovery.FIRST_CASE / self.relative
        copied.write_bytes(b'new work after continuation started')
        with patch.object(transaction.schema_recovery, '_events',
                          return_value=[{}] * (transaction.schema_recovery.EVENT_COUNT + 1)):
            with self.assertRaisesRegex(ValueError, 'new or conflicting native effects'):
                self.invoke()
        self.assertEqual(copied.read_bytes(), b'new work after continuation started')

    def test_existing_target_guard_uses_release_incident_event_count(self):
        release = transaction.schema_recovery.RELEASE_INCIDENT
        proof = {
            'source_run_sha256': release['source_run_sha256'],
            'source_events_sha256': release['source_events_sha256'],
            'rejected_request': release['rejected_request'],
            'event_count': release['event_count'], 'requests': release['requests'],
            'actions': release['actions'], 'usage': {}, 'source_files': {},
            'copied_files': {},
        }
        source_events = [{'seq': index} for index in range(1, 301)]
        for count in (200, 294):
            with self.subTest(existing_events=count):
                name = f'release-child-{count}'
                target = self.root / 'cache/cm4-runs' / name
                target.mkdir(parents=True)
                descriptor = {'version': transaction.schema_recovery.VERSION,
                              'target_directory': str(target), **proof}
                storage.write(target / 'RUN.json', {'schema_recovery': descriptor})
                with ExitStack() as stack:
                    stack.enter_context(patch.object(transaction.schema_recovery, 'inspect_source',
                                                     return_value=({}, source_events, proof)))
                    stack.enter_context(patch.object(transaction.schema_recovery, '_events',
                                                     return_value=source_events[:count]))
                    stack.enter_context(patch.object(transaction.train_run, 'read_run',
                                                     side_effect=lambda path, **kwargs: storage.read(path / 'RUN.json')))
                    stack.enter_context(patch.object(transaction.schema_recovery, 'prepare',
                                                     return_value={'status': 'prepared'}))
                    if count <= release['event_count']:
                        self.assertEqual(transaction.prepare(self.root, 'parent', name),
                                         {'status': 'prepared'})
                    else:
                        with self.assertRaisesRegex(ValueError, 'new or conflicting native effects'):
                            transaction.prepare(self.root, 'parent', name)

    def test_adapter_rejects_external_path_and_changed_sealed_value(self):
        directory = self.root / 'journal'
        directory.mkdir()
        journal = transaction.PreparationJournal(directory, self.source, self.target, self.descriptor)
        self.addCleanup(journal.close)
        with self.assertRaisesRegex(ValueError, 'escaped'):
            journal.write(self.root / 'unrelated.json', {'value': 1})
        path = self.target / 'sealed.json'
        journal.write(path, {'value': 1})
        with self.assertRaisesRegex(ValueError, 'intent changed'):
            journal.write(path, {'value': 2})
        self.assertEqual(storage.read(path), {'value': 1})

    def test_retry_after_actual_ledger_commit_preserves_exact_prefix(self):
        source_case = self.source / transaction.schema_recovery.FIRST_CASE
        storage.write(source_case / 'PLAN.json', {'query_id': '024310.txt'})
        source_ledger = Ledger(source_case / 'work/native/session')
        with source_ledger.writer() as db, db:
            db.executemany('INSERT INTO events(seq,record) VALUES (?,?)', [
                (1, json.dumps({'kind': 'header'})),
                (2, json.dumps({'kind': 'request_admitted', 'request_id': 'request-43'})),
                (3, json.dumps({'kind': 'request_result', 'request_id': 'request-43'}))])
        source_events = source_ledger.read()
        usage = {'requests': 43}
        engine = SimpleNamespace(
            state=lambda: SimpleNamespace(usage=lambda: usage),
            harness=SimpleNamespace(identity=SimpleNamespace(run_id='case')),
            prepare=lambda **kwargs: {
                'status': 'ready', 'input_tokens': 4841,
                'manifest': {'request_id': transaction.fingerprint(['case', 'request', 44])}})
        transport = SimpleNamespace(cost_summary=lambda: {})
        cache = SimpleNamespace(usage=lambda: {})
        def create_run(root, name, selection, **kwargs):
            self.target.mkdir(parents=True, exist_ok=True)
            value = {'schema_recovery': self.descriptor}
            storage.write(self.target / 'RUN.json', value)
            return value
        def prepare_plan(root, case, query_id, **kwargs):
            storage.write(case / 'PLAN.json', {'query_id': query_id})
        def preflight(root, case, **kwargs):
            ledger = Ledger(case / 'work/native/session')
            with ledger.writer() as db, db:
                db.execute('INSERT INTO events(seq,record) VALUES (?,?)',
                           (1, json.dumps({'kind': 'header'})))
            storage.write(case / 'PREFLIGHT.json', {'status': 'ready'})
        original_write = transaction.PreparationJournal.write
        def interrupted_write(journal, path, value):
            if Path(path).name == 'SCHEMA_IMPORTED.json' and not self.triggered:
                self.triggered = True
                raise InterruptedError('after ledger commit')
            return original_write(journal, path, value)
        parent = {'selection': {}, 'config_path': 'runtime.json', 'helper_bindings': {},
                  'cases': [{'query_id': '024310.txt'}]}
        with ExitStack() as stack:
            stack.enter_context(patch.object(transaction.schema_recovery, 'prepare', REAL_PREPARE))
            stack.enter_context(patch.object(transaction.schema_recovery, '_events', REAL_EVENTS))
            stack.enter_context(patch.object(transaction.schema_recovery, 'EVENT_COUNT', 3))
            stack.enter_context(patch.object(transaction.schema_recovery, 'inspect_source',
                                             return_value=(parent, source_events, self.proof)))
            stack.enter_context(patch.object(transaction.train_run, '_require_runtime_checkout'))
            stack.enter_context(patch.object(transaction.train_run, 'create_run', create_run))
            stack.enter_context(patch.object(transaction.schema_recovery.plans, 'prepare', prepare_plan))
            stack.enter_context(patch.object(transaction.schema_recovery.plans, 'inspect',
                                             side_effect=lambda root, case: storage.read(case / 'PLAN.json')))
            stack.enter_context(patch.object(transaction.runner, 'execute', preflight))
            stack.enter_context(patch.object(transaction.runner, 'runtime',
                                             return_value=nullcontext((engine, transport, cache, None))))
            for name in ('_compatible_plan', '_compatible_header', '_assert_inventory', 'validate_import'):
                stack.enter_context(patch.object(transaction.schema_recovery, name))
            with patch.object(transaction.PreparationJournal, 'write', interrupted_write):
                with self.assertRaisesRegex(InterruptedError, 'after ledger commit'):
                    self.invoke()
            child = Ledger(self.target / transaction.schema_recovery.FIRST_CASE / 'work/native/session')
            self.assertEqual(child.read(), source_events)
            self.invoke()
            self.assertEqual(child.read(), source_events)
            self.assertEqual(storage.read(self.target / 'SCHEMA_REHEARSAL.json')['provider_calls'], 0)
