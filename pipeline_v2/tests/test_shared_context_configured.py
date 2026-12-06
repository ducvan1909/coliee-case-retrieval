"""New context policy is sealed in new specs without reinterpreting old ones."""
from copy import deepcopy
from pathlib import Path
import unittest

from pipeline_v2.tests import test_configuration_integration as fixtures
from pipeline_v2.experiments.cm4_modal_runtime import configured, native, runtime_profile
from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import save_baseline, load_baseline


class SharedContextConfiguredTests(unittest.TestCase):
    setUp = fixtures.ConfiguredExecutionTests.setUp
    build = fixtures.ConfiguredExecutionTests.build

    def test_new_spec_pins_shared_context_and_native_validates_it(self):
        spec = configured.build_spec(self.root, self.manifest, 'c'*64,
            self.root/'cache/job', self.configuration, 'TEST.txt', version=configured.SHARED_CONTEXT_VERSION)
        self.assertEqual(spec['version'], 'cm4-configured-fresh-v2')
        self.assertEqual(spec['options']['query_source_context_policy'], 'writer_source_v1')
        self.assertEqual(spec['runtime_profile']['query_source_context_policy'], 'writer_source_v1')
        self.assertIs(native.validate_native_spec(spec, self.manifest, self.root,
                      self.root/'cache/job'), spec)
        for location in ('options', 'runtime_profile'):
            bad = deepcopy(spec)
            bad[location].pop('query_source_context_policy')
            with self.subTest(location=location), self.assertRaises(ValueError):
                native.validate_native_spec(bad, self.manifest, self.root, self.root/'cache/job')

    def test_legacy_spec_reconstruction_keeps_original_policy(self):
        spec = configured.build_spec(self.root, self.manifest, 'c'*64,
            self.root/'cache/job', self.configuration, 'TEST.txt', version=configured.LEGACY_VERSION)
        self.assertNotIn('query_source_context_policy', spec['options'])
        self.assertNotIn('query_source_context_policy', spec['runtime_profile'])
        native.validate_native_spec(spec, self.manifest, self.root, self.root/'cache/job')
        transplanted = deepcopy(spec)
        transplanted['options']['query_source_context_policy'] = 'writer_source_v1'
        with self.assertRaises(ValueError):
            native.validate_native_spec(transplanted, self.manifest, self.root, self.root/'cache/job')

    def test_legacy_fresh_profile_is_unchanged(self):
        self.assertEqual(runtime_profile.fresh_descriptor()['version'], 'cm4-consolidated-runtime-v6')
        self.assertNotIn('query_source_context_policy', runtime_profile.apply_fresh({}))
        self.assertEqual(runtime_profile.shared_context_descriptor()['version'], 'cm4-consolidated-runtime-v7')

    def test_restart_allows_only_portable_path_relocation(self):
        spec = self.build()
        work = self.root/'restart'
        work.mkdir()
        save_baseline(work, spec, {'requests': 0})
        relocated = deepcopy(spec)
        for name in ('data_root', 'workdir', 'job_dir'):
            relocated[name] = str(Path('relocated')/name)
        load_baseline(work, relocated)
        relocated['options']['query_source_context_policy'] = 'legacy'
        with self.assertRaises(RuntimeError):
            load_baseline(work, relocated)


if __name__ == '__main__':
    unittest.main()
