"""CLI boundary tests: draft/inspect/run never receive gold answers."""
import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_citation_p3 import cli, core


class CliBoundaryTests(unittest.TestCase):
    def test_prepare_routes_citation_only_and_rejects_arm_on_run(self):
        with patch('pipeline_v2.experiments.cm4_citation_p3.execution.stage_runtime',return_value={}) as stage:
            self.invoke(['prepare','--root',str(self.root),'--run-dir',str(self.run_dir),
                         '--from-draft',str(self.root/'origin'),'--arm','citation_native_v2'])
            self.assertEqual(stage.call_args.kwargs['arms'],['citation_native_v2'])
        with self.assertRaises(SystemExit):
            self.invoke(['run','--run-dir',str(self.run_dir),'--arm','citation_native_v2'])

    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        cases = self.root / 'data/task1_train_files_2026/cases'
        cases.mkdir(parents=True)
        (cases / 'q1.txt').write_bytes(b'synthetic query one')
        (cases / 'q2.txt').write_bytes(b'synthetic query two')
        code = self.root / 'pipeline_v2/native.py'
        code.parent.mkdir(parents=True)
        code.write_text('# synthetic pinned source\n', encoding='utf-8')
        self.settings = self.root / 'settings.json'
        self.settings.write_text(json.dumps({
            'model_pin': {'model': core.MODEL, 'revision': core.MODEL_REVISION,
                          'vllm_version': core.VLLM_VERSION},
            'retrieval_pin': {'id': 'fixed'}, 'budget_policy': {'max_jobs': 1}}), encoding='utf-8')
        self.inventory = self.root / 'inventory.json'
        self.inventory.write_text(json.dumps({'query_ids': ['q1', 'q2']}), encoding='utf-8')
        self.run_dir = self.root / 'run'

    def invoke(self, argv):
        with patch('sys.argv', ['p3', *argv]), contextlib.redirect_stdout(io.StringIO()):
            cli.main()

    def test_draft_cli_rejects_gold_and_inventory_with_answer_fields_before_creating_run(self):
        gold = self.root / 'gold.json'
        gold.write_text(json.dumps({'q1': ['q2']}), encoding='utf-8')
        with self.assertRaises(SystemExit):
            self.invoke(['draft', '--root', str(self.root), '--run-dir', str(self.run_dir),
                         '--inventory', str(self.inventory), '--settings', str(self.settings),
                         '--count', '1', '--seed', '17', '--gold', str(gold)])
        self.assertFalse(self.run_dir.exists())
        self.inventory.write_text(json.dumps({'query_ids': ['q1'], 'gold': {'q1': ['q2']}}), encoding='utf-8')
        with self.assertRaises(SystemExit):
            self.invoke(['draft', '--root', str(self.root), '--run-dir', str(self.run_dir),
                         '--inventory', str(self.inventory), '--settings', str(self.settings),
                         '--count', '1', '--seed', '17'])
        self.assertFalse(self.run_dir.exists())

    def test_default_run_command_remains_blocked_without_admission(self):
        clean = self.root / 'inventory-clean.json'
        clean.write_text(json.dumps({'query_ids': ['q1', 'q2']}), encoding='utf-8')
        self.invoke(['draft', '--root', str(self.root), '--run-dir', str(self.run_dir),
                     '--inventory', str(clean), '--settings', str(self.settings), '--count', '1', '--seed', '17'])
        with self.assertRaisesRegex(Exception, 'P3 BLOCKED'):
            self.invoke(['run', '--root', str(self.root), '--run-dir', str(self.run_dir)])
        manifest = core.load_manifest(self.run_dir)
        self.assertTrue(all(not (self.run_dir / 'jobs' / j['job_id'] / 'admission.json').exists()
                            for j in manifest['jobs']))

    def test_gold_is_read_only_evaluation_input_and_does_not_finalize_unsubmitted_jobs(self):
        self.invoke(['draft', '--root', str(self.root), '--run-dir', str(self.run_dir),
                     '--inventory', str(self.inventory), '--settings', str(self.settings), '--count', '1', '--seed', '17'])
        gold = self.root / 'gold.json'
        gold.write_text(json.dumps({'q1': ['q2']}), encoding='utf-8')
        output = io.StringIO()
        with patch('sys.argv', ['p3', 'evaluate', '--root', str(self.root), '--run-dir', str(self.run_dir),
                                '--gold', str(gold)]), contextlib.redirect_stdout(output):
            cli.main()
        evaluated = json.loads(output.getvalue())
        for arm in evaluated['arms'].values():
            self.assertIsNone(arm['final_micro'])
            self.assertEqual(arm['status_counts']['planned'], 1)
            self.assertTrue(arm['full_denominator'])
        self.assertFalse(evaluated['paired']['superiority_claim_allowed'])


if __name__ == '__main__':
    unittest.main()
