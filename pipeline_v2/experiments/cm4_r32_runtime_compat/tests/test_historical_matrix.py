"""CLI-level regression over all approved historical runtime trees."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[4]
METADATA = Path(os.environ.get("CM4_R32_METADATA_ROOT", str(REPO))).resolve()
AUDIT = METADATA / "pipeline_v2/reviews/cm4_r32b2_ag_verification_20261220/CODE_PIN_AUDIT.json"


@unittest.skipUnless(AUDIT.is_file(), "approved external metadata audit is unavailable")
class HistoricalMatrixTests(unittest.TestCase):
    def test_unreviewed_guard_requirements_cannot_report_full_pass(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "matrix.json"
            proc = subprocess.run(
                [sys.executable, "-m", "pipeline_v2.experiments.cm4_r32_runtime_compat",
                 "--repo", str(REPO), "--metadata-root", str(METADATA), "--audit", str(AUDIT),
                 "--output", str(output)],
                cwd=REPO, capture_output=True, text=True, timeout=180,
            )
            self.assertNotEqual(proc.returncode, 0, proc.stdout)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "BLOCKED")
        results = report["runtime_results"]
        self.assertEqual(len(results), 3)
        self.assertTrue(all(row["status"] == "BLOCKED_MISSING_MANDATORY_GUARD" for row in results))
        # Each exact runtime Engine allows a clean receipt to mark refs delivered
        # although final fitting removed all excerpts from the wire payload.
        for row in results:
            behavior = row["probe"]["behavioral_probes"][0]
            self.assertEqual(behavior["status"], "FAIL")
            self.assertEqual(behavior["canonical_excerpt_count"], 4)
            self.assertEqual(behavior["wire_excerpt_count"], 0)
            self.assertEqual(behavior["receipt_status"], "success")
            self.assertIsNone(behavior["receipt_telemetry_error"])
            self.assertEqual(behavior["new_delivered_count"], 4)
            self.assertEqual(len(behavior["new_delivered_refs"]), 4)
            self.assertEqual(row["filesystem"]["matched"], row["filesystem"]["total"])
            self.assertEqual(row["filesystem_after_probe"]["matched"], row["filesystem_after_probe"]["total"])
            self.assertEqual(row["probe"]["import_errors"], [])
            self.assertTrue(all(item["runtime_source_match"] for item in row["probe"]["imports"]))
            self.assertTrue(all(plan["git"]["matched"] == plan["git"]["total"] for plan in row["plans"]))


if __name__ == "__main__":
    unittest.main()
