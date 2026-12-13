"""A second reviewed runtime delta retains the complete first continuation."""
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_local_runtime import migration
from pipeline_v2.experiments.cm4_local_runtime.tests import test_migration as fixtures
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


class GenericChainTests(unittest.TestCase):
    def test_second_runtime_delta_preserves_history_and_oldest_helper_bindings(self):
        fixture = fixtures.MigrationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        source = fixture.source(2, query_ids=('000431.txt', '000872.txt', '000019.txt'))
        active = fixture.parent['cases'][0]['run_relative']
        oldest_binding = {'code': {fixture.code_name: fixture.old}, 'cloud_runtime': {},
                          'physical_helper': 'same-bound-method'}
        storage.write(source / active / 'work/waves/original/plan.json', {'bindings': oldest_binding})
        first = migration.migrate(fixture.root, 'source')
        first_directory = Path(first['run'])
        first_manifest = storage.read(first_directory / 'RUN.json')
        fixture.append_request(first_directory / active, 99)
        prefix = migration.events(first_directory / active)
        first_pin = fixture.new
        (fixture.root / fixture.code_name).write_bytes(b'second reviewed runtime delta')
        fixture.new = storage.digest(fixture.root / fixture.code_name)
        fixture.policy['changes'][fixture.code_name].append({'from': first_pin, 'to': fixture.new})
        with self.assertRaisesRegex(ValueError, 'Unreviewed runtime'):
            migration.validate_cache_bindings(
                {**oldest_binding, 'code': {fixture.code_name: fixture.new}}, oldest_binding,
                {'compatibility': fixture.policy})
        fixture.policy['changes'][fixture.code_name].append({'from': fixture.old, 'to': fixture.new})
        (fixture.root / migration.POLICY).write_text(json.dumps(fixture.policy))
        with patch.object(migration.train_run, '_runtime_inputs', return_value=(
                fixture.parent['entry'], fixture.parent['helper_bindings'], {}, {fixture.code_name: fixture.new})):
            second = migration.migrate(fixture.root, first_directory.name)
        second_directory = Path(second['run'])
        second_manifest = storage.read(second_directory / 'RUN.json')
        proof = second_manifest['migration']
        self.assertNotEqual(first_directory, second_directory)
        self.assertEqual(second_manifest['selection'], fixture.parent['selection'])
        self.assertEqual(proof['source_directory'], str(first_directory))
        self.assertEqual(proof['usage']['requests'], 3)
        self.assertEqual(migration.events(second_directory / active)[1:], prefix[1:])
        self.assertEqual(proof['helper_bindings'], [oldest_binding])
        migration.validate_cache_bindings(
            {**oldest_binding, 'code': {fixture.code_name: fixture.new}}, oldest_binding, proof)
        # Neither ancestor descriptor nor its first continuation pins changed.
        self.assertEqual(storage.read(first_directory / 'RUN.json'), first_manifest)
        self.assertEqual(storage.read(source / migration.FENCE)['target_directory'], str(first_directory))
        self.assertEqual(storage.read(first_directory / migration.FENCE)['target_directory'], str(second_directory))


if __name__ == '__main__':
    unittest.main()
