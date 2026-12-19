"""Independent diagnostics for an R31 package with no observation producers."""
import csv, tempfile, unittest, json
from pathlib import Path
from pipeline_v2.experiments.cm4_r31_observation.core import inspect
from .fixture import create_fixture

class MissingCaptureTests(unittest.TestCase):
    def test_missing_capture_is_incomplete_and_reports_each_top10_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest=create_fixture(Path(tmp)/'input'); out=Path(tmp)/'output'
            summary=inspect(manifest,out)
            self.assertEqual(summary['status'],'INCOMPLETE')
            self.assertEqual(summary['observations_built'],0)
            self.assertEqual(summary['expected_observations'],102)
            with (out/'MISSING.csv').open(encoding='utf-8') as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual(len(rows),1020)
            self.assertEqual({r['variant'] for r in rows},{'BASELINE','CONTEXT'})
            self.assertEqual({r['layer'] for r in rows},{'capture','comparison_lineage'})
            layers=json.loads((out/'LAYER_MATRIX.json').read_text(encoding='utf-8'))
            self.assertFalse(layers['review_ready'])
            self.assertEqual(layers['read_permissions']['grants'],[])
            self.assertEqual(len(layers['validations']),102)

if __name__=='__main__':unittest.main()
