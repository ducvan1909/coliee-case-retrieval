"""Independent behavior checks for the isolated CM4 no-review experiment."""
from hashlib import sha256
from pathlib import Path
import unittest

from pipeline_v2.experiments.cm4_no_review.core import (
    case_top5, score_pool, snapshot_survey, retrieval_branches, reason_provenance,
)
from pipeline_v2.agent_harness.contracts import HarnessError

ROOT = Path(__file__).resolve().parents[4]
HISTORICAL_SURVEY = ROOT / "cache/cm4-survey-budget-final-20261125"
HAS_HISTORICAL_SURVEY = (HISTORICAL_SURVEY / "plan.json").is_file() and (
    HISTORICAL_SURVEY / "session/events.sqlite3").is_file()


def digest(value):
    return sha256(value).hexdigest()


class CoreAcceptanceTests(unittest.TestCase):
    def passage(self, case, text, start, score, hit_ref=None):
        raw = text.encode("utf-8")
        return {
            "case_id": case,
            "source_hash": digest(raw),
            "span_bytes": [0, len(raw)],
            "open_ref": {"case_id": case, "source_hash": digest(raw), "passage_ids": [case]},
            "hit_ref": hit_ref or f"{case}-{start}",
            "score": score,
        }

    @unittest.skipUnless(HAS_HISTORICAL_SURVEY, "local historical survey artifact is not present")
    def test_real_snapshot_is_first_completed_survey_and_preserves_58_frozen_permits(self):
        snapshot = snapshot_survey(
            ROOT, HISTORICAL_SURVEY)

        self.assertEqual(snapshot["query_case"], "021095.txt")
        self.assertEqual(snapshot["closure_seq"], 557)
        self.assertEqual(len(snapshot["closure"]["permits"]), 58)
        self.assertEqual(snapshot["survey_usage"]["requests"], 142)
        self.assertEqual(snapshot["survey_usage"]["replies"], 142)
        self.assertEqual(snapshot["survey_usage"]["known_input_tokens"], 794926)
        self.assertEqual(snapshot["survey_usage"]["known_output_tokens"], 27818)
        reasons = [permit["decision"]["reason"]
                   for permit in snapshot["closure"]["permits"].values()]
        self.assertTrue(all(reason.strip() for reason in reasons))
        self.assertEqual(reasons, [permit["decision"]["requested_args"]["reason"]
                                   for permit in snapshot["closure"]["permits"].values()])
        self.assertEqual(len(set(reasons)), 55)
        self.assertEqual(sum(reason == permit["query_text"]
                             for reason, permit in zip(reasons, snapshot["closure"]["permits"].values())), 0)
        branch_counts = {len(retrieval_branches(permit))
                         for permit in snapshot["closure"]["permits"].values()}
        self.assertEqual(branch_counts, {2})

    def test_reason_is_exact_survey_decision_and_dual_adds_only_locked_query(self):
        reason = "model explanation, verbatim"
        source_query = "source proposition\nsource citation"
        permit = {"query_text": source_query, "query_sha256": digest(source_query.encode()),
                  "decision": {"reason": reason, "requested_args": {"reason": reason},
                               "proposition": {"text": "source proposition"},
                               "a_supports": [{"role": "citation", "text": "source citation"}]}}

        self.assertEqual(retrieval_branches(permit), {"reason": reason, "source": source_query})
        provenance = reason_provenance(permit)
        self.assertEqual(provenance["reason_origin"], "survey_model_decision.reason")
        self.assertEqual(provenance["evidence_kind"], "model_explanation_not_raw_source_or_gold")
        self.assertEqual(provenance["reason_sha256"], digest(reason.encode()))

    def test_identical_reason_and_locked_query_collapse_to_one_search_vote(self):
        text = "same exact text"
        permit = {"query_text": text, "query_sha256": digest(text.encode()),
                  "decision": {"reason": text, "requested_args": {"reason": text},
                               "proposition": {"text": text}, "a_supports": []}}

        self.assertEqual(retrieval_branches(permit), {"reason": text})

    def test_missing_or_changed_reason_does_not_trigger_source_only_fallback(self):
        text = "source query"
        for reason, requested in (("", ""), ("new generated phrasing", "old survey reason")):
            permit = {"query_text": text, "query_sha256": digest(text.encode()),
                      "decision": {"reason": reason, "requested_args": {"reason": requested},
                                   "proposition": {"text": text}, "a_supports": []}}
            with self.subTest(reason=reason, requested=requested):
                with self.assertRaises(HarnessError):
                    retrieval_branches(permit)

    def test_max_per_case_uses_every_scored_passage_and_returns_five_unique_cases(self):
        passages = []
        # A has many individually strong passages. A sum-based score would let it
        # swamp the other cases, while max-per-case keeps each case to one score.
        for i in range(11):
            passages.append({"case_id": "A", "score": 0.80 - i * 0.01,
                             "hit_ref": f"A-{i}", "source_hash": "a" * 64,
                             "span_bytes": [i, i + 1]})
        passages.extend([
            {"case_id": "B", "score": 0.90, "hit_ref": "B-1", "source_hash": "b" * 64,
             "span_bytes": [0, 1]},
            {"case_id": "C", "score": 0.89, "hit_ref": "C-1", "source_hash": "c" * 64,
             "span_bytes": [0, 1]},
            {"case_id": "D", "score": 0.88, "hit_ref": "D-1", "source_hash": "d" * 64,
             "span_bytes": [0, 1]},
            {"case_id": "E", "score": 0.87, "hit_ref": "E-1", "source_hash": "e" * 64,
             "span_bytes": [0, 1]},
            {"case_id": "F", "score": 0.86, "hit_ref": "F-1", "source_hash": "f" * 64,
             "span_bytes": [0, 1]},
            # G appears below passage position 10 but still beats A by its max.
            {"case_id": "G", "score": 0.85, "hit_ref": "G-1", "source_hash": "g" * 64,
             "span_bytes": [0, 1]},
        ])

        selected = case_top5(passages)

        self.assertEqual([row["case_id"] for row in selected], ["B", "C", "D", "E", "F"])
        self.assertEqual(len({row["case_id"] for row in selected}), 5)
        self.assertNotIn("A", [row["case_id"] for row in selected])
        # The full ranking still contains G, proving the function sees it even
        # though it would be outside a top-ten passage slice.
        self.assertEqual(case_top5(passages + [{"case_id": "H", "score": 0.84,
            "hit_ref": "H-1", "source_hash": "h" * 64, "span_bytes": [0, 1]}])[-1]["case_id"], "F")

    def test_case_top5_is_deterministic_for_ties_and_handles_empty_or_short_lists(self):
        rows = [
            {"case_id": "Z", "score": 0.5, "hit_ref": "z-1", "source_hash": "z" * 64,
             "span_bytes": [0, 1]},
            {"case_id": "B", "score": 0.5, "hit_ref": "b-2", "source_hash": "b" * 64,
             "span_bytes": [0, 1]},
            {"case_id": "B", "score": 0.5, "hit_ref": "b-1", "source_hash": "b" * 64,
             "span_bytes": [2, 3]},
        ]
        self.assertEqual([row["case_id"] for row in case_top5(rows)], ["B", "Z"])
        self.assertEqual(case_top5([]), [])
        self.assertEqual(len(case_top5(rows)), 2)

    def test_late_passage_can_win_its_case_even_when_outside_top_ten_passage_order(self):
        # This list is already in descending reranker order. Its first ten
        # passages belong to one case, followed by five distinct cases.
        passages = [
            {"case_id": "B", "score": 0.99 - i * 0.01, "hit_ref": f"B-{i}",
             "source_hash": "b" * 64, "span_bytes": [i, i + 1]}
            for i in range(11)
        ]
        passages.extend([
            {"case_id": case, "score": score, "hit_ref": f"{case}-1",
             "source_hash": f"{ord(case):064x}", "span_bytes": [0, 1]}
            for case, score in (("C", 0.88), ("D", 0.87), ("E", 0.86),
                                ("F", 0.85), ("G", 0.84))
        ])

        selected = case_top5(passages)

        self.assertEqual([row["case_id"] for row in selected], ["B", "C", "D", "E", "F"])
        self.assertEqual(selected[0]["score"], 0.99)

    def test_case_top5_rejects_nonfinite_score(self):
        with self.assertRaisesRegex(HarnessError, "Invalid reranker score"):
            case_top5([{"case_id": "B", "score": float("nan"), "hit_ref": "b",
                        "source_hash": "b" * 64, "span_bytes": [0, 1]}])

    def test_score_pool_keeps_both_branches_deduplicates_passage_and_reranks_with_same_source_query(self):
        query = "locked source query"
        raw = {"A": b"query source", "B": b"shared passage", "C": b"dual only passage"}
        shared = self.passage("B", "shared passage", 0, 0)
        dual = self.passage("C", "dual only passage", 0, 0)
        branches = {
            "reason": {"hits": [{"case_id": "B", "channels": {"bm25": shared}}]},
            "source": {"hits": [
                {"case_id": "B", "channels": {"bm25": shared}},
                {"case_id": "C", "channels": {"dense": dual}},
            ]},
        }
        rerank_calls = []

        def rerank(rerank_query, documents):
            rerank_calls.append((rerank_query, list(documents)))
            return [0.8, 0.7]

        result = score_pool(branches, query, raw.__getitem__, rerank, None)

        self.assertEqual(rerank_calls, [(query, ["shared passage", "dual only passage"])])
        self.assertEqual(result["rerank_query"], query)
        self.assertEqual(result["selected"][0]["case_id"], "B")
        self.assertIn("C", [row["case_id"] for row in result["selected"]])
        self.assertEqual(result["score_policy"], "max_passage_reranker_score")
        self.assertEqual(result["review_calls"], 0)
        self.assertEqual(len(result["scored_passages"]), 2)

    def test_score_pool_empty_and_fewer_than_five_case_results_stay_bounded(self):
        empty = score_pool({}, "query", lambda _: b"", lambda _q, docs: [], None)
        self.assertEqual(empty["selected"], [])
        self.assertEqual(empty["scored_passages"], [])

        lead = self.passage("B", "only lead", 0, 0)
        short = score_pool({"source": {"hits": [
            {"case_id": "B", "channels": {"lex": lead}}
        ]}}, "query", lambda _: b"only lead", lambda _q, docs: [0.2], None)
        self.assertEqual([row["case_id"] for row in short["selected"]], ["B"])

    def test_score_pool_rejects_incomplete_or_nonfinite_reranker_response(self):
        lead = self.passage("B", "only lead", 0, 0)
        branches = {"source": {"hits": [{"case_id": "B", "channels": {"lex": lead}}]}}
        with self.assertRaisesRegex(HarnessError, "score count differs"):
            score_pool(branches, "query", lambda _: b"only lead", lambda _q, _docs: [], None)
        with self.assertRaisesRegex(HarnessError, "Invalid reranker score"):
            score_pool(branches, "query", lambda _: b"only lead",
                       lambda _q, _docs: [float("inf")], None)


if __name__ == "__main__":
    unittest.main()
