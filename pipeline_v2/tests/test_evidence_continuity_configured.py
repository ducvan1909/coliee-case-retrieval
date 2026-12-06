"""Configured spec versioning regressions for evidence continuity activation."""
from copy import deepcopy
import unittest

from pipeline_v2.experiments.cm4_modal_runtime import configured
from pipeline_v2.tests import test_configuration_integration as fixtures


class EvidenceContinuityConfiguredTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.ConfiguredExecutionTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)

    def test_v3_is_the_only_default_and_activates_paired_review_policy(self):
        self.assertEqual(configured.VERSION, 'cm4-configured-fresh-v3')
        spec = self.fixture.build()
        self.assertEqual(spec['version'], configured.VERSION)
        self.assertEqual(spec['runtime_profile']['evidence_continuity_policy'], 'paired_source_v1')
        self.assertEqual(spec['options']['evidence_continuity_policy'], 'paired_source_v1')
        self.assertEqual(spec['options']['query_source_context_policy'], 'writer_source_v1')
        self.assertFalse(spec['allow_provider_execution'])

    def test_historical_v1_and_v2_reconstruct_their_exact_profiles_and_options(self):
        from pipeline_v2.experiments.cm4_modal_runtime.runtime_profile import apply_fresh, apply_shared_context
        for version, apply_options, expected_policy in (
                (configured.LEGACY_VERSION, apply_fresh, 'legacy'),
                (configured.SHARED_CONTEXT_VERSION, apply_shared_context, 'writer_source_v1')):
            with self.subTest(version=version):
                spec = configured.build_spec(self.fixture.root, self.fixture.manifest, 'c' * 64,
                    self.fixture.root/'cache/job', self.fixture.configuration, 'TEST.txt',
                    version=version)
                # The parent options live in the verified parent spec; build from
                # the same frozen bytes and then apply the same configured additions.
                parent = configured.read_json(self.fixture.root / self.fixture.manifest['parent_spec'])
                expected_options = apply_options(deepcopy(parent['options']))
                expected_options.update(self.fixture.configuration['policy']['survey_options'])
                expected_options.update(controller_function_id=self.fixture.configuration['target']['function_ids']['controller'],
                                        reranker_function_id=self.fixture.configuration['target']['function_ids']['reranker'])
                self.assertEqual(spec['options'], expected_options)
                self.assertEqual(spec['runtime_profile'], configured.descriptor(self.fixture.configuration,
                                                                                 version=version))
                self.assertNotIn('evidence_continuity_policy', spec['options'])
                self.assertNotIn('evidence_continuity_policy', spec['runtime_profile'])
                if expected_policy == 'writer_source_v1':
                    self.assertEqual(spec['options']['query_source_context_policy'], expected_policy)
                else:
                    self.assertNotIn('query_source_context_policy', spec['options'])
                self.assertEqual(spec['version'], version)
                self.assertFalse(spec['allow_provider_execution'])


if __name__ == '__main__':
    unittest.main()
