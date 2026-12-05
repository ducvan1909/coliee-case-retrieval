"""Offline evaluator checks for complete paired predictions and pre-gold freeze."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, encode, fingerprint
from pipeline_v2.experiments.cm4_no_review.core import case_top5
from pipeline_v2.experiments.cm4_no_review import evaluate


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode(value))


def make_result(selected, pool):
    passages = [
        {"case_id": case, "score": score, "hit_ref": f"{case}-hit",
         "source_hash": f"{ord(case[0]):064x}", "span_bytes": [0, 1],
         "open_ref": {"case_id": case, "source_hash": f"{ord(case[0]):064x}"}}
        for case, score in selected
    ]
    return {"selected": case_top5(passages), "scored_passages": passages, "rerank_pool": pool}


class EvaluatorAcceptanceTests(unittest.TestCase):
    def make_run(self, root, *, complete=True, mismatch=False):
        run = root / "run"
        permits = {"P1": {}, "P2": {}}
        write_json(run / "survey.json", {"query_case": "A.txt", "closure": {"permits": permits}})
        # The final prediction is the union of per-query selected cases, not the
        # result from whichever checkpoint happened to be written last.
        rows = {
            "single": {
                "P1": make_result([("A100", 0.9)], ["A100", "A200"]),
                "P2": make_result([("A200", 0.8)], ["A200", "A300"]),
            },
            "dual": {
                "P1": make_result([("A200", 0.95)], ["A100", "A200"]),
                "P2": make_result([("A300", 0.85)], ["A200", "A300"]),
            },
        }
        modes = {}
        for mode, permits_for_mode in rows.items():
            union = sorted({case for permit in permits_for_mode.values()
                            for case, _score in [(row["case_id"], row["score"])
                                                 for row in permit["selected"]]})
            modes[mode] = {"status": "complete" if complete else "partial",
                           "completed_queries": 2 if complete else 1,
                           "total_queries": 2,
                           "prediction": (union if complete else None),
                           "partial_prediction": union}
            for permit, value in permits_for_mode.items():
                location = run / "queries" / permit / mode
                request = {"permit": permit, "mode": mode}
                request_id = fingerprint(request)
                write_json(location / "admission.json", {"request": request, "request_id": request_id})
                if mismatch and mode == "dual" and permit == "P1":
                    modes[mode]["prediction"] = ["WRONG"]
                envelope = {"request_id": request_id, "value": value,
                            "value_sha256": fingerprint(value)}
                write_json(location / "result.json", envelope)
        write_json(run / "summary.json", {"status": "complete" if complete else "partial",
                                           "modes": modes})
        return run

    def test_freeze_requires_both_modes_complete_and_unions_all_permit_checkpoints(self):
        with TemporaryDirectory() as directory:
            run = self.make_run(Path(directory))

            frozen = evaluate.freeze(run)

            self.assertEqual(frozen["predictions"]["single"], ["A100", "A200"])
            self.assertEqual(frozen["predictions"]["dual"], ["A200", "A300"])
            self.assertEqual(frozen["total_queries"], 2)
            self.assertFalse(frozen["gold_read"])
            self.assertEqual(frozen["model_calls"], 0)

    def test_partial_summary_cannot_be_frozen(self):
        with TemporaryDirectory() as directory:
            run = self.make_run(Path(directory), complete=False)

            with self.assertRaisesRegex(HarnessError, "both modes complete"):
                evaluate.freeze(run)

    def test_summary_union_mismatch_cannot_be_frozen(self):
        with TemporaryDirectory() as directory:
            run = self.make_run(Path(directory), mismatch=True)

            with self.assertRaisesRegex(HarnessError, "Prediction differs from query checkpoints"):
                evaluate.freeze(run)

    def test_post_freeze_checkpoint_drift_is_rejected_before_labels_are_opened(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            run = self.make_run(root)
            frozen = evaluate.freeze(run)
            checkpoint = run / "queries" / "P1" / "single" / "result.json"
            envelope = json.loads(checkpoint.read_bytes())
            envelope["value"]["selected"][0]["score"] = 0.01
            checkpoint.write_bytes(encode(envelope))
            labels = root / evaluate.LABELS
            original_read_bytes = Path.read_bytes
            opened_gold = []

            def guarded_read_bytes(path):
                if path.resolve() == labels.resolve():
                    opened_gold.append(True)
                    raise AssertionError("gold labels read before frozen artifact validation")
                return original_read_bytes(path)

            with patch.object(Path, "read_bytes", guarded_read_bytes):
                with self.assertRaises(HarnessError):
                    evaluate.score(root, frozen)

            self.assertEqual(opened_gold, [])


if __name__ == "__main__":
    unittest.main()
