"""Independent adversarial checks for the R3.2a.1 provenance adapters.

All source ledgers and journals here are synthetic fixtures.  They are only
used to exercise structure and rejection behavior, never as historical proof.
"""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_r32_pool import compat, core, state
from pipeline_v2.experiments.cm4_r32_pool.tests.fixture import create, dump
from pipeline_v2.experiments.cm4_r32_pool.tests.compat_fixture import (
    build_source_mapping, create_native, source_mapping)
from pipeline_v2.experiments.cm4_r32_pool.tests.full_compat_fixture import create as create_full


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def _reseal(adapter_path):
    adapter = json.loads(adapter_path.read_text(encoding="utf-8"))
    capture = Path(adapter["capture_inventory"]["root"])
    adapter["capture_inventory"]["files"] = core.verified_inventory(
        capture, {p.relative_to(capture).as_posix(): core.r31.digest(p)
                  for p in capture.rglob("*") if p.is_file()})
    dump(adapter_path, adapter)
    return adapter


def _reseal_ledger_chain(adapter_path, proof_path, ledger_path, manifest_path):
    """Reseal test mutations through every binding so the target guard runs."""
    proof = json.loads(proof_path.read_text(encoding="utf-8"))
    mapping = proof["mapping"]
    digest = core.r31.digest(ledger_path)
    mapping["ledger_sha256"] = digest
    proof["ledger"]["sha256"] = digest
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["cases"] = [copy.deepcopy(mapping)]
    _write_json(manifest_path, manifest)
    proof["campaign_manifest"]["sha256"] = core.r31.digest(manifest_path)
    _write_json(proof_path, proof)
    return _reseal(adapter_path)


def _history_provenance(adapter_path, *, campaign_id=None, ledger_id=None,
                        duplicate_campaign_case=False, wrong_branch_request=False,
                        null_journal_action_id=False):
    """Create a self-consistent synthetic provenance package for rejection tests."""
    adapter = json.loads(adapter_path.read_text(encoding="utf-8"))
    capture = Path(adapter["capture_inventory"]["root"])
    packet_path = capture / adapter["captures"][0]["packet"]
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    scope = packet["scope"]
    old = packet["baseline_observation"]
    need = old["m6_source_need"]
    for saved_branch in old["dual_retrieval"]["branches"].values():
        saved_branch["action_id"] = None
    cid = campaign_id or scope["run_id"]
    per_case = ledger_id or "per-case-0001"
    query_hash = packet["sources"] and core.r31.digest(capture / packet["sources"][scope["query_case_id"]])
    _, _, _, _, _, _, _, _ = build_source_mapping(capture / "source", scope, query_hash)
    plan = json.loads((capture / "source" / "PLAN.json").read_text(encoding="utf-8"))
    lineage = {"local_plan": plan}

    producer_path = Path(__file__).resolve().parents[2] / "context_manager_v2" / "dual_search.py"
    producer = producer_path.read_bytes()
    producer_sha = hashlib.sha256(producer).hexdigest()
    request_id = "synthetic-search-request"
    action_id = fingerprint([request_id, "action"])
    if scope["search_query_id"] != action_id:
        raise AssertionError("Fixture scope must use native parent action fingerprint")
    limit = 10
    search_action = {"action": "search_corpus", "args": {"text": need["source_query_text"],
                                                               "channel": "hybrid",
                                                               "_m6_need": need, "limit": limit}}

    survey_action = {"action": "complete_source_survey", "args": {}}
    survey_request = "synthetic-survey-request"
    survey_action_id = fingerprint([survey_request, "action"])
    events = [
        {"seq": 1, "kind": "run_created", "config": {
            "identity": {"run_id": per_case, "query_id": scope["query_case_id"],
                         "query_source_hash": query_hash},
            "cm23": {"code": {"pipeline_v2/experiments/context_manager_v2/dual_search.py": producer_sha},
                     "run_binding": copy.deepcopy(lineage)}}},
        {"seq": 2, "kind": "action_started", "request_id": survey_request,
         "action_id": survey_action_id, "action": survey_action},
        {"seq": 3, "kind": "action_result", "action_id": survey_action_id,
         "status": "success", "result": {}},
        {"seq": 4, "kind": "request_admitted", "request_id": request_id,
         "retry_of": None, "consumed_refs": [], "payload": "synthetic"},
        {"seq": 5, "kind": "request_result", "request_id": request_id,
         "received_response": True, "status": "success"},
        {"seq": 6, "kind": "action_started", "request_id": request_id,
         "action_id": action_id, "action": search_action},
        {"seq": 7, "kind": "action_result", "action_id": action_id,
         "status": "success", "result": {"observation": old}},
    ]
    ledger = capture / "provenance-ledger.jsonl"
    ledger.write_bytes("".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
                                  for row in events).encode("utf-8"))
    ledger_sha = core.r31.digest(ledger)
    mapping, campaign_manifest_obj, source_run, source_case_plan, lineage = source_mapping(
        capture, scope, query_hash, ledger, campaign_id=cid, ledger_run_id=per_case)
    cases = [copy.deepcopy(mapping)]
    if duplicate_campaign_case:
        cases.append(copy.deepcopy(mapping))
    manifest = capture / "campaign-cases.json"
    campaign_manifest_obj["cases"] = cases
    _write_json(manifest, campaign_manifest_obj)

    journal_rows = []
    for branch, text in need["retrieval_branches"].items():
        branch_action = fingerprint([action_id, "cm4-hybrid-branch", text])
        operation = fingerprint([branch_action, text, scope["query_case_id"], limit])
        saved = old["dual_retrieval"]["branches"][branch]
        branch_request = "synthetic-branch-request-" + branch
        if wrong_branch_request:
            branch_request += "-wrong"
        common = {"operation": operation, "action_id": None if null_journal_action_id else branch_action,
                  "query_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                  "query_case": scope["query_case_id"], "limit": limit}
        journal_rows.extend([
            {"kind": "search_admitted", **common},
            {"kind": "search_returned", **common, "status": "success",
             "m3_request_id": branch_request},
        ])
        # The source-bound historical observation retains the request ID. Bind
        # the fixture's independent journal to it so the positive is meaningful.
        if not wrong_branch_request:
            journal_rows[-1]["m3_request_id"] = saved["request_id"]
    journal = capture / "m6-branch-journal.json"
    _write_json(journal, journal_rows)
    proof_path = capture / "history-provenance.json"
    proof = {"schema": "cm4-b2-history-provenance-v1",
             "format": "dual-search-branch-action-null-v1", "scope": scope,
             "ledger": {"path": ledger.name, "sha256": ledger_sha},
             "campaign_manifest": {"path": manifest.name, "sha256": core.r31.digest(manifest)},
             "branch_journal": {"path": journal.name, "sha256": core.r31.digest(journal)},
             "source_run": {"path": "source/" + source_run["path"], "sha256": source_run["sha256"]},
             "source_case_plan": {"path": "source/" + source_case_plan["path"], "sha256": source_case_plan["sha256"]},
             "producer": {"path": producer_path.relative_to(capture.parent).as_posix()
                          if producer_path.is_relative_to(capture.parent) else "", "sha256": producer_sha},
             "mapping": mapping}
    # Store the pinned producer bytes under capture inventory; paths remain
    # relative and digest-checked, independent from the live source file.
    producer_copy = capture / "dual_search_producer.py"
    producer_copy.write_bytes(producer)
    proof["producer"]["path"] = producer_copy.name
    _write_json(proof_path, proof)
    packet["provenance_path"] = proof_path.name
    _write_json(packet_path, packet)
    _reseal(adapter_path)
    return adapter_path, proof_path, packet_path, ledger, manifest, journal


class ProvenanceCompatibilityTests(unittest.TestCase):
    def fixture(self, root, **kwargs):
        adapter, _, _ = create_native(root / "input")
        return _history_provenance(adapter, **kwargs)

    def test_verified_null_action_ids_are_classified_derived_and_boundary_is_before_admission(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter, proof, packet_path, ledger, *_ = self.fixture(Path(tmp))
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            capture = Path(manifest["capture_inventory"]["root"])
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            derived = compat.null_branches(packet, capture, manifest["capture_inventory"]["files"])
            self.assertTrue(derived)
            self.assertTrue(all(v["classification"] == "DERIVED" and v["observed_action_id"] is None
                                for v in derived.values()))
            prefix, mapping, boundary = compat.boundary(capture, manifest["capture_inventory"]["files"],
                                                        proof.name, packet["scope"])
            self.assertEqual(mapping["ledger_run_id"], "per-case-0001")
            rows = [json.loads(line) for line in prefix.decode("utf-8").splitlines()]
            self.assertLess(rows[-1]["seq"], 4)
            self.assertEqual(boundary["classification"], "EVENT_LINKED_BEFORE_REQUEST_ADMITTED")
            self.assertEqual(core.r31.digest(ledger), manifest["capture_inventory"]["files"][ledger.name])

    def test_m6_journal_requires_observed_action_id_even_when_saved_branch_id_is_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter, proof, packet_path, *_ = self.fixture(Path(tmp), null_journal_action_id=True)
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            capture = Path(manifest["capture_inventory"]["root"])
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                compat.null_branches(packet, capture, manifest["capture_inventory"]["files"])

    def test_state_v2_initializes_from_verified_full_history_not_old_prefix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter, selector, proof, events, sources = create_full(root / "full")
            output = root / "state-out"
            self.assertEqual(state.main(["--manifest", str(adapter), "--state-manifest", str(selector),
                                         "--output", str(output)]), 0)
            report = json.loads((output / "STATE_READINESS.json").read_text(encoding="utf-8"))
            row = report["rows"][0]
            self.assertEqual(row["classification"], "SIMULATED")
            self.assertEqual(row["boundary"]["request_admitted_seq"], 10)
            self.assertEqual(row["boundary"]["prefix_last_seq"], 9)
            self.assertEqual(row["boundary"]["serialization"], "ORIGINAL_JSONL_BYTES_PREFIX")
            self.assertFalse(report["review_ready"])
            self.assertEqual(report["permission_grants"], [])
            branches = row["branches"]
            self.assertEqual(branches["BASELINE"]["initial_state_binding"], branches["CONTEXT"]["initial_state_binding"])
            self.assertEqual(branches["BASELINE"]["initial_recovery"], branches["CONTEXT"]["initial_recovery"])
            self.assertEqual(branches["BASELINE"]["initial_recovery"]["suffix_count"], 8)
            self.assertEqual(len(branches["BASELINE"]["initial_recovery"]["suffix_digest"]), 64)
            self.assertNotEqual(branches["BASELINE"]["initial_recovery"]["suffix_digest"], hashlib.sha256(b"[").hexdigest())

    def test_compute_cache_present_null_is_verified_derived_and_state_uses_original_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter, selector, proof, events, sources = create_full(root / "full")
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            capture = Path(manifest["capture_inventory"]["root"])
            packet = json.loads((capture / "packet.json").read_text(encoding="utf-8"))
            branches = compat.null_branches(packet, capture, manifest["capture_inventory"]["files"])
            self.assertEqual(set(branches), set(packet["baseline_observation"]["dual_retrieval"]["branches"]))
            self.assertTrue(all(row["classification"] == "DERIVED" and row["observed_action_id"] is None for row in branches.values()))
            raw, mapping, info = compat.boundary(capture, manifest["capture_inventory"]["files"], "proof.json", packet["scope"])
            self.assertEqual(info["classification"], "EVENT_LINKED_BEFORE_REQUEST_ADMITTED")
            self.assertTrue(raw.endswith(b"\r\n"))
            self.assertEqual(info["prefix_last_seq"], 9)
            self.assertEqual(mapping["ledger_run_id"], "0001-query-case")

    def test_hash_recovery_states_are_independent_and_prefix_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter, selector, proof, events, sources = create_full(root / "full")
            report_dir = root / "static"
            core.inspect(adapter, report_dir)
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            capture = Path(manifest["capture_inventory"]["root"])
            packet = json.loads((capture / "packet.json").read_text(encoding="utf-8"))
            observation_rows = core.read(report_dir / "OBSERVATIONS.json")
            observations = {row["variant"]: row["observation"] for row in observation_rows}
            prefix, mapping, info = compat.boundary(capture, manifest["capture_inventory"]["files"], "proof.json", packet["scope"])
            prefix_hash = hashlib.sha256(prefix).hexdigest()
            branches = state.fork_states(prefix, prefix_hash, packet["scope"], observations, sources, mapping)
            baseline, context = branches["BASELINE"], branches["CONTEXT"]
            before_context = copy.deepcopy(context.context)
            before_events = copy.deepcopy(context.events)
            before_catalog = copy.deepcopy(context.state.catalog)
            self.assertIsNot(baseline.state._response_recovery_suffix, context.state._response_recovery_suffix)
            baseline.state._response_recovery_suffix.update(b"synthetic-only")
            baseline.state.catalog["synthetic-only"] = {"case_id": "synthetic-only"}
            baseline.events.append({"seq": 1000, "kind": "synthetic-only"})
            baseline.context["synthetic-only"] = True
            self.assertEqual(context.state.catalog, before_catalog)
            self.assertEqual(context.events, before_events)
            self.assertEqual(context.context, before_context)
            self.assertEqual(hashlib.sha256(prefix).hexdigest(), prefix_hash)

    def test_cache_hybrid_request_tampering_fails_after_resealing_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter, selector, _, *_ = create_full(Path(tmp) / "full")
            outer = json.loads(adapter.read_text(encoding="utf-8"))
            capture = Path(outer["capture_inventory"]["root"])
            proof_path = capture / "proof.json"
            proof = json.loads(proof_path.read_text(encoding="utf-8"))
            packet_path = capture / "packet.json"
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            branch = next(iter(proof["hybrids"].values()))
            hybrid_path = capture / branch["result"]["path"]
            hybrid = json.loads(hybrid_path.read_text(encoding="utf-8"))
            hybrid["request_id"] = "forged-request"
            _write_json(hybrid_path, hybrid)
            branch["result"]["sha256"] = core.r31.digest(hybrid_path)
            binding_path = capture / branch["binding"]["path"]
            binding = json.loads(binding_path.read_text(encoding="utf-8"))
            binding["content_sha256"] = core.r31.digest(hybrid_path)
            _write_json(binding_path, binding)
            branch["binding"]["sha256"] = core.r31.digest(binding_path)
            _write_json(proof_path, proof)
            _reseal(adapter)
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            with self.assertRaisesRegex(ValueError, "Hybrid independent request binding differs"):
                compat.null_branches(packet, capture, manifest["capture_inventory"]["files"])

    def test_campaign_to_ledger_identity_is_explicit_and_cross_campaign_swap_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter, proof, packet_path, *_ = self.fixture(root)
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            capture = Path(manifest["capture_inventory"]["root"])
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            proof_obj = json.loads(proof.read_text(encoding="utf-8"))
            self.assertNotEqual(proof_obj["mapping"]["campaign_id"], proof_obj["mapping"]["ledger_run_id"])
            proof_obj["mapping"]["campaign_id"] = "OTHER_CAMPAIGN"
            _write_json(proof, proof_obj); _reseal(adapter)
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            with self.assertRaisesRegex(ValueError, "Campaign source mapping"):
                compat.load(capture, manifest["capture_inventory"]["files"], proof.name, packet["scope"])

    def test_wrong_request_lineage_and_ambiguous_campaign_case_are_rejected(self):
        for options, reason in [({"wrong_branch_request": True}, "branch request provenance"),
                                ({"duplicate_campaign_case": True}, "[Aa]mbiguous")]:
            with self.subTest(options=options), tempfile.TemporaryDirectory() as tmp:
                adapter, proof, packet_path, ledger, manifest_path, journal, *_ = self.fixture(Path(tmp), **options)
                if options.get("duplicate_campaign_case"):
                    proof_obj = json.loads(proof.read_text(encoding="utf-8"))
                    proof_obj["campaign_manifest"]["sha256"] = core.r31.digest(manifest_path)
                    _write_json(proof, proof_obj)
                    _reseal(adapter)
                manifest = json.loads(adapter.read_text(encoding="utf-8"))
                capture = Path(manifest["capture_inventory"]["root"])
                packet = json.loads(packet_path.read_text(encoding="utf-8"))
                with self.assertRaisesRegex(ValueError, reason):
                    compat.null_branches(packet, capture, manifest["capture_inventory"]["files"])

    def test_verified_nonnull_branch_action_id_remains_observed(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter, proof, packet_path, ledger, manifest_path, journal, *_ = self.fixture(Path(tmp))
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            capture = Path(manifest["capture_inventory"]["root"])
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            parent_id = packet["scope"]["search_query_id"]
            need = packet["baseline_observation"]["m6_source_need"]
            journal_rows = json.loads(journal.read_text(encoding="utf-8"))
            for name, query in need["retrieval_branches"].items():
                action_id = fingerprint([parent_id, "cm4-hybrid-branch", query])
                packet["baseline_observation"]["dual_retrieval"]["branches"][name]["action_id"] = action_id
                operation = fingerprint([action_id, query, packet["scope"]["query_case_id"], 10])
                for row in journal_rows:
                    if row["operation"] == operation:
                        row["action_id"] = action_id
            _write_json(packet_path, packet)
            _write_json(journal, journal_rows)
            ledger = capture / "provenance-ledger.jsonl"
            ledger_rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
            for event in ledger_rows:
                if event.get("kind") == "action_result" and event.get("action_id") == parent_id:
                    event["result"]["observation"] = copy.deepcopy(packet["baseline_observation"])
            ledger.write_bytes("".join(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\r\n" for event in ledger_rows).encode("utf-8"))
            manifest_path = capture / "campaign-cases.json"
            _reseal_ledger_chain(adapter, proof, ledger, capture / "campaign-cases.json")
            _reseal(adapter)
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            proof_obj = json.loads(proof.read_text(encoding="utf-8"))
            proof_obj["branch_journal"]["sha256"] = core.r31.digest(journal)
            _write_json(proof, proof_obj)
            _reseal(adapter)
            manifest = json.loads(adapter.read_text(encoding="utf-8"))
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            derived = compat.null_branches(packet, capture, manifest["capture_inventory"]["files"])
            self.assertTrue(all(row["classification"] == "OBSERVED" and row["observed_action_id"] == row["derived_action_id"]
                                for row in derived.values()))

    def test_missing_null_or_wrong_nonnull_action_id_does_not_become_compatible(self):
        for mode in ("missing", "wrong"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                adapter, proof, packet_path, *_ = self.fixture(Path(tmp))
                manifest = json.loads(adapter.read_text(encoding="utf-8"))
                capture = Path(manifest["capture_inventory"]["root"])
                packet = json.loads(packet_path.read_text(encoding="utf-8"))
                branch = next(iter(packet["baseline_observation"]["dual_retrieval"]["branches"].values()))
                if mode == "missing":
                    branch.pop("action_id")
                else:
                    branch["action_id"] = "forged-nonempty-id"
                _write_json(packet_path, packet); _reseal(adapter)
                manifest = json.loads(adapter.read_text(encoding="utf-8"))
                packet = json.loads(packet_path.read_text(encoding="utf-8"))
                with self.assertRaises(ValueError):
                    compat.null_branches(packet, capture, manifest["capture_inventory"]["files"])

    def test_boundary_rejects_incomplete_or_duplicate_parent_request_lifecycle(self):
        for mode in ("missing_admission", "duplicate_admission", "inflight_result", "parent_query_mismatch"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                adapter, proof, packet_path, ledger, manifest_path, *_ = self.fixture(Path(tmp))
                rows = [json.loads(line) for line in ledger.read_text(encoding="utf-8").splitlines()]
                if mode == "missing_admission":
                    rows = [row for row in rows if row["kind"] != "request_admitted"]
                elif mode == "duplicate_admission":
                    rows.insert(5, copy.deepcopy(rows[3]))
                    for index, row in enumerate(rows, 1): row["seq"] = index
                elif mode == "inflight_result":
                    for row in rows:
                        if row["kind"] == "request_result": row["status"] = "unknown"; row["received_response"] = False
                else:
                    for row in rows:
                        if row.get("kind") == "action_started" and row.get("action", {}).get("action") == "search_corpus":
                            row["action"]["args"]["text"] = "tampered query text"
                ledger.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows), encoding="utf-8")
                _reseal_ledger_chain(adapter, proof, ledger, manifest_path)
                manifest = json.loads(adapter.read_text(encoding="utf-8"))
                packet = json.loads(packet_path.read_text(encoding="utf-8"))
                with self.assertRaises(ValueError):
                    compat.boundary(Path(manifest["capture_inventory"]["root"]),
                                    manifest["capture_inventory"]["files"], proof.name, packet["scope"])


if __name__ == "__main__":
    unittest.main()
