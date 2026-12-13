"""Copy/reference continuation across a second runtime delta with terminal data."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments import evaluate_local_campaign
from pipeline_v2.experiments.cm4_local_runtime import case_artifacts, migration
from pipeline_v2.experiments.cm4_local_runtime.tests import test_migration as fixtures
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.context_manager_v2 import citation_contract


class ReferenceMigrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.MigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        append = Ledger.append
        def append_with_action(db, kind, **fields):
            if kind == 'action_started':
                fields.setdefault('action', {'action': 'read_source', 'args': {}})
            return append(db, kind, **fields)
        with patch.object(Ledger, 'append', side_effect=append_with_action):
            self.source = self.fixture.source(1, completed=1,
                query_ids=('000431.txt', '000872.txt', '000019.txt'))
        self.completed, self.active, _ = self.fixture.parent['cases']
        self.oldest_binding = {'code': {self.fixture.code_name: self.fixture.old},
                               'cloud_runtime': {}, 'physical_helper': 'fixed'}
        storage.write(self.source / self.active['run_relative'] / 'work/waves/original/plan.json',
                      {'bindings': self.oldest_binding})
        case = self.source / self.completed['run_relative']
        context = {'citation_edges': {}}
        citation = citation_contract.reduce(context)
        final = {**citation, 'workflow_complete': True, 'fallback': False,
                 'semantic_review_status': 'resolved', 'stop_reason': 'complete', 'review_status': 'complete'}
        ledger = Ledger(case / 'work/native/session')
        with ledger.writer() as db:
            ledger.append(db, 'run_stopped', final=final)
        state = RunState(ledger.read())
        result = {'state': {'config': state.config, 'usage': state.usage(), 'final': final,
                           'prediction': citation['prediction'], 'source_catalog': {}, 'delivered_source_refs': []},
                  'context': context}
        raw = storage.encode(result)
        # This is a newly constructed synthetic fixture, before it is used by
        # either migration. No historical or operational artifact is edited.
        (case / 'RESULT.json').write_bytes(raw)
        (case / 'RESULT.json.sha256').write_bytes(sha256(raw).hexdigest().encode())
        self.labels = self.root / 'labels.json'
        self.labels.write_text(json.dumps({self.completed['query_id']: []}))
        self.baseline_evaluation = evaluate_local_campaign.evaluate_run(self.source, self.labels)
        self.owner = case

    def second_runtime(self):
        previous = self.fixture.new
        (self.root / self.fixture.code_name).write_bytes(b'second reference runtime')
        self.fixture.new = storage.digest(self.root / self.fixture.code_name)
        self.fixture.policy['changes'][self.fixture.code_name].append({'from': previous, 'to': self.fixture.new})
        self.fixture.policy['changes'][self.fixture.code_name].append({'from': self.fixture.old, 'to': self.fixture.new})
        (self.root / migration.POLICY).write_text(json.dumps(self.fixture.policy))
        return patch.object(migration.train_run, '_runtime_inputs', return_value=(
            self.fixture.parent['entry'], self.fixture.parent['helper_bindings'], {},
            {self.fixture.code_name: self.fixture.new}))

    def assert_evaluation_preserved(self, target):
        value = evaluate_local_campaign.evaluate_run(target, self.labels)
        self.assertEqual(value['cases'], self.baseline_evaluation['cases'])
        self.assertEqual(value['complete_cases'], self.baseline_evaluation['complete_cases'])
        self.assertEqual(value['cases'][0]['shortlist_size'], 0)

    def test_reference_to_reference_flattens_and_readers_never_create_owner_writes(self):
        first = migration.migrate(self.root, 'source', storage_mode='reference')
        first_directory = Path(first['run'])
        self.assertFalse((first_directory / self.completed['run_relative']).exists())
        with self.second_runtime():
            second = migration.migrate(self.root, first_directory.name, storage_mode='reference')
        target = Path(second['run'])
        manifest = storage.read(target / 'RUN.json')
        resolved = case_artifacts.resolve_case(target, self.completed, manifest, validate=True)
        self.assertEqual(manifest['migration']['helper_bindings'], [self.oldest_binding])
        migration.validate_cache_bindings({**self.oldest_binding, 'code': {self.fixture.code_name: self.fixture.new}},
                                          self.oldest_binding, manifest['migration'])
        self.assertEqual(resolved.directory, self.owner)
        self.assertFalse((target / self.completed['run_relative']).exists())
        self.assertEqual(resolved.reference['source_run'], 'cache/cm4-runs/source')
        self.assert_evaluation_preserved(first_directory)
        self.assert_evaluation_preserved(target)
        status = migration.train_run.status_run(self.root, target.name)
        self.assertEqual(status['artifact_errors'], [])
        self.assertEqual(status['cases'][0]['status'], 'COMPLETE')
        code = (
            'import json,sys; from pathlib import Path; '
            'from pipeline_v2.experiments.cm4_local_runtime import train_run; '
            'from pipeline_v2.experiments.evaluate_local_campaign import evaluate_run; '
            'root=Path(sys.argv[1]); target=sys.argv[2]; '
            'status=train_run.status_run(root,target); '
            'evaluation=evaluate_run(train_run.run_path(root,target),Path(sys.argv[3])); '
            'print(json.dumps({"errors":status["artifact_errors"],'
            '"complete":evaluation["complete_cases"],"cases":evaluation["cases"]}))')
        process = subprocess.run([sys.executable, '-B', '-c', code, str(self.root), target.name, str(self.labels)],
                                 capture_output=True, text=True, timeout=90)
        self.assertEqual(process.returncode, 0, process.stderr)
        independent = json.loads(process.stdout)
        self.assertEqual(independent['errors'], [])
        self.assertEqual(independent['complete'], 1)
        self.assertEqual(independent['cases'], self.baseline_evaluation['cases'])
        migration.train_run.pause_run(self.root, target.name)
        self.assertFalse((self.owner / 'PAUSE').exists())
        self.assertFalse((target / self.completed['run_relative']).exists())
        database = self.root / 'cache/cm4-prepare-transactions' / target.name / 'intents.sqlite3'
        with closing(sqlite3.connect(database)) as db:
            paths = [path for (path,) in db.execute('SELECT path FROM copies')]
        self.assertFalse(any(self.completed['run_relative'].replace('/', '\\') in path.replace('/', '\\') for path in paths))
        self.assertTrue(all(str(target / self.active['run_relative']) in path for path in paths))

    def test_copy_mode_from_reference_materializes_terminal_history(self):
        first = migration.migrate(self.root, 'source', storage_mode='reference')
        with self.second_runtime():
            second = migration.migrate(self.root, Path(first['run']).name, storage_mode='copy')
        target = Path(second['run'])
        manifest = storage.read(target / 'RUN.json')
        resolved = case_artifacts.resolve_case(target, self.completed, manifest, validate=True)
        self.assertIsNone(resolved.reference)
        self.assertEqual(resolved.directory, target / self.completed['run_relative'])
        self.assertTrue((resolved.directory / 'RESULT.json').is_file())
        self.assert_evaluation_preserved(target)


if __name__ == '__main__':
    unittest.main()
