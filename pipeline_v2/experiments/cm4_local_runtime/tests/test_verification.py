"""Verification tokens cannot outlive, cross or silently replace writer locks."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
import threading
import unittest

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_local_runtime import migration, verification
from pipeline_v2.experiments.cm4_local_runtime.tests import test_migration as fixtures
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


class VerificationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.MigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.source = self.fixture.source()
        self.active = self.fixture.parent['cases'][0]['run_relative']
        self.target = self.source.with_name('verified-child')
        self.case = self.target / self.active
        shutil.copytree(self.source / self.active, self.case)
        self.proof = {'version': migration.VERSION, 'source_directory': str(self.source),
                      'target_directory': str(self.target), 'active_case': self.active,
                      'event_count': len(migration.events(self.case))}
        plan = storage.read(self.case / 'PLAN.json')
        plan.update(fresh=False, inherited_state=True, history_source=self.proof)
        self.rewrite(self.case / 'PLAN.json', plan)
        self.plan = plan
        self.manifest = {**self.fixture.parent, 'name': self.target.name, 'directory': str(self.target),
                         'migration': self.proof}
        storage.write(self.target / 'RUN.json', self.manifest)
        storage.write(self.target / 'MIGRATION_IMPORTED.json', {'descriptor_sha256': fingerprint(self.proof),
                      'prefix_sha256': fingerprint(migration.events(self.case))})
        storage.write(self.target / 'MIGRATION_READY.json', {'status': 'PASS_OFFLINE_READY',
                      'descriptor_sha256': fingerprint(self.proof)})
        storage.write(self.source / migration.FENCE, migration._fence(self.proof))
        self.connection = sqlite3.connect(self.target / 'local-writer.sqlite3', timeout=0)
        self.connection.execute('CREATE TABLE owner(id INTEGER)')
        self.connection.commit()
        self.connection.execute('BEGIN EXCLUSIVE')
        self.lease = verification.WriterLease(self.target, self.connection)
        self.addCleanup(self.connection.close)
        self.addCleanup(self.lease.release)
        self.frozen = self.root / 'frozen.dat'
        self.frozen.write_bytes(b'immutable source bytes')
        self.full_calls = 0

    def full_validate(self):
        self.full_calls += 1
        return deepcopy(self.proof)

    def session(self, **kwargs):
        result = verification.VerificationSession(self.root, self.target, self.manifest, self.lease,
            kwargs.pop('validator', self.full_validate), identity_files=[self.frozen], **kwargs)
        self.addCleanup(result.close)
        return result

    @staticmethod
    def rewrite(path, value):
        raw = storage.encode(value)
        path.write_bytes(raw)
        path.with_name(path.name + '.sha256').write_bytes(sha256(raw).hexdigest().encode())

    def test_same_session_reuses_full_validation_after_valid_admission_and_action(self):
        session = self.session()
        for _ in range(2):
            self.assertEqual(session.guard(self.root, self.target, case=self.case,
                plan=self.plan), self.proof)
        self.fixture.append_request(self.case, 99)
        session.guard(self.root, self.target, case=self.case)
        self.assertEqual(self.full_calls, 1)

    def test_target_case_plan_and_rehearsal_identity_cannot_change(self):
        session = self.session()
        with self.assertRaisesRegex(ValueError, 'target identity'):
            session.guard(self.root, self.source)
        with self.assertRaisesRegex(ValueError, 'different query case'):
            session.guard(self.root, self.target, case=self.target / self.fixture.parent['cases'][1]['run_relative'])
        with self.assertRaisesRegex(ValueError, 'plan history'):
            session.guard(self.root, self.target, plan={'history_source': {}})
        changed = deepcopy(self.manifest)
        changed['source_pins'] = {}
        with self.assertRaisesRegex(ValueError, 'proof or pins'):
            session.guard(self.root, self.target, manifest=changed)
        rehearsal = self.session(require_fence=False)
        with self.assertRaisesRegex(ValueError, 'Rehearsal'):
            rehearsal.guard(self.root, self.target, require_fence=True)

    def test_runtime_file_change_invalidates_reuse(self):
        session = self.session()
        (self.root / self.fixture.code_name).write_bytes(b'edited runtime')
        with self.assertRaisesRegex(ValueError, 'runtime pin changed'):
            session.guard(self.root, self.target)

    def test_query_case_source_and_plan_fields_are_bound(self):
        session = self.session()
        changed_plan = {**self.plan, 'fresh': True}
        with self.assertRaisesRegex(ValueError, 'plan history'):
            session.guard(self.root, self.target, plan=changed_plan)
        source = self.root / 'data/task1_train_files_2026/cases' / self.manifest['cases'][0]['query_id']
        source.write_bytes(b'changed query case bytes')
        with self.assertRaisesRegex(ValueError, 'runtime pin changed'):
            session.guard(self.root, self.target)

    def test_source_fence_change_invalidates_reuse(self):
        session = self.session()
        self.rewrite(self.source / migration.FENCE, {'target_directory': 'different'})
        with self.assertRaisesRegex(ValueError, 'changed'):
            session.guard(self.root, self.target)

    def test_inherited_ledger_prefix_change_invalidates_reuse(self):
        session = self.session()
        with closing(sqlite3.connect(self.case / 'work/native/session/events.sqlite3')) as db:
            db.execute('DROP TRIGGER events_no_update')
            raw = json.loads(db.execute('SELECT record FROM events WHERE seq=2').fetchone()[0])
            raw['admitted_input_tokens'] += 1
            with db:
                db.execute('UPDATE events SET record=? WHERE seq=2', (storage.encode(raw),))
        with self.assertRaisesRegex(ValueError, 'prefix changed'):
            session.guard(self.root, self.target)

    def test_session_and_lease_cannot_be_reused_after_exit(self):
        session = self.session()
        session.close()
        with self.assertRaisesRegex(ValueError, 'inactive'):
            session.guard(self.root, self.target)
        another = self.session()
        self.lease.release()
        with self.assertRaisesRegex(ValueError, 'inactive'):
            another.guard(self.root, self.target)

    def test_foreign_process_thread_or_ended_transaction_cannot_use_token(self):
        session = self.session()
        original_pid = session.owner_pid
        session.owner_pid -= 1
        with self.assertRaisesRegex(ValueError, 'another process'):
            session.guard(self.root, self.target)
        session.owner_pid = original_pid
        errors = []
        def worker():
            try:
                session.guard(self.root, self.target)
            except ValueError as exc:
                errors.append(str(exc))
        thread = threading.Thread(target=worker)
        thread.start()
        thread.join(timeout=10)
        self.assertEqual(len(errors), 1)
        self.connection.rollback()
        with self.assertRaisesRegex(ValueError, 'transaction'):
            session.guard(self.root, self.target)

    def test_fresh_session_always_runs_full_validator(self):
        self.session().close()
        self.session().close()
        self.assertEqual(self.full_calls, 2)

    def test_identity_change_during_full_validation_is_rejected(self):
        def unstable():
            self.frozen.write_bytes(b'changed while checking')
            return self.full_validate()
        with self.assertRaisesRegex(ValueError, 'during its full validation'):
            self.session(validator=unstable)


if __name__ == '__main__':
    unittest.main()
