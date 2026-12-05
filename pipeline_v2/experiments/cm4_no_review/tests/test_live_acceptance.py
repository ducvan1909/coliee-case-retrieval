"""Paired orchestration checks using fake local indexes and fake providers."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.cm4_no_review import live
from pipeline_v2.experiments.cm4_no_review.core import VERSION, BRANCH_POLICY, snapshot_survey, digest, retrieval_branches
from pipeline_v2.full_search.hybrid import POLICY
from pipeline_v2.agent_harness.contracts import encode

ROOT = Path(__file__).resolve().parents[4]
HISTORICAL_SURVEY = ROOT / "cache/cm4-survey-budget-final-20261125"
HAS_HISTORICAL_SURVEY = (HISTORICAL_SURVEY / "plan.json").is_file() and (
    HISTORICAL_SURVEY / "session/events.sqlite3").is_file()


class ForbiddenController:
    def __init__(self, *_args, **_kwargs):
        raise AssertionError("The reason and locked-source experiment must not construct a controller")


class FakeSparseSession:
    def __init__(self, _root):
        self.binding = {"manifest.json": "full-snapshot"}
        self.index_binding = {"manifest.json": "sparse-snapshot"}
        self.manifest = {"embedding_fingerprint": "embed-test", "collection": "collection-test",
                         "profile": {}}

    def close(self):
        pass


class FakeSources:
    def __init__(self, root, snapshot=None):
        self.root = Path(root)
        self.sources = {}

    def close(self):
        pass

    def search_case(self, candidate, query, *, limit):
        return {"hits": []}


class FakeHybrid:
    calls = []

    def __init__(self, root, directory, budget, *, expected_snapshot):
        self.expected_snapshot = expected_snapshot

    def search(self, query, query_case, limit, action_id):
        type(self).calls.append(query)
        prefix = {
            "model reason one": "P1",
            "model reason two": "P2",
            "query one primary legal test\ncitation one": "P1D",
        }[query]
        case_ids = [f"{prefix}-{i}" for i in range(1, 7)]
        hits = []
        for rank, case in enumerate(case_ids, 1):
            raw = case.encode()
            digest = sha256(raw).hexdigest()
            lead = {"case_id": case, "rank": rank, "score": 1 / rank,
                    "span_bytes": [0, len(raw)], "source_hash": digest,
                    "open_ref": {"case_id": case, "source_hash": digest,
                                 "passage_ids": [f"passage-{case}"]}}
            hits.append({"case_id": case, "rank": rank, "score": 1 / rank,
                         "channels": {"passage_bm25": lead}})
        return {"status": "ok", "execution_mode": "real_query", "policy": POLICY,
                "query_case": query_case, "query_sha256": sha256(query.encode()).hexdigest(),
                "hits": hits, "channels": {"case_bm25": [], "passage_bm25": [], "dense_passage": []},
                "model_requests": 1, "request_id": f"request-{action_id}",
                "query_vector": {}, "embedding_fingerprint": "embed-test",
                "full_manifest_sha256": "full-snapshot", "sparse_manifest_sha256": "sparse-snapshot",
                "collection": "collection-test", "coverage": {}, "timings": {}}

    def usage(self):
        return {"admitted": len(type(self).calls), "completed": len(type(self).calls)}

    def close(self):
        pass


class FakeReranker:
    calls = 0
    queries = []

    def __init__(self, *_args):
        pass

    def __call__(self, query, documents):
        type(self).calls += 1
        type(self).queries.append(query)
        return [0.99 if document.startswith("P1D") or document.startswith("P2D")
                else 0.80 - i * 0.01 for i, document in enumerate(documents)]

    def usage(self):
        return {"admitted": type(self).calls, "completed": type(self).calls}


class LiveAcceptanceTests(unittest.TestCase):
    def setUp(self):
        FakeHybrid.calls = []
        FakeReranker.calls = 0
        FakeReranker.queries = []

    def prepared(self, root):
        cases_dir = root / "data" / "task1_train_files_2026" / "cases"
        cases_dir.mkdir(parents=True)
        for num in (1, 2):
            for suffix in ("", "D"):
                for i in range(1, 7):
                    case = f"P{num}{suffix}-{i}"
                    (cases_dir / case).write_bytes(case.encode())
        permits = {}
        for key, reason, text, primary, supports in (
                ("P1", "model reason one", "query one primary legal test\ncitation one",
                 "query one primary legal test", [{"role": "citation", "text": "citation one"}]),
                ("P2", "model reason two", "model reason two", "model reason two", [])):
            permits[key] = {"query_text": text, "query_sha256": sha256(text.encode()).hexdigest(),
                            "decision": {"status": "approved", "source_hash": sha256(b"query").hexdigest(),
                                         "proposition": {"text": primary,
                                                         "span_bytes": [0, len(primary.encode())]},
                                         "a_supports": supports, "reason": reason,
                                         "requested_args": {"reason": reason}}}
        survey = {"query_case": "A.txt", "source_sha256": "unused",
                  "settings": {"tokenizer_dir": "tokenizer", "embedding_budget": {
                      "max_requests": 99, "max_input_tokens": 9999}},
                  "survey_usage": {"requests": 2, "replies": 2, "known_input_tokens": 20},
                  "closure": {"permits": permits}}
        actual = {"full_manifest_sha256": "full-snapshot", "sparse_manifest_sha256": "sparse-snapshot",
                  "embedding_fingerprint": "embed-test", "collection": "collection-test"}
        checks = []
        for key, permit in permits.items():
            with patch.object(live, "embedding_query_budget", return_value={"accepted": True}):
                branches = live.branch_check(permit, {})
            checks.append({"source_need_ref": key, "branches": branches})
        plan = {"root": str(root), "expected_snapshot": actual, "checks": checks,
                "branch_policy": BRANCH_POLICY,
                "pool_limit": 50, "final_score": "max_passage_reranker_score",
                "reranker_function_id": "fu-test"}
        run_dir = root / "run"
        run_dir.mkdir()
        return run_dir, plan, survey

    def patches(self, plan, survey):
        source_map = {f"P{num}{suffix}-{i}": f"P{num}{suffix}-{i}".encode()
                      for num in (1, 2) for suffix in ("", "D") for i in range(1, 7)}

        def make_sources(root, snapshot=None):
            value = FakeSources(root, snapshot)
            value.sources = {case: sha256(raw).hexdigest() for case, raw in source_map.items()}
            return value

        return [
            patch.object(live, "load_prepared", return_value=(plan, survey)),
            patch.object(live, "SparseSession", FakeSparseSession),
            patch.object(live, "SourceToolsSession", make_sources),
            patch.object(live, "ModalQwenTransport", ForbiddenController, create=True),
            patch.object(live, "HybridSearch", FakeHybrid),
            patch.object(live, "ModalReranker", FakeReranker),
            patch.object(live, "embedding_query_budget", return_value={"accepted": True}),
            patch.object(live, "observation", side_effect=lambda result, _need: type("O", (), {"observation": result})()),
        ]

    def test_run_executes_paired_modes_shares_source_search_and_resume_adds_no_calls(self):
        with TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            run_dir, plan, survey = self.prepared(root)
            with self.enter_patches(self.patches(plan, survey)):
                first = live.run(run_dir)
                retrieval_count = len(FakeHybrid.calls)
                rerank_count = FakeReranker.calls

                self.assertEqual(first["status"], "complete")
                self.assertEqual(first["modes"]["single"]["completed_queries"], 2)
                self.assertEqual(first["modes"]["dual"]["completed_queries"], 2)
                self.assertIsNotNone(first["modes"]["single"]["prediction"])
                self.assertIsNotNone(first["modes"]["dual"]["prediction"])
                self.assertGreater(len(first["modes"]["single"]["prediction"]), 5)
                self.assertGreater(len(first["modes"]["dual"]["prediction"]), 5)
                self.assertEqual(first["modes"]["single"]["logical_usage"]["retrieval_branches"], 2)
                # P1 adds the locked raw source to the reason branch. P2 has
                # reason equal to source, so it gets one branch and one vote.
                self.assertEqual(first["modes"]["dual"]["logical_usage"]["retrieval_branches"], 3)
                self.assertEqual(first["modes"]["single"]["logical_usage"]["issue_rewrites"], 0)
                self.assertEqual(first["modes"]["dual"]["logical_usage"]["issue_rewrites"], 0)
                self.assertEqual(first["controller_usage"], {"requests": 0, "input_tokens": 0, "output_tokens": 0})
                self.assertEqual(first["rewrite_usage"]["admitted"], 0)
                self.assertEqual(FakeReranker.queries,
                                 [permit["query_text"] for permit in survey["closure"]["permits"].values()
                                  for _mode in ("single", "dual")])
                self.assertTrue(any(case.endswith("D-1") for case in first["modes"]["dual"]["prediction"]))
                self.assertFalse(any(case.endswith("D-1") for case in first["modes"]["single"]["prediction"]))
                stored = [json.loads(path.read_bytes())["value"]
                          for path in (run_dir / "queries").rglob("result.json")]
                self.assertTrue(stored)
                self.assertTrue(all(value["review_calls"] == 0 for value in stored))
                self.assertFalse((run_dir / "rewrites").exists())

                second = live.run(run_dir)

            self.assertEqual(second["status"], "complete")
            self.assertEqual(len(FakeHybrid.calls), retrieval_count)
            self.assertEqual(FakeReranker.calls, rerank_count)

    def test_max_queries_returns_partial_predictions_and_later_resume_completes(self):
        with TemporaryDirectory(dir=Path.cwd()) as temp:
            root = Path(temp)
            run_dir, plan, survey = self.prepared(root)
            with self.enter_patches(self.patches(plan, survey)):
                partial = live.run(run_dir, max_queries=1)
                self.assertEqual(partial["status"], "partial")
                for mode in ("single", "dual"):
                    self.assertEqual(partial["modes"][mode]["status"], "partial")
                    self.assertIsNone(partial["modes"][mode]["prediction"])
                    self.assertTrue(partial["modes"][mode]["partial_prediction"])

                complete = live.run(run_dir)

            self.assertEqual(complete["status"], "complete")
            self.assertTrue(all(row["prediction"] is not None
                                for row in complete["modes"].values()))

    @unittest.skipUnless(HAS_HISTORICAL_SURVEY, "local historical survey artifact is not present")
    def test_modified_pool_or_reranker_plan_is_rejected_before_run(self):
        root = ROOT
        survey = snapshot_survey(root, HISTORICAL_SURVEY)
        for field, changed in (("pool_limit", 49), ("reranker_function_id", "fu-changed"),
                               ("branch_policy", "old_model_rewrite_policy")):
            with self.subTest(field=field), TemporaryDirectory(dir=Path.cwd()) as temp:
                run_dir = Path(temp)
                (run_dir / "survey.json").write_bytes(encode(survey))
                plan = {"version": VERSION, "binding": live.binding(),
                        "survey_sha256": fingerprint(survey), "root": str(root),
                        "pool_limit": 50, "reranker_function_id": "fu-test",
                        "branch_policy": BRANCH_POLICY}
                raw_plan = encode(plan)
                (run_dir / "plan.json").write_bytes(raw_plan)
                (run_dir / "plan.sha256.json").write_bytes(encode({"sha256": digest(raw_plan)}))
                live.load_prepared(run_dir)

                plan[field] = changed
                (run_dir / "plan.json").write_bytes(encode(plan))

                with self.assertRaisesRegex(HarnessError, "Prepared plan bytes changed"):
                    live.load_prepared(run_dir)

    @unittest.skipUnless(HAS_HISTORICAL_SURVEY, "local historical survey artifact is not present")
    def test_old_rewrite_plan_version_is_rejected_before_any_provider_setup(self):
        with TemporaryDirectory(dir=Path.cwd()) as temp:
            run_dir = Path(temp)
            (run_dir / "survey.json").write_bytes(encode({}))
            plan = {"version": "cm4-no-review-paired-verbatim-v2", "binding": live.binding()}
            plan_bytes = encode(plan)
            (run_dir / "plan.json").write_bytes(plan_bytes)
            (run_dir / "plan.sha256.json").write_bytes(encode({"sha256": digest(plan_bytes)}))

            with self.assertRaisesRegex(HarnessError, "Prepared code binding changed"):
                live.load_prepared(run_dir)

    @unittest.skipUnless(HAS_HISTORICAL_SURVEY, "local historical survey artifact is not present")
    def test_mutated_frozen_reason_or_source_case_fails_before_provider_setup(self):
        survey = snapshot_survey(ROOT, HISTORICAL_SURVEY)
        for mutation in ("reason", "source"):
            with self.subTest(mutation=mutation), TemporaryDirectory(dir=Path.cwd()) as temp:
                root = Path(temp)
                source_dir = root / "data/task1_train_files_2026/cases"
                source_dir.mkdir(parents=True)
                source = ROOT / "data/task1_train_files_2026/cases/021095.txt"
                (source_dir / "021095.txt").write_bytes(source.read_bytes())
                local_survey = json.loads(encode(survey))
                local_survey["survey_run"] = str(HISTORICAL_SURVEY)
                local_survey["settings"]["root"] = str(root)
                first_key = next(iter(local_survey["closure"]["permits"]))
                if mutation == "reason":
                    decision = local_survey["closure"]["permits"][first_key]["decision"]
                    decision["reason"] += " changed"
                else:
                    (source_dir / "021095.txt").write_bytes(source.read_bytes() + b" changed")
                (root / "survey.json").write_bytes(encode(local_survey))
                plan = {"version": VERSION, "binding": live.binding(),
                        "branch_policy": BRANCH_POLICY, "root": str(root),
                        "survey_sha256": fingerprint(survey)}
                plan_bytes = encode(plan)
                (root / "plan.json").write_bytes(plan_bytes)
                (root / "plan.sha256.json").write_bytes(encode({"sha256": digest(plan_bytes)}))

                with self.assertRaises(HarnessError):
                    live.load_prepared(root)

    @unittest.skipUnless(HAS_HISTORICAL_SURVEY, "local historical survey artifact is not present")
    def test_prepare_checks_real_reason_branches_without_creating_controller(self):
        root = ROOT
        target = None
        with TemporaryDirectory(dir=Path.cwd()) as temp:
            target = Path(temp) / "prepared"
            patches = [
                patch.object(live, "SparseSession", FakeSparseSession),
                patch.object(live, "SourceToolsSession", FakeSources),
                patch.object(live, "embedding_query_budget", return_value={"accepted": True}),
                patch.object(live, "ModalQwenTransport", ForbiddenController, create=True),
            ]
            with self.enter_patches(patches):
                result = live.prepare(root, HISTORICAL_SURVEY, target, "fu-test")

            self.assertEqual(result["permits"], 58)
            self.assertEqual(result["provider_calls"], 0)
            plan = json.loads((target / "plan.json").read_bytes())
            self.assertEqual(plan["controller_requests"], 0)
            self.assertEqual(plan["branch_policy"], BRANCH_POLICY)
            branches = {row["source_need_ref"]: row["branches"] for row in plan["checks"]}
            self.assertEqual(len(branches), 58)
            self.assertTrue(all("reason" in item for item in branches.values()))
            self.assertTrue(all(item["reason"]["reason_origin"] == "survey_model_decision.reason"
                                for item in branches.values()))

    @staticmethod
    def enter_patches(patches):
        from contextlib import ExitStack
        stack = ExitStack()
        for item in patches:
            stack.enter_context(item)
        return stack


if __name__ == "__main__":
    unittest.main()
