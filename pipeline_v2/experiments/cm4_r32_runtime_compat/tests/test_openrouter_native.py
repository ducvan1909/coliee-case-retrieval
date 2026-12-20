"""Independent end-to-end checks at the native OpenRouter HTTP boundary.

The CLI runs the real frozen engines, durable transport and pinned tokenizer;
only the requests adapter is replaced with an in-process HTTP response fixture.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[4]
ASSETS = Path("E:/Git/coliee-case-retrieval")


class NativeOpenRouterBoundaryTests(unittest.TestCase):
    REQUIRED_MODES = {
        "metadata_mutation", "cross_session_recovery", "forged_timeout_success", "proof_loss_all", "fitter_loss",
        "fitter_loss_control", "success", "legitimate_merged",
        "pilot_profile", "drop_all", "drop_one", "wrong_source", "wrong_role",
        "merged_records", "body_mutation", "saved_method", "missing_proof", "stale_receipt",
        "502", "timeout", "malformed_model", "malformed", "before_intent", "after_intent", "after_attempt",
        "after_response", "before_commit", "recovery_unknown", "resume_response",
        "resume_before_commit",
    }

    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="r32b5-independent-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.output = Path(cls.temp.name) / "matrix.json"
        proc = subprocess.run(
            [sys.executable, "-X", "utf8", "-B", "-m",
             "pipeline_v2.experiments.cm4_r32_runtime_compat.openrouter_cli",
             "--repo", str(REPO), "--assets-root", str(ASSETS),
             "--output", str(cls.output)], cwd=REPO, capture_output=True,
            text=True, timeout=600,
        )
        # BLOCKED_NOT_CERTIFIED is the required operational status even when
        # offline protocol probes pass; the CLI consequently exits with 2.
        if proc.returncode not in (0, 2):
            raise AssertionError(f"native matrix process failed: {proc.stdout}\n{proc.stderr}")
        cls.report = json.loads(cls.output.read_text(encoding="utf-8"))

    def test_three_snapshots_run_actual_native_path_without_provider_calls(self):
        report = self.report
        self.assertEqual(report["status"], "BLOCKED_NOT_CERTIFIED")
        self.assertEqual(report["technical_status"], "OFFLINE_MATRIX_VERIFIED")
        self.assertEqual(report["operational_status"], "BLOCKED_WAITING_AG")
        self.assertEqual(report["mandatory_unknown"], [])
        self.assertTrue(report["metadata_unchanged"])
        self.assertEqual(report["real_provider_requests"], 0)
        self.assertEqual(report["real_provider_tokens"], 0)
        self.assertEqual(report["real_retrieval_calls"], 0)
        self.assertEqual(len(report["runtime_results"]), 3)
        for runtime in report["runtime_results"]:
            with self.subTest(revision=runtime["revision"]):
                for side in ("filesystem_before", "filesystem_after"):
                    self.assertGreater(runtime[side]["total"], 0)
                    self.assertEqual(runtime[side]["matched"], runtime[side]["total"])
                    self.assertEqual(runtime[side]["missing"], 0)
                    self.assertEqual(runtime[side]["mismatched"], 0)
                self.assertEqual(runtime["probe"]["tokenizer"], "PINNED_NATIVE")
                self.assertEqual(runtime["probe"]["status"], "OFFLINE_MATRIX_VERIFIED")
                self.assertEqual(runtime["probe"]["operational_status"], "BLOCKED_NOT_CERTIFIED")
                self.assertEqual(runtime["probe"]["recovery_status"], "OFFLINE_RESTART_VERIFIED")
                self.assertEqual(runtime["profile_evidence"]["status"], "HISTORICAL_PLAN_VERIFIED")
                self.assertIsNone(runtime["profile_evidence"]["effective_controller"]["transport"].get("max_cost_usd"))
                modes = {row["mode"] for row in runtime["probe"]["probes"]}
                self.assertEqual(modes, self.REQUIRED_MODES,
                                 "every frozen snapshot must cover the same required HTTP and recovery cases")

    def test_valid_delivery_binds_actual_http_attempt_and_native_receipt(self):
        for runtime in self.report["runtime_results"]:
            with self.subTest(revision=runtime["revision"]):
                probes = {row["mode"]: row for row in runtime["probe"]["probes"]}
                for mode in ("success", "legitimate_merged", "fitter_loss_control", "pilot_profile", "saved_method"):
                    row = probes[mode]
                    self.assertEqual(row["status"], "PASS")
                    self.assertEqual(row["http_calls"], 1)
                    self.assertTrue(row["delivered_delta"])
                    self.assertEqual(row["success_proof_exists"], mode != "fitter_loss_control")
                    if mode == "pilot_profile":
                        proof = row["http_proofs"][0]
                        provider = json.loads(proof["raw_http_body"])["provider"]
                        self.assertNotIn("max_price", provider)
                    self.assertTrue(row["native_receipts"])
                    self.assertEqual(row["native_receipt_status"], "success")
                direct = probes["missing_proof"]
                self.assertEqual(direct["status"], "PASS")
                self.assertEqual(direct["http_calls"], 0)
                self.assertFalse(direct["delivered_delta"])
                merged = probes["legitimate_merged"]
                self.assertTrue(merged["canonical_merged_windows"])
                self.assertEqual(merged["native_receipt_status"], "success")

    def test_bad_binding_or_unknown_outcome_never_retries_or_delivers(self):
        blocked = ("metadata_mutation", "cross_session_recovery", "forged_timeout_success", "proof_loss_all", "fitter_loss", "drop_all", "drop_one", "wrong_source", "wrong_role", "merged_records",
                   "body_mutation", "stale_receipt", "502", "timeout", "malformed",
                   "before_intent", "after_intent", "after_attempt", "after_response",
                   "before_commit", "recovery_unknown")
        for runtime in self.report["runtime_results"]:
            probes = {row["mode"]: row for row in runtime["probe"]["probes"]}
            self.assertTrue(set(blocked) <= set(probes))
            for mode in blocked:
                row = probes[mode]
                with self.subTest(revision=runtime["revision"], mode=mode):
                    self.assertEqual(row["status"], "PASS")
                    self.assertFalse(row["delivered_delta"])
                    self.assertLessEqual(row["http_calls"], 1)
                    if mode in ("timeout", "after_response", "recovery_unknown"):
                        self.assertIn("UNKNOWN", row["accounting"])
                        self.assertTrue(row["retry_error"])
                        self.assertIn("UNKNOWN", row["retry_error"])
                    if mode in ("after_intent", "after_attempt", "before_commit"):
                        self.assertTrue(row["retry_error"])
                        self.assertIn("UNKNOWN", row["retry_error"])
                    if mode in ("drop_all", "drop_one", "wrong_source", "wrong_role", "merged_records",
                                "body_mutation", "before_intent", "after_intent", "proof_loss_all", "fitter_loss"):
                        self.assertEqual(row["http_calls"], 0)
                    self.assertTrue(row["cost_summary"])
            forged = probes["forged_timeout_success"]
            self.assertEqual(forged["http_calls"], 1)
            self.assertFalse(forged["success_proof_exists"])
            self.assertIn("UNKNOWN", forged["error"])

    def test_http_failures_and_rejected_model_action_keep_distinct_native_accounting(self):
        for runtime in self.report["runtime_results"]:
            probes = {row["mode"]: row for row in runtime["probe"]["probes"]}
            for mode in ("502", "timeout", "malformed"):
                row = probes[mode]
                with self.subTest(revision=runtime["revision"], mode=mode):
                    self.assertEqual(row["status"], "PASS")
                    self.assertEqual(row["http_calls"], 1)
                    self.assertFalse(row["delivered_delta"])
                    self.assertTrue(row["target_receipt"])
                    self.assertEqual(row["target_receipt"]["request_id"], row["native_receipts"][-1]["request_id"])
                    self.assertIn(row["target_receipt"]["status"], ("error", "unknown"))
                    self.assertTrue(row["cost_summary"])
            rejected = probes["malformed_model"]
            self.assertEqual(rejected["status"], "PASS")
            self.assertEqual(rejected["http_calls"], 1)
            self.assertTrue(rejected["delivered_delta"])
            self.assertEqual(rejected["target_receipt"]["status"], "malformed")
            self.assertEqual(rejected["target_receipt"]["request_id"], rejected["native_receipts"][-1]["request_id"])
            self.assertTrue(rejected["cost_summary"])

    def test_recovery_reloads_durable_http_proof_without_resending(self):
        self.assertIn("UNKNOWN", self.report["scope"])
        # In memory proofs from a prior process do not establish restart safety.
        self.assertEqual(self.report["scope"],
                         "Native HTTP simulation; historical body audit and historical refit UNKNOWN")
        for runtime in self.report["runtime_results"]:
            self.assertEqual(runtime["probe"]["recovery_status"], "OFFLINE_RESTART_VERIFIED")
            probes = {row["mode"]: row for row in runtime["probe"]["probes"]}
            for mode in ("resume_response", "resume_before_commit"):
                row = probes[mode]
                self.assertEqual(row["status"], "PASS")
                self.assertEqual(row["http_calls"], 1)
                self.assertTrue(row["delivered_delta"])
                self.assertEqual(row["native_receipt_status"], "success")
                self.assertTrue(row["target_receipt"])
                self.assertTrue(row["cost_summary"])
                self.assertTrue(row["recovered_proof_exists"])
                if mode == "resume_before_commit":
                    self.assertTrue(row["recovery_repeat_equal"])
                else:
                    self.assertIsNone(row["recovery_repeat_equal"])
                self.assertTrue(row["expected_canonical_new_refs"])
                self.assertTrue(set(row["expected_canonical_new_refs"]) <= set(row["delivered_delta"]))

            foreign = probes["cross_session_recovery"]
            self.assertEqual(foreign["status"], "PASS")
            self.assertFalse(foreign["delivered_delta"])
            self.assertFalse(foreign["recovered_proof_exists"])
            self.assertEqual(foreign["http_calls"], 1)
            mutated = probes["metadata_mutation"]
            self.assertEqual(mutated["status"], "PASS")
            self.assertEqual(mutated["http_calls"], 1)
            self.assertFalse(mutated["delivered_delta"])
            self.assertTrue(mutated["success_proof_exists"])
            self.assertTrue(mutated["target_in_flight"])
            self.assertIn("native transport metadata changed", mutated["error"])


if __name__ == "__main__":
    unittest.main()
