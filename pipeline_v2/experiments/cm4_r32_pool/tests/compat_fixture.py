"""Native-shaped source artifacts for R3.2a.1 compatibility tests.

This factory deliberately builds RUN/PLAN/ledger provenance in a temporary
directory. It does not read or mutate AG artifacts.
"""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_local_runtime.train_run import _check_plan_identity
from pipeline_v2.experiments.cm4_r31_shortlist import core as r31
from pipeline_v2.experiments.cm4_r32_pool import core
from .fixture import create as create_pool_fixture, dump


def _json(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def build_source_mapping(root: Path, scope: dict, source_hash: str):
    """Create a minimal RUN.json + PLAN.json pair accepted by the real validator."""
    root.mkdir(parents=True, exist_ok=True)
    run_name = "fixture-campaign-run"
    relative = "cases/0001-query-case"
    per_case = "0001-query-case"
    entry = {"name": "fixture-entry", "acceptance_scope": "full_case_v1"}
    bindings = {"fixture-helper": "a" * 64}
    row = {"query_id": scope["query_case_id"], "source_sha256": source_hash,
           "bytes": 1, "run_relative": relative}
    run = {"version": "cm4-local-train-run-v1", "name": run_name,
           "entry": entry, "helper_bindings": bindings, "cases": [row]}
    plan = {"query_id": scope["query_case_id"], "source_sha256": source_hash,
            "entry": entry, "acceptance_scope": "full_case_v1",
            "helper_bindings": bindings, "fresh": True, "inherited_state": False}
    _check_plan_identity(plan, run, row)
    run_path, plan_path = root / "RUN.json", root / "PLAN.json"
    _json(run_path, run)
    _json(plan_path, plan)
    return run_path, plan_path, run, plan, row, run_name, relative, per_case


def source_mapping(root: Path, scope: dict, source_hash: str, ledger_path: Path,
                   *, campaign_id=None, ledger_run_id="0001-query-case"):
    """Return a provenance mapping and projected campaign-case manifest.

    The campaign label and ledger run identity are intentionally distinct.
    """
    run_path, plan_path, run, plan, row, run_name, relative, per_case = build_source_mapping(
        root / "source", scope, source_hash)
    source_run = {"path": run_path.name, "sha256": r31.digest(run_path)}
    source_plan = {"path": plan_path.name, "sha256": r31.digest(plan_path)}
    campaign_id = campaign_id or scope["run_id"]
    lineage = {"local_plan": plan}
    ledger_sha = r31.digest(ledger_path)
    mapping = {"campaign_id": campaign_id, "query_case_id": scope["query_case_id"],
               "ledger_run_id": ledger_run_id, "per_case_id": ledger_run_id,
               "query_source_hash": source_hash, "ledger_sha256": ledger_sha,
               "continuation_lineage": lineage}
    manifest = {"campaign_id": campaign_id, "cases": [copy.deepcopy(mapping)],
                "source_run_name": run_name, "case_run_relative": relative,
                "source_case_record": copy.deepcopy(row)}
    return mapping, manifest, source_run, source_plan, lineage


def reseal_capture(adapter_path):
    adapter = json.loads(Path(adapter_path).read_text(encoding="utf-8"))
    capture = Path(adapter["capture_inventory"]["root"])
    adapter["capture_inventory"]["files"] = core.verified_inventory(
        capture, {p.relative_to(capture).as_posix(): r31.digest(p)
                  for p in capture.rglob("*") if p.is_file()})
    dump(adapter_path, adapter)
    return adapter


def create_native(root: Path, request_id="synthetic-search-request"):
    """Create a rehearsal capture whose query ID is its native parent action hash."""
    adapter_path = create_pool_fixture(root / "input")
    outer = json.loads(adapter_path.read_text(encoding="utf-8"))
    original_path = Path(outer["original_manifest"]["path"])
    manifest = json.loads(original_path.read_text(encoding="utf-8"))
    source_root = Path(manifest["source_root"])
    bundle_path = source_root / manifest["bundle"]
    bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    old_ids = {r31.logical_id(arm, bundle["scorer"]): arm for arm in bundle["arms"]}
    search_action_id = fingerprint([request_id, "action"])
    old_search_ids = {arm["search_query_id"] for arm in bundle["arms"]}
    for arm in bundle["arms"]:
        arm["search_query_id"] = search_action_id
    new_ids = {old: r31.logical_id(arm, bundle["scorer"])
               for old, arm in old_ids.items()}
    bundle_path.write_text(json.dumps(bundle, ensure_ascii=False, sort_keys=True,
                                      separators=(",", ":")), encoding="utf-8")
    selections = manifest["selections"]
    for row in selections:
        old = row["logical_id"]
        row["logical_id"] = new_ids[old]
        if row.get("alias_of"):
            row["alias_of"] = new_ids[row["alias_of"]]
    for receipt_name in {row["receipt"] for row in selections}:
        receipt_path = source_root / receipt_name
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        receipt["logical_id"] = new_ids[receipt["logical_id"]]
        receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, sort_keys=True,
                                           separators=(",", ":")), encoding="utf-8")

    results = {}
    for row in selections:
        receipt = json.loads((source_root / row["receipt"]).read_text(encoding="utf-8"))
        results[row["logical_id"]] = {"receipt": receipt, "origin": row["origin"],
                                      "attempt_id": row["attempt_id"]}
    lock = json.loads((source_root / manifest["results_lock"]).read_text(encoding="utf-8"))
    lock["binding"] = fingerprint(results)
    (source_root / manifest["results_lock"]).write_text(
        json.dumps(lock, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")

    capture = Path(outer["capture_inventory"]["root"])
    eval_path = capture / outer["evaluation"]["path"]
    evaluation = json.loads(eval_path.read_text(encoding="utf-8"))
    for entry in evaluation["per_search_query"]:
        if entry["search_query_id"] in old_search_ids:
            entry["search_query_id"] = search_action_id
    evaluation["continuation_result_binding"] = fingerprint(results)
    evaluation["results_binding"] = fingerprint({
        "continuation_result_binding": fingerprint(results), "bundle": fingerprint(bundle),
        "receipts": {key: value["receipt"] for key, value in results.items()}})
    eval_path.write_text(json.dumps(evaluation, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":")), encoding="utf-8")
    outer["evaluation"]["sha256"] = r31.digest(eval_path)
    manifest["files"] = r31.inventory(source_root)
    original_path.write_text(json.dumps(manifest, ensure_ascii=False, sort_keys=True,
                                        separators=(",", ":")), encoding="utf-8")

    packet_path = capture / outer["captures"][0]["packet"]
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    packet["scope"]["search_query_id"] = search_action_id
    packet_path.write_text(json.dumps(packet, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    outer["captures"][0]["scope"] = copy.deepcopy(packet["scope"])
    outer["original_manifest"]["sha256"] = r31.digest(original_path)
    outer["original_inventory"]["files"] = r31.inventory(source_root)
    outer["capture_inventory"]["files"] = core.verified_inventory(
        capture, {p.relative_to(capture).as_posix(): r31.digest(p)
                  for p in capture.rglob("*") if p.is_file()})
    dump(adapter_path, outer)
    return adapter_path, request_id, search_action_id
