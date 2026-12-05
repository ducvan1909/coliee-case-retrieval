"""Canonical source closure and explicit archived source reconstruction, no providers."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import json,unittest
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
from pipeline_v2.compatibility.cm4_sources import source_bytes,restore_explicit

ROOT=Path(__file__).resolve().parents[4]
class SourceClosureTests(unittest.TestCase):
    def test_active_closure_excludes_retired_experiments_and_unrelated_sibling(self):
        names=source_closure(ROOT)
        self.assertIn('pipeline_v2/experiments/cm4_modal_runtime/compute/journal.py',names)
        self.assertIn('pipeline_v2/experiments/cm4_modal_runtime/worker_primitives.py',names)
        self.assertFalse(any('/cm4_gpu_schedule/' in n or '/cm4_citation_p3/' in n for n in names))
        self.assertNotIn('pipeline_v2/experiments/cm4_no_review/live.py',names)
    def test_archive_retains_exact_gw3_revisions_and_current_retired_bytes(self):
        plan=json.loads((ROOT/'cache/gw3/plan.json').read_bytes())
        count=0
        for oldpath,h in plan['bindings']['code'].items():
            normalized=oldpath.replace('\\','/')
            if '/cm4_gpu_schedule/' not in normalized:continue
            relative='pipeline_v2/'+normalized.split('/pipeline_v2/',1)[1]
            self.assertEqual(sha256(source_bytes(relative,h)).hexdigest(),h);count+=1
        self.assertEqual(count,9)
        with self.assertRaises(ValueError):source_bytes(relative,'0'*64)
    def test_explicit_restore_is_separate_new_tree_and_never_authorizes_execution(self):
        with TemporaryDirectory() as temp:
            dest=Path(temp)/'historical'
            result=restore_explicit(dest)
            self.assertFalse(result['execution_authorized'])
            self.assertEqual((dest/'pipeline_v2/experiments/cm4_gpu_schedule/core.py').read_bytes(),source_bytes('pipeline_v2/experiments/cm4_gpu_schedule/core.py'))
            with self.assertRaises(ValueError):restore_explicit(dest)

if __name__=='__main__':unittest.main()
