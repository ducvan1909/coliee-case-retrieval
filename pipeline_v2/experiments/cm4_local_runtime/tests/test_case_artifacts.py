"""Managed terminal reference reader: no production integration or inference."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import unittest

from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_local_runtime import case_artifacts as reader
from pipeline_v2.experiments.cm4_local_runtime.tests import test_migration as fixtures
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


class CaseArtifactTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.MigrationTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.root = self.fixture.root
        self.source = self.fixture.source()
        self.row = self.fixture.parent['cases'][0]
        self.owner_case = self.source / self.row['run_relative']
        ledger = Ledger(self.owner_case / 'work/native/session')
        with ledger.writer() as db:
            ledger.append(db, 'run_stopped', final={'workflow_complete': True})
        state = RunState(ledger.read())
        storage.write(self.owner_case / 'RESULT.json', {'state': {
            'config': state.config, 'usage': state.usage(), 'final': state.final}})
        self.reference = reader.make_reference(self.root, self.source, self.row, self.fixture.parent)
        self.child = self.source.with_name('child')
        self.manifest = {**self.fixture.parent, 'name': 'child', 'directory': str(self.child),
            'migration': {'completed_plans': {self.row['run_relative']: storage.read(self.owner_case / 'PLAN.json')},
                          'completed_references': {self.row['run_relative']: self.reference}, 'active_case': None}}
        storage.write(self.child / 'RUN.json', self.manifest)

    def resolve(self, *, validate=False):
        return reader.resolve_case(self.child, self.row, self.manifest, validate=validate)

    def test_full_case_resolution_preserves_plan_result_ledger_and_usage(self):
        resolved = self.resolve(validate=True)
        self.assertEqual(resolved.directory, self.owner_case)
        for name in ('PLAN.json', 'RESULT.json', 'work/native/session/events.sqlite3'):
            self.assertEqual(resolved.path(name), self.owner_case / name)
        self.assertFalse((self.child / self.row['run_relative']).exists())
        self.assertEqual(reader.dependencies(self.manifest), ['cache/cm4-runs/source'])

    def test_reference_of_reference_flattens_to_original_physical_owner(self):
        value = reader.make_reference(self.root, self.child, self.row, self.manifest)
        self.assertEqual(value, self.reference)
        self.assertEqual(value['source_run'], 'cache/cm4-runs/source')
        self.assertIsNot(value, self.reference)

    def test_missing_reference_payload_never_falls_back_to_not_started(self):
        path = self.owner_case / 'RESULT.json'
        path.unlink()
        resolved = self.resolve()
        with self.assertRaisesRegex(ValueError, 'missing or differs'):
            resolved.path('RESULT.json', required=False)

    def test_same_size_payload_tamper_is_rejected(self):
        path = self.owner_case / 'RESULT.json'
        raw = path.read_bytes()
        path.write_bytes(b'x' * len(raw))
        with self.assertRaisesRegex(ValueError, 'missing or differs'):
            self.resolve(validate=True)

    def test_owner_manifest_tamper_and_absolute_or_escaping_locators_fail(self):
        for value in ('../source', str(self.source), 'cache/cm4-runs/../source'):
            with self.subTest(value=value):
                self.reference['source_run'] = value
                with self.assertRaises(ValueError):
                    self.resolve()
        self.reference['source_run'] = 'cache/cm4-runs/source'
        self.reference['source_run_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'owner run manifest'):
            self.resolve()

    def test_reference_cannot_shadow_local_payload_or_name_unsealed_file(self):
        path = self.child / self.row['run_relative'] / 'PLAN.json'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'shadow')
        with self.assertRaisesRegex(ValueError, 'child-local'):
            self.resolve()
        path.unlink()
        resolved = self.resolve()
        with self.assertRaisesRegex(ValueError, 'sealed inventory'):
            resolved.path('unsealed.json', required=False)

    def test_only_terminal_query_cases_may_be_referenced(self):
        self.manifest['migration']['completed_plans'] = {}
        with self.assertRaisesRegex(ValueError, 'completed query cases'):
            self.resolve()

    def test_nonempty_sqlite_sidecar_fails_without_mutating_owner(self):
        base = self.owner_case / 'work/native/session/events.sqlite3'
        original = base.read_bytes()
        sidecar = base.with_name('events.sqlite3-wal')
        sidecar.write_bytes(b'incomplete immutable source')
        with self.assertRaisesRegex(ValueError, 'nonempty SQLite sidecar'):
            self.resolve(validate=True)
        self.assertEqual(base.read_bytes(), original)

    def test_inventory_cannot_escape_case_directory(self):
        self.reference['files']['../unexpected'] = {'sha256': '0' * 64, 'bytes': 0}
        with self.assertRaisesRegex(ValueError, 'relative path'):
            self.resolve()

    def test_nested_long_path_is_inventoried_and_read_in_independent_process(self):
        relative = 'work/' + '/'.join(('nested-' + 'x' * 72,) * 3) + '/payload.bin'
        path = self.owner_case / relative
        self.assertGreater(len(str(path.parent)), 260)
        leaf = reader._leaf(path)
        leaf.parent.mkdir(parents=True)
        leaf.write_bytes(b'long path evidence')
        reference = reader.make_reference(self.root, self.source, self.row, self.fixture.parent)
        self.assertIn(relative, reference['files'])
        child = self.source.with_name('longchild')
        manifest = deepcopy(self.manifest)
        manifest.update(name=child.name, directory=str(child))
        manifest['migration']['completed_references'][self.row['run_relative']] = reference
        storage.write(child / 'RUN.json', manifest)
        code = ("from pathlib import Path; import sys; from pipeline_v2.experiments.cm4_local_runtime import case_artifacts as r; "
                "from pipeline_v2.experiments.cm4_modal_runtime.compute import storage; d=Path(sys.argv[1]); "
                "m=storage.read(d/'RUN.json'); print(r.resolve_case(d,m['cases'][0],m).read_bytes(sys.argv[2]).decode())")
        result = subprocess.run([sys.executable, '-B', '-c', code, str(child), relative],
                                capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'long path evidence')


if __name__ == '__main__':
    unittest.main()
