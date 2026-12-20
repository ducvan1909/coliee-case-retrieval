"""Independent offline CLI matrix over the three historical runtime trees."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[4]


class DeliveryMatrixTests(unittest.TestCase):
    def test_all_historical_engines_positive_and_fault_matrix(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "matrix.json"
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "pipeline_v2.experiments.cm4_r32_runtime_compat.delivery_cli",
                 "--repo", str(REPO), "--output", str(output)], cwd=REPO,
                capture_output=True, text=True, timeout=180)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            report = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "PROTOTYPE_GUARD_VERIFIED")
        self.assertEqual(report["operational_status"], "BLOCKED_NOT_CERTIFIED")
        self.assertEqual(report["real_provider_requests"], 0)
        self.assertEqual(report["real_retrieval_calls"], 0)
        self.assertEqual(len(report["runtime_results"]), 3)
        expected_modes = {
            "original_fitter", "original_input_policy_frozen", "original_structured",
            "success_restore", "frozen_structured_mismatch", "drop_all", "drop_one", "wrong_source", "wrong_alias",
            "span_truncation", "payload_mutation", "stale_receipt", "provider_error",
            "timeout", "crash_resume", "direct_reply", "recovery_reply", "direct_transport",
            "direct_fallback", "schema_mutation", "receipt_action_mutation", "receipt_usage_mutation",
        }
        no_transport = {"drop_all", "drop_one", "wrong_source", "wrong_alias", "span_truncation",
                        "payload_mutation", "direct_reply", "recovery_reply", "direct_transport",
                        "direct_fallback", "schema_mutation", "frozen_structured_mismatch"}
        for runtime in report["runtime_results"]:
            self.assertEqual(runtime["filesystem_before"]["matched"], runtime["filesystem_before"]["total"])
            self.assertEqual(runtime["filesystem_after"]["matched"], runtime["filesystem_after"]["total"])
            for regression in runtime["probe"]["native_guard_regressions"]:
                with self.subTest(runtime=runtime["revision"], regression=regression["name"]):
                    self.assertEqual(regression["status"], "PASS")
                    self.assertEqual(regression["skipped"], 0)
                    self.assertEqual(regression["failures"], 0)
                    self.assertEqual(regression["errors"], 0)
            probes = {row["mode"]: row for row in runtime["probe"]["probes"]}
            self.assertEqual(set(probes), expected_modes)
            positive = probes["original_fitter"]
            self.assertEqual(positive["status"], "PASS")
            self.assertEqual(positive["canonical_count"], 4)
            self.assertEqual(len(positive["new_delivered_refs"]), 4)
            self.assertEqual(positive["restored_delivered_refs"], positive["new_delivered_refs"])
            for mode in ("original_fitter", "original_input_policy_frozen", "original_structured", "success_restore"):
                self.assertEqual(probes[mode]["status"], "PASS")
                self.assertEqual(len(probes[mode]["new_delivered_refs"]), 4)
                self.assertEqual(probes[mode]["restored_delivered_refs"], probes[mode]["new_delivered_refs"])
                self.assertEqual(probes[mode]["mock_network_calls"], 1)
                self.assertTrue(probes[mode]["coverage_verified"])
                self.assertTrue(probes[mode]["progress_verified"])
                self.assertEqual(probes[mode]["context_after_sha256"], probes[mode]["context_restored_sha256"])
            for mode, row in probes.items():
                with self.subTest(runtime=runtime["revision"], mode=mode):
                    self.assertEqual(row["status"], "PASS")
                    if mode not in {"original_fitter", "original_input_policy_frozen", "original_structured", "success_restore"}:
                        self.assertEqual(row["new_delivered_refs"], [])
                        self.assertEqual(row["restored_delivered_refs"], [])
                        self.assertTrue(row["coverage_verified"])
                        self.assertTrue(row["progress_verified"])
                        self.assertEqual(row["context_before_sha256"], row["context_after_sha256"])
                        self.assertEqual(row["context_after_sha256"], row["context_restored_sha256"])
                    self.assertEqual(row["mock_network_calls"], 0 if mode in no_transport else 1)
            self.assertTrue(probes["crash_resume"]["retry_error"].startswith("GuardBlocked:"))


if __name__ == "__main__":
    unittest.main()
