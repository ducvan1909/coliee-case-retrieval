"""Migration inspection must not initialize future query case directories."""
from hashlib import sha256
import unittest

from pipeline_v2.experiments.cm4_local_runtime.tests import test_migration as fixtures
from pipeline_v2.experiments.cm4_local_runtime import migration
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


class UnstartedMigrationTests(unittest.TestCase):
    def source_with_future(self, *, compatible=True):
        fixture = fixtures.MigrationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        source = fixture.source(1, query_ids=('000031.txt',))
        raw = b'future query case'
        query_id = '000092.txt'
        (fixture.root / 'data/task1_train_files_2026/cases' / query_id).write_bytes(raw)
        row = {'query_id': query_id, 'source_sha256': sha256(raw).hexdigest(), 'bytes': len(raw),
               'run_relative': 'cases/0002-000092'}
        fixture.parent['cases'].append(row)
        fixture.parent['selection']['query_ids'].append(query_id)
        # selection.cases and parent.cases share the list in this fresh fixture.
        for path in (source / 'RUN.json', source / 'RUN.json.sha256'):
            path.unlink()
        storage.write(source / 'RUN.json', fixture.parent)
        if compatible:
            (fixture.root / fixture.code_name).write_bytes(b'previous runtime')
        return fixture, source, row

    def test_compatible_inspection_preserves_absent_future_query_case_directory(self):
        fixture, source, row = self.source_with_future()
        value = migration.migrate(fixture.root, 'source')
        self.assertEqual(value['status'], 'RESUME_COMPATIBLE')
        self.assertFalse((source / row['run_relative']).exists())

    def test_runtime_migration_preserves_absent_future_directories(self):
        from pathlib import Path
        fixture, source, row = self.source_with_future(compatible=False)
        value = migration.migrate(fixture.root, 'source', storage_mode='reference')
        self.assertFalse((source / row['run_relative']).exists())
        self.assertFalse((Path(value['run']) / row['run_relative']).exists())

    def test_uninitialized_work_is_not_silently_dropped(self):
        fixture, source, row = self.source_with_future()
        path = source / row['run_relative'] / 'work/unknown.json'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'unknown checkpoint')
        with self.assertRaisesRegex(ValueError, 'Uninitialized query case'):
            migration.migrate(fixture.root, 'source')
        self.assertFalse((source / migration.FENCE).exists())
