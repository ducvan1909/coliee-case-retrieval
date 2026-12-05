"""Baseline import keeps sealed solver bytes across later workspace changes."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_citation_p3 import core


class BaselineImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.sources = self.root / 'data/task1_train_files_2026/cases'
        self.sources.mkdir(parents=True)
        (self.sources / 'q1.txt').write_bytes(b'synthetic source one')
        (self.sources / 'q2.txt').write_bytes(b'synthetic source two')
        (self.root / 'pipeline_v2').mkdir()
        self.solver = self.root / 'pipeline_v2/native.py'
        self.solver.write_bytes(b'# baseline revision A\n')
        self.settings = {
            'model_pin': {'model': core.MODEL, 'revision': core.MODEL_REVISION,
                          'vllm_version': core.VLLM_VERSION},
            'retrieval_pin': {'id': 'synthetic-fixed'}, 'budget_policy': None,
        }

    def draft(self, name, *, baseline=None):
        return core.draft_manifest(self.root, self.root / name, ['q1', 'q2'], 1, 9,
                                   dict(self.settings), baseline_manifest=baseline)

    def test_import_copies_old_baseline_and_current_solver_without_workspace_fallback(self):
        first = self.draft('run-a')
        baseline_path = self.root / 'run-a/solver_snapshot/pipeline_v2/native.py'
        baseline_bytes = baseline_path.read_bytes()
        self.solver.write_bytes(b'# treatment revision B\n')

        imported = self.draft('run-b', baseline=self.root / 'run-a')
        run_b = self.root / 'run-b'
        self.assertEqual((run_b / 'baseline_snapshot/pipeline_v2/native.py').read_bytes(), baseline_bytes)
        self.assertEqual((run_b / 'solver_snapshot/pipeline_v2/native.py').read_bytes(),
                         b'# treatment revision B\n')
        ref = imported['baseline_snapshot_ref']
        self.assertEqual(ref['origin_manifest'], str((self.root / 'run-a/manifest.json').resolve()))
        self.assertEqual(ref['origin_manifest_sha256'], core.digest((self.root / 'run-a/manifest.json').read_bytes()))
        self.assertEqual(core.load_manifest(run_b), imported)

        # A later workspace edit cannot change the imported baseline or satisfy its validation.
        self.solver.write_bytes(b'# treatment revision C\n')
        self.assertEqual((run_b / 'baseline_snapshot/pipeline_v2/native.py').read_bytes(), baseline_bytes)
        self.assertEqual(core.load_manifest(run_b), imported)

        # Chained import must carry the frozen baseline, not silently adopt run-b's treatment.
        chained = self.draft('run-c', baseline=run_b / 'manifest.json')
        self.assertEqual((self.root / 'run-c/baseline_snapshot/pipeline_v2/native.py').read_bytes(), baseline_bytes)
        self.assertEqual(chained['baseline']['source'], 'imported_sealed_baseline_snapshot')

    def test_tampered_origin_is_rejected_before_destination_is_created(self):
        self.draft('origin')
        (self.root / 'origin/solver_snapshot/pipeline_v2/native.py').write_bytes(b'tampered bytes')
        destination = self.root / 'must-not-exist'
        with self.assertRaises(HarnessError):
            core.draft_manifest(self.root, destination, ['q1', 'q2'], 1, 9,
                                dict(self.settings), baseline_manifest=self.root / 'origin')
        self.assertFalse(destination.exists())

    def test_tampered_imported_copy_is_rejected(self):
        self.draft('origin')
        self.draft('imported', baseline=self.root / 'origin')
        imported = self.root / 'imported'
        (imported / 'baseline_snapshot/pipeline_v2/native.py').write_bytes(b'changed copy')
        with self.assertRaises(HarnessError):
            core.load_manifest(imported)

    def test_snapshot_path_escape_in_sealed_origin_is_rejected(self):
        self.draft('origin')
        origin = self.root / 'origin'
        manifest = json.loads((origin / 'manifest.json').read_text(encoding='utf-8'))
        manifest['baseline_snapshot_ref']['files'] = {'../outside.py': '0' * 64}
        manifest['baseline_snapshot_ref']['sha256'] = core.fingerprint(
            manifest['baseline_snapshot_ref']['files'])
        raw = core.__dict__.get('encode')(manifest)
        (origin / 'manifest.json').write_bytes(raw + b'\n')
        (origin / 'manifest.sha256.json').write_bytes(
            core.__dict__.get('encode')({'sha256': core.digest(raw + b'\n')}) + b'\n')
        with self.assertRaises(HarnessError):
            core.draft_manifest(self.root, self.root / 'escaped-import', ['q1', 'q2'], 1, 9,
                                dict(self.settings), baseline_manifest=origin)
        self.assertFalse((self.root / 'escaped-import').exists())


if __name__ == '__main__':
    unittest.main()
