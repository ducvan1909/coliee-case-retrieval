"""Protocol acceptance for replaying frozen dual-search results through native CM4 review."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, ModelReply, TransportError, fingerprint
from pipeline_v2.experiments.cm4_no_review.evaluate import LABELS as SOURCE_LABELS
from pipeline_v2.experiments.cm4_review_replay import adapter, core, evaluate, live
from pipeline_v2.experiments.context_manager_v2 import passage_review, query_review
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import default_context
from pipeline_v2.agent_harness.ledger import Ledger


ROOT = Path(__file__).resolve().parents[4]
INPUT_RUN = ROOT / "cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125"
INPUT_FREEZE = ROOT / "pipeline_v2/reviews/cm4_no_review_20261125/eval-20261125-182822088-freeze.json"
HAS_INPUT = INPUT_RUN.is_dir() and INPUT_FREEZE.is_file()


def _has_scoring_field(value):
    hidden = {"score", "rank", "reranker_score", "rrf_contribution", "contributions"}
    if isinstance(value, dict):
        return any(key in hidden or _has_scoring_field(item) for key, item in value.items())
    if isinstance(value, list):
        return any(_has_scoring_field(item) for item in value)
    return False


def _branch(schema, name):
    return next(row for row in schema["anyOf"]
                if row["properties"]["action"].get("const") == name)


class LocalController:
    """A local scripted controller that creates genuine native request receipts."""
    instances = []

    def __init__(self, _tokenizer_dir, *, instructions, wait_seconds=None):
        self.__class__.instances.append(self)
        self.instructions = instructions
        self.prompt_fingerprint = fingerprint(["local-scripted-controller", instructions])
        self.tokenizer_fingerprint = fingerprint("synthetic-token-counter-v1")
        self.calls = []
        self.receipts = []
        self.last_call_id = None
        self.completed = {}
        self.query_order = []

    @staticmethod
    def count_tokens(payload):
        return 120 + len(payload) // 4

    def freeze_request(self, payload, schema, *, instructions, profile_id, policy_fingerprint):
        return {"profile_id": profile_id, "policy_fingerprint": policy_fingerprint,
                "instructions": instructions, "payload_sha256": sha256(payload).hexdigest(),
                "schema_sha256": fingerprint(schema), "input_tokens": self.count_tokens(payload),
                "output_token_cap": json.loads(payload).get("max_output_tokens", 1024)}

    def send_structured(self, payload, request_id, schema):
        return self._send(payload, request_id, schema)

    def send_frozen(self, payload, request_id, schema, spec):
        if spec["payload_sha256"] != sha256(payload).hexdigest() or spec["schema_sha256"] != fingerprint(schema):
            raise AssertionError("The runner changed an admitted frozen request")
        return self._send(payload, request_id, schema)

    def _send(self, payload, request_id, schema):
        body = json.loads(payload)
        action = self._choose(body, schema)
        self.calls.append({"request_id": request_id, "body": body, "action": action})
        self.last_call_id = f"local-controller-{len(self.calls)}"
        self.receipts.append({"request_id": request_id, "call_id": self.last_call_id,
                              "submission_attempted": True, "local_only": True})
        return ModelReply(action=json.dumps(action), input_tokens=self.count_tokens(payload),
                          output_tokens=12, latency_ms=0.0)

    def _choose(self, body, schema):
        available = {row["name"] for row in body.get("available_tools", [])}
        m6 = body.get("m6", {})
        context = m6.get("cm_context", {})
        query_id = m6.get("query_review", {}).get("query_id")
        if query_id is not None and query_id not in self.completed:
            self.completed[query_id] = set()
            self.query_order.append(query_id)

        # Exercise the native identity-only tool, with one selected and one rejected pair.
        identity = m6.get("identity_check")
        if identity is not None and "conclude_candidate" in available:
            roles = identity["roles"]
            seen = self.completed.setdefault(query_id, set())
            relation = "same_decision" if not seen else "different_decision"
            args = {"identity_relation": relation,
                    "reason": "Local protocol fixture records a bounded identity decision.",
                    "bridge": "The scripted route exercises the offered native identity fields.",
                    "a_refs": roles["a_refs"], "b_refs": roles["b_rule_refs"],
                    "identity_refs": roles["b_identity_refs"]}
            offered = _branch(schema, "conclude_candidate")["properties"]["args"]["properties"]
            if "citation_relation" in offered:
                args.pop("identity_relation")
                args.pop("bridge")
                args["citation_relation"] = "cites_B" if not seen else "cites_other"
            case = context.get("candidate_id")
            seen.add(case)
            return {"action": "conclude_candidate", "args": args}

        if "request_identity_check" in available:
            branch = _branch(schema, "request_identity_check")
            props = branch["properties"]["args"]["properties"]
            args = {key: [props[key]["items"]["enum"][0]]
                    for key in ("a_refs", "b_identity_refs", "b_rule_refs")}
            if "target_status" in props:
                args["target_status"] = "bound"
            return {"action": "request_identity_check", "args": args}

        # Review two actual candidates, then conclude the query with remaining candidates pending.
        if "conclude_search_query" in available and len(self.completed.get(query_id, ())) >= 2:
            return {"action": "conclude_search_query",
                    "args": {"reason": "The local fixture leaves unreviewed candidates explicitly pending."}}
        if "open_candidate_passages" in available:
            cards = m6.get("cm_page", {}).get("candidates", [])
            card = next((row for row in cards if not row.get("review_complete")), None)
            if card is not None:
                return {"action": "open_candidate_passages", "args": {"candidate_ref": card["candidate_ref"]}}
        if "finish_case_review" in available:
            return {"action": "finish_case_review", "args": {"reason": "complete_policy"}}
        raise AssertionError(f"No deterministic route for tools={sorted(available)}, context={context}")


class UnknownController(LocalController):
    instances = []

    def _send(self, payload, request_id, schema):
        self.calls.append({"request_id": request_id})
        self.receipts.append({"request_id": request_id, "call_id": "local-unknown",
                              "submission_attempted": True, "local_only": True})
        raise TransportError("synthetic unknown receipt", unknown=True)


@unittest.skipUnless(HAS_INPUT, "completed dual-search run and freeze are not present")
class ReplayIntegrationTests(unittest.TestCase):
    def setUp(self):
        LocalController.instances.clear()
        UnknownController.instances.clear()

    @contextmanager
    def controller(self, cls=LocalController):
        with patch.object(live, "ModalQwenTransport", cls):
            yield

    def prepare_run(self, run_dir, cls=LocalController):
        with self.controller(cls):
            result = live.prepare(ROOT, INPUT_RUN, INPUT_FREEZE, run_dir)
        return result

    def test_prepare_imports_exact_frozen_pairs_without_provider_or_historical_delivery(self):
        with TemporaryDirectory(dir=ROOT) as temporary:
            run_dir = Path(temporary) / "review-run"
            prepared = self.prepare_run(run_dir)
            self.assertEqual((prepared["imported_permits"], prepared["imported_pairs"],
                              prepared["imported_unique_cases"]), (58, 290, 166))
            self.assertEqual(prepared["provider_calls"], 0)
            self.assertEqual(LocalController.instances[-1].calls, [])
            snapshot = json.loads((run_dir / "import.json").read_bytes())
            first = snapshot["jobs"][0]
            self.assertEqual(set(hit["case_id"] for hit in first["hits"]),
                             {row["case_id"] for row in first["selected"]})
            self.assertEqual(len(first["selected"]), 5)
            original = core.read(INPUT_RUN / first["external_checkpoint"])
            expected = [hit for hit in original["value"]["scored_passages"]
                         if hit["case_id"] in {row["case_id"] for row in first["selected"]}]
            self.assertEqual([hit["hit_ref"] for hit in first["hits"]], [hit["hit_ref"] for hit in expected])

            events = Ledger(run_dir / "session").read()
            starts = [row for row in events if row["kind"] == "action_started"]
            outcomes = [row for row in events if row["kind"] == "action_result"]
            self.assertEqual(len(starts), 2)  # one explicit survey import and first frozen query import
            self.assertEqual(len(outcomes), 2)
            self.assertFalse(any(row["kind"] == "request_result" for row in events))
            for start, outcome in zip(starts, outcomes):
                self.assertEqual(start["request_id"], None)
                self.assertFalse(start["executes_tool"])
                self.assertEqual(start["external_import"]["origin"], "external_frozen_import")
                self.assertEqual(outcome["external_import"], start["external_import"])
                self.assertEqual(outcome["reason"], "imported_frozen_review_result")
            self.assertFalse(any(row["kind"] in ("source_received", "case_assessed") for row in events))

            preview = json.loads((run_dir / "preview.json").read_bytes())
            self.assertFalse(_has_scoring_field(preview["payload"]))
            self.assertEqual(preview["payload"]["m6"]["cm_context"]["mode"], "results")

            with self.controller() as _:
                pass
            plan, sealed = live.load_prepared(run_dir)
            self.assertEqual(plan["snapshot_sha256"], fingerprint(sealed))
            self.assertEqual(len(sealed["jobs"]), 58)

    def test_resume_import_is_idempotent_and_started_host_import_recovers_once(self):
        with TemporaryDirectory(dir=ROOT) as temporary:
            run_dir = Path(temporary) / "review-run"
            self.prepare_run(run_dir)
            plan, snapshot = live.load_prepared(run_dir)
            with self.controller():
                with live.runtime(ROOT, run_dir, snapshot, plan) as (engine, _transport):
                    before = query_review.active(engine._events(), engine.context())
                    self.assertIsNotNone(before)
                    engine.seed_import()
                    engine.prepare(admit=False)
                    after = query_review.active(engine._events(), engine.context())
                    self.assertEqual(before["query_id"], after["query_id"])
                    events = engine.events()
                    self.assertEqual(sum(row["kind"] == "action_result" and
                                         row.get("external_import", {}).get("import_key") == "survey"
                                         for row in events), 1)
                    self.assertEqual(sum(row["kind"] == "action_result" and
                                         row.get("external_import", {}).get("import_key") == snapshot["jobs"][0]["permit_ref"]
                                         for row in events), 1)

            # Reopen on a fresh namespace with only the survey import committed; fail after
            # the query's action_started event, then verify the deterministic import resumes.
            crash_dir = Path(temporary) / "crash-run"
            crash_dir.mkdir()
            plan = {"version": live.VERSION, "branch_policy": live.BRANCH_POLICY,
                    "root": str(ROOT), "mode": "dual", "snapshot_sha256": fingerprint(snapshot)}
            from pipeline_v2.experiments.context_manager_v1.core import write_once
            write_once(crash_dir / "plan.json", plan)
            write_once(crash_dir / "plan.sha256.json", {"sha256": sha256((crash_dir / "plan.json").read_bytes()).hexdigest()})
            write_once(crash_dir / "import.json", snapshot)
            with self.controller():
                with live.runtime(ROOT, crash_dir, snapshot, plan) as (engine, _transport):
                    original_normalize = adapter.normalize_result
                    with patch.object(adapter, "normalize_result", side_effect=RuntimeError("synthetic host crash")):
                        with self.assertRaisesRegex(RuntimeError, "synthetic host crash"):
                            engine.ensure_active_review()
                    events = engine.events()
                    interrupted = [row for row in events if row["kind"] == "action_started"
                                   and row.get("external_import", {}).get("import_key") == snapshot["jobs"][0]["permit_ref"]]
                    self.assertEqual(len(interrupted), 1)
                    self.assertFalse(any(row["kind"] == "action_result" and row.get("action_id") == interrupted[0]["action_id"]
                                         for row in events))
                    self.assertIsNotNone(original_normalize)
            with self.controller():
                with live.runtime(ROOT, crash_dir, snapshot, plan) as (resumed, _transport):
                    resumed.ensure_active_review()
                    events = resumed.events()
                    action_id = next(row["action_id"] for row in events if row["kind"] == "action_started"
                                     and row.get("external_import", {}).get("import_key") == snapshot["jobs"][0]["permit_ref"])
                    self.assertEqual(sum(row["kind"] == "action_started" and row["action_id"] == action_id
                                         for row in events), 1)
                    self.assertEqual(sum(row["kind"] == "action_result" and row["action_id"] == action_id
                                         for row in events), 1)

    def test_native_loop_selects_and_rejects_then_advances_with_partial_scope_and_evaluator_guards(self):
        with TemporaryDirectory(dir=ROOT) as temporary:
            run_dir = Path(temporary) / "review-run"
            self.prepare_run(run_dir)
            LocalController.instances.clear()
            with self.controller():
                with redirect_stdout(io.StringIO()):
                    result = live.run(run_dir, max_turns=8)
            self.assertEqual(len(LocalController.instances), 1)
            controller = LocalController.instances[0]
            self.assertEqual(len(controller.calls), 8)
            self.assertTrue(any(row["action"]["action"] == "request_identity_check" for row in controller.calls))
            self.assertTrue(any(row["action"]["action"] == "conclude_search_query" for row in controller.calls))
            self.assertEqual(result["review_import"]["concluded_queries"], 1)
            self.assertGreaterEqual(result["review_import"]["activated_queries"], 2)
            self.assertGreaterEqual(result["review_import"]["final_pairs"], 2)
            self.assertGreater(result["review_import"]["selected_pairs"], 0)
            self.assertGreater(result["review_import"]["final_pairs"] - result["review_import"]["selected_pairs"], 0)
            self.assertEqual(result["review_import"]["new_search_embedding_rerank_calls"], 0)
            self.assertEqual(result["state"]["stop_reason"], "budget")
            self.assertEqual(result["state"]["stop_detail"], "explicit_turn_cap")
            self.assertEqual(result["review_import"]["pending_pairs"],
                             result["review_import"]["imported_pairs"] - result["review_import"]["final_pairs"])

            frozen = evaluate.freeze(run_dir)
            self.assertFalse(frozen["gold_opened_by_freeze"])
            self.assertEqual(frozen["review_scope"]["total_permits"], 58)
            self.assertEqual(frozen["review_scope"]["total_need_candidate_pairs"], 290)
            self.assertGreater(frozen["review_scope"]["pending_or_unactivated_pairs"], 0)

            # The evaluator may read only this synthetic gold file, never the project labels.
            fake_root = Path(temporary) / "fake-evaluator-root"
            labels_path = fake_root / SOURCE_LABELS
            labels_path.parent.mkdir(parents=True, exist_ok=True)
            labels_path.write_text(json.dumps({"021095.txt": ["fake-positive.txt", "outside-shortlist.txt"]}),
                                   encoding="utf-8")
            real_labels = ROOT / SOURCE_LABELS
            original_read_bytes = Path.read_bytes
            label_reads = []

            def guarded_read(path):
                if path.resolve() == real_labels.resolve():
                    raise AssertionError("Review evaluator must not open solver labels")
                if path.resolve() == labels_path.resolve():
                    label_reads.append(path)
                return original_read_bytes(path)

            with patch.object(Path, "read_bytes", guarded_read):
                metrics = evaluate.score(fake_root, frozen)
            self.assertEqual(len(label_reads), 1)
            self.assertEqual(metrics["review_scope"]["total_need_candidate_pairs"], 290)
            self.assertIn("outside-shortlist.txt", metrics["gold_outside_imported_shortlist"])

            # A post-freeze artifact mutation must be rejected before opening even the fake gold.
            result_file = run_dir / "result.json"
            result_file.write_bytes(b"{}")
            label_reads.clear()
            with patch.object(Path, "read_bytes", guarded_read):
                with self.assertRaisesRegex(HarnessError, "changed after freeze"):
                    evaluate.score(fake_root, frozen)
            self.assertEqual(label_reads, [])

    def test_unknown_request_is_not_reissued_and_nonterminal_namespace_cannot_freeze(self):
        with TemporaryDirectory(dir=ROOT) as temporary:
            nonterminal = Path(temporary) / "nonterminal"
            self.prepare_run(nonterminal)
            with patch.object(evaluate, "verify_external", return_value=None):
                with self.assertRaisesRegex(HarnessError, "terminal review"):
                    evaluate.freeze(nonterminal)

            unknown = Path(temporary) / "unknown"
            self.prepare_run(unknown)
            UnknownController.instances.clear()
            with self.controller(UnknownController):
                with redirect_stdout(io.StringIO()):
                    result = live.run(unknown)
            self.assertEqual(len(UnknownController.instances[0].calls), 1)
            self.assertEqual(result["state"]["stop_reason"], "failure")
            self.assertEqual(result["state"]["stop_detail"], "transport_unknown")
            self.assertEqual(result["state"]["usage"]["unknown_receipts"], 1)
            construction_count = len(UnknownController.instances)
            with self.controller(UnknownController):
                with redirect_stdout(io.StringIO()):
                    repeated = live.run(unknown)
            self.assertEqual(repeated, result)
            self.assertEqual(len(UnknownController.instances), construction_count)
            self.assertEqual(len(UnknownController.instances[0].calls), 1)
            with patch.object(evaluate, "verify_external", return_value=None):
                frozen = evaluate.freeze(unknown)
            self.assertEqual(frozen["stop_detail"], "transport_unknown")
            self.assertEqual(frozen["controller_usage"]["unknown_receipts"], 1)
            self.assertEqual(frozen["review_scope"]["total_need_candidate_pairs"], 290)
            self.assertEqual(frozen["review_scope"]["final_pairs"], 0)


if __name__ == "__main__":
    unittest.main()
