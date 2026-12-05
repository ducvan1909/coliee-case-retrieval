"""P3 draft invariants; synthetic byte fixtures do not encode legal answers."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_citation_p3 import core


class DraftManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source_dir = self.root / 'data/task1_train_files_2026/cases'
        self.source_dir.mkdir(parents=True)
        self.solver = self.root / 'pipeline_v2/experiments/cm4_citation_p3'
        self.solver.mkdir(parents=True)
        (self.solver / '__init__.py').write_text('"""Synthetic test package."""\n', encoding='utf-8')
        (self.solver / 'core.py').write_text('# synthetic infrastructure source\n', encoding='utf-8')
        (self.root / 'pipeline_v2/native.py').write_text('# synthetic baseline solver source\n', encoding='utf-8')
        for name, content in {'q1.txt': b'fixture source one', 'q2.txt': b'fixture source two',
                              'linked.txt': b'fixture source three'}.items():
            (self.source_dir / name).write_bytes(content)
        self.settings = {'model_pin': {'model': core.MODEL, 'revision': core.MODEL_REVISION,
                                       'vllm_version': core.VLLM_VERSION},
                         'retrieval_pin': {'id': 'fixed'}, 'budget_policy': {'input': 8_500, 'output': 1024}}

    def draft(self, run='run-a', queries=('q1', 'q2', 'linked'), *, count=2, seed=7, exposed=()):
        return core.draft_manifest(self.root, self.root / run, list(queries), count, seed,
                                   dict(self.settings), exposed_ids=exposed)

    def test_seeded_cohort_and_arm_pairs_are_reproducible(self):
        left = self.draft('run-a')
        right = self.draft('run-b')
        self.assertEqual(left['cohort'], right['cohort'])
        self.assertEqual(left['arms'], ['legacy_current_snapshot', 'citation_native_v2'])
        self.assertEqual([(j['query_id'], j['arm']) for j in left['jobs']],
                         [(q, arm) for q in left['cohort'] for arm in left['arms']])
        self.assertEqual(left['jobs'], right['jobs'])
        self.assertEqual(left['source_hashes'], right['source_hashes'])
        self.assertEqual(left['seed'], '7')

    def test_manifest_and_solver_snapshot_are_sealed_and_rechecked(self):
        manifest = self.draft()
        run = self.root / 'run-a'
        self.assertEqual(core.load_manifest(run), manifest)
        (run / 'solver_snapshot/pipeline_v2/native.py').write_text(
            '# changed after draft\n', encoding='utf-8')
        with self.assertRaises(HarnessError):
            core.load_manifest(run)

    def test_inventory_and_source_drift_are_rejected(self):
        self.draft()
        run = self.root / 'run-a'
        inventory = json.loads((run / 'query_inventory.json').read_text(encoding='utf-8'))
        inventory['query_ids'].reverse()
        (run / 'query_inventory.json').write_text(json.dumps(inventory), encoding='utf-8')
        with self.assertRaises(HarnessError):
            core.load_manifest(run)

        clean = self.draft('run-clean')
        (self.source_dir / clean['cohort'][0]).write_bytes(b'changed source bytes')
        with self.assertRaises(HarnessError):
            core.load_manifest(self.root / 'run-clean')

    def test_candidate_universe_drift_is_rejected(self):
        self.draft()
        (self.source_dir / 'new.txt').write_bytes(b'new source')
        with self.assertRaises(HarnessError):
            core.load_manifest(self.root / 'run-a')

    def test_gold_and_credentials_are_rejected_from_settings(self):
        with self.assertRaises(HarnessError):
            core.draft_manifest(self.root, self.root / 'gold-key', ['q1', 'q2'], 1, 1,
                                {'retrieval_pin': {}, 'gold_labels': {'q1': ['q2']}})
        with self.assertRaises(HarnessError):
            core.draft_manifest(self.root, self.root / 'secret-key', ['q1', 'q2'], 1, 1,
                                {'api_key': 'test-only'})

    def test_fresh_namespace_unique_inventory_and_count_gates(self):
        with self.assertRaises(HarnessError): self.draft('dup', queries=('q1', 'q1'))
        with self.assertRaises(HarnessError): self.draft('zero', count=0)
        with self.assertRaises(HarnessError): self.draft('too-many', count=5)
        self.draft()
        with self.assertRaises(HarnessError): self.draft()

    def test_exposed_query_is_excluded_and_cohort_is_not_called_clean_holdout(self):
        manifest = self.draft('exposed', queries=('q1', 'q2', 'linked'), count=2, exposed=('q1',))
        self.assertNotIn('q1.txt', manifest['cohort'])
        self.assertFalse(manifest['exposure']['clean_holdout'])
        self.assertEqual(manifest['exposure']['linked_case_exposure'], 'unknown')
        self.assertIn('021095.txt', manifest['exposure']['explicit_denylist'])

    def test_exact_duplicate_query_sources_contribute_only_one_deterministic_cohort_slot(self):
        (self.source_dir / 'q2.txt').write_bytes((self.source_dir / 'q1.txt').read_bytes())
        left = self.draft('same-source-a', queries=('q1', 'q2', 'linked'), count=2, seed=19)
        right = self.draft('same-source-b', queries=('q2', 'linked', 'q1'), count=2, seed=19)
        self.assertEqual(left['cohort'], right['cohort'])
        chosen_hashes = [left['source_hashes'][q] for q in left['cohort']]
        self.assertEqual(len(chosen_hashes), len(set(chosen_hashes)))
        self.assertEqual(len(set(('q1.txt', 'q2.txt')) & set(left['cohort'])), 1)
        self.assertEqual(left['exposure']['excluded_exact_duplicate_ids'],
                         right['exposure']['excluded_exact_duplicate_ids'])
        # The duplicate's source group needs one slot; exceeding that fails before a run dir is made.
        with self.assertRaises(HarnessError):
            self.draft('shortage', queries=('q1', 'q2'), count=2, seed=19)
        self.assertFalse((self.root / 'shortage').exists())

    def test_no_gold_answers_are_serialized_in_runtime_manifest(self):
        manifest = self.draft()
        text = json.dumps(manifest, sort_keys=True).lower()
        self.assertNotIn('gold_labels', text)
        self.assertNotIn('expected_prediction', text)
        for job in manifest['jobs']:
            self.assertEqual(set(job), {'job_id', 'query_id', 'arm', 'status'})


if __name__ == '__main__':
    unittest.main()
