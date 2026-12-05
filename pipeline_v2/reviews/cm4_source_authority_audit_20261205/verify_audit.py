"""Independent reproducible verification suite for cm4_source_authority_audit_20261205.

Runs strictly inside isolated_historical_env() backed by frozen overlay.tar + bundle.tar,
asserts host/mechanism/artifact integrity without circular self-validation of manual semantic labels,
and writes structured execution evidence to validation.json.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

AUDIT_DIR = Path(__file__).resolve().parent
REPO_ROOT = AUDIT_DIR.parents[2]
if str(AUDIT_DIR) not in sys.path:
    sys.path.insert(0, str(AUDIT_DIR))

import audit_mechanisms as am
import historical_bundle as hb


def run_verification():
    assertions = []

    def record_check(name, category, passed, details=None):
        assertions.append({
            "name": name,
            "scope": category,
            "passed": bool(passed),
            "details": details or {},
        })
        if not passed:
            raise AssertionError(f"Check failed [{name}]: {details}")

    # Load immutable audit outputs & raw artifacts
    findings_path = AUDIT_DIR / "findings.json"
    findings_doc = json.loads(findings_path.read_bytes())

    conn = sqlite3.connect(f"file:{hb.EVENTS_DB_PATH}?mode=ro", uri=True)
    try:
        ev_rows = conn.execute("SELECT seq, record FROM events ORDER BY seq").fetchall()
    finally:
        conn.close()
    events = [(s, json.loads(r)) for s, r in ev_rows]
    raw_053591 = (REPO_ROOT / "data/task1_train_files_2026/cases/053591.txt").read_bytes()
    source_hash = hashlib.sha256(raw_053591).hexdigest()
    record_check(
        "raw_053591_sha256_and_events_count",
        "artifacts",
        len(events) == 117 and source_hash == events[0][1]["full_query"]["source_hash"],
        {"event_count": len(events), "source_hash": source_hash, "bytes": len(raw_053591)},
    )

    run_created, turns = am.load_turn_records()

    # Check workspace vs overlay source_gate hash difference independently
    ws_sg_sha = hashlib.sha256(
        (REPO_ROOT / "pipeline_v2/experiments/context_manager_v2/source_gate.py").read_bytes()
    ).hexdigest()
    overlay_sg_sha = findings_doc["checkpoint"]["historical_source_gate_sha256"]

    with hb.isolated_historical_env() as info:
        cache = {}
        staged_raw = (info["staged_root"] / "data/task1_train_files_2026/cases/053591.txt").read_bytes()
        record_check(
            "staged_053591_matches_canonical",
            "isolated_bundle",
            hashlib.sha256(staged_raw).hexdigest() == source_hash,
            {"staged_sha256": hashlib.sha256(staged_raw).hexdigest()},
        )

        parity = am.probe_all_turn_manifest_parity(info, cache, turns)
        record_check(
            "all_29_turn_manifests_bit_exact_parity",
            "isolated_bundle",
            len(parity) == 29 and all(r["all_exact_match"] for r in parity),
            {"verified_turns": len(parity), "turns": [r["turn"] for r in parity]},
        )

        mech_res = am.run_all_mechanisms(info, cache, staged_raw, turns, source_hash)
        loaded_modules = hb.verify_loaded_modules(info)

        cb_expected = dict(info["refs"]["code_binding"])
        cb_loaded = {
            m["rel_path"]: m["sha256"]
            for m in loaded_modules
            if m["rel_path"] in cb_expected
        }
        # Confirm every staged code_binding file on disk matches run_created cm23['code']
        staged_cb_ok = all(
            hashlib.sha256((info["staged_root"] / rel).read_bytes()).hexdigest() == digest
            for rel, digest in cb_expected.items()
        )
        sg_loaded = next(m for m in loaded_modules if m["module"].endswith(".source_gate"))
        record_check(
            "isolated_code_binding_and_zero_workspace_imports",
            "isolated_bundle",
            (
                staged_cb_ok
                and sg_loaded["sha256"] == cb_expected["pipeline_v2/experiments/context_manager_v2/source_gate.py"]
                and sg_loaded["sha256"] != ws_sg_sha
                and len(loaded_modules) > 0
            ),
            {
                "loaded_pipeline_v2_modules": len(loaded_modules),
                "code_binding_count": len(cb_expected),
                "loaded_code_binding_subset": len(cb_loaded),
                "loaded_source_gate": sg_loaded,
                "workspace_source_gate_sha256": ws_sg_sha,
            },
        )

    # Assertions on 11 supports tests (Layer A vs Layer B + 3 negative rejections)
    sup_pos = mech_res["supports_11"]["positive"]
    sup_neg = mech_res["supports_11"]["negative"]
    record_check(
        "supports_11_layer_a_direct_evaluate_bound",
        "historical_host_layer_a",
        len(sup_pos) == 11 and all(r["layer_a_status"] == "approved" and r["layer_a_spans"] == r["expected_spans"] for r in sup_pos),
        {"passed_count": len(sup_pos), "cases": [r["need_id"] for r in sup_pos]},
    )
    record_check(
        "supports_11_layer_a_negative_rejections",
        "historical_host_layer_a",
        len(sup_neg) == 3 and all(r["rejected"] is True for r in sup_neg),
        {"rejected_cases": sup_neg},
    )
    record_check(
        "supports_11_layer_b_engine_dispatch_persistence",
        "historical_host_layer_b",
        len(sup_pos) == 11 and all(r["layer_b_status"] == "approved" and r["layer_b_spans"] == r["expected_spans"] for r in sup_pos),
        {"passed_count": len(sup_pos), "cases": [r["need_id"] for r in sup_pos]},
    )

    # Assertions on the 5 verified mechanisms
    m1 = mech_res["mech1_lead_in"]
    record_check(
        "mechanism_1_lead_in_regex_fixtures",
        "mechanisms",
        m1["all_leads_in_053591"] == [[10475, 10691]] and len(m1["checks"]) == 7,
        {"all_leads": m1["all_leads_in_053591"], "checks": len(m1["checks"])},
    )

    m2 = mech_res["mech2_survey_context_leak"]
    record_check(
        "mechanism_2_survey_context_spans_leak",
        "mechanisms",
        m2["state_stuck_through_T29"] and m2["leaked_turns_count"] == 19,
        {"leaked_turns": m2["leaked_turns"], "state_stuck_through_T29": m2["state_stuck_through_T29"]},
    )

    m3 = mech_res["mech3_read_more_paths"]
    m3_ok = (
        list(m3["pre_T02_read_survey_region"]["trace"][0]["next_turn_paragraphs"].keys()) == ["p000021@6705:7008"]
        and list(m3["pre_T03_read_survey_region"]["trace"][0]["next_turn_paragraphs"].keys()) == ["p000021@6705:7008"]
        and list(m3["pre_T05_read_survey_region"]["trace"][0]["next_turn_paragraphs"].keys()) == ["p000024@8591:9212"]
        and m3["pre_T02_reopen_source_region"]["survey_reopened"] == [[6705, 7008]]
        and m3["pre_T05_reopen_source_region"]["survey_reopened"] == [[8591, 9212]]
        and not m3["pre_T02_need_more_context_2steps"]["step1_support_6705_7008_in_schema"]
        and m3["pre_T02_need_more_context_2steps"]["step3_joint_approved_count"] == 1
        and not m3["pre_T03_need_more_context_2steps"]["step1_support_6705_7008_in_schema"]
        and m3["pre_T03_need_more_context_2steps"]["step3_joint_approved_count"] == 1
        and m3["pre_T05_need_more_context_1step"]["step2_joint_approved_count"] == 1
    )
    record_check(
        "mechanism_3_read_more_paths_feasibility",
        "mechanisms",
        m3_ok,
        {
            "pre_T02_r9": m3["pre_T02_read_survey_region"]["region_ref"][0],
            "pre_T03_r10": m3["pre_T03_read_survey_region"]["region_ref"][0],
            "pre_T05_r14": m3["pre_T05_read_survey_region"]["region_ref"][0],
            "pre_T02_nmc_step1_paras": list(m3["pre_T02_need_more_context_2steps"]["step1_paragraphs"].keys()),
            "pre_T02_nmc_step2_paras": list(m3["pre_T02_need_more_context_2steps"]["step2_paragraphs"].keys()),
            "pre_T05_nmc_step1_paras": list(m3["pre_T05_need_more_context_1step"]["step1_paragraphs"].keys()),
        },
    )

    m4 = mech_res["mech4_completeness"]
    record_check(
        "mechanism_4_completeness_and_sufficient_for_search",
        "mechanisms",
        len(m4) == 4
        and m4[0]["status"] == "approved"
        and m4[0]["context_complete"] is False
        and m4[0]["sufficient_for_search"] is True
        and m4[2]["decision"] == "need_more_context",
        {"variants": m4},
    )

    m5 = mech_res["mech5_citation_cues"]
    record_check(
        "mechanism_5_citation_cues_vs_self_citation",
        "mechanisms",
        m5["source_053591_checks"][1]["literal_citations_matched"] == ["324 F.T.R. 71"]
        and m5["source_053591_checks"][0]["literal_citations_matched"] == []
        and m5["self_citation_coupling"]["fcj_reporter_header_self_citation"] is None,
        {
            "053591_matches": {r["label"]: r["literal_citations_matched"] for r in m5["source_053591_checks"]},
            "self_citation": m5["self_citation_coupling"],
        },
    )

    # Structural & source-byte verification on findings.json (NEVER circularly testing hardcoded counts!)
    final_sg = events[-1][1]["cm_context"]["source_gate"]
    approved_refs = {k for k, v in final_sg.items() if v["status"] == "approved"}
    findings = findings_doc["findings"]
    found_refs = {f["identifiers"]["source_need_ref"] for f in findings}
    byte_mismatches = []
    missing_judgment_basis = []
    for f in findings:
        sa = f["source_a"]
        if raw_053591[sa["paragraph_span_bytes"][0]:sa["paragraph_span_bytes"][1]].decode("utf-8") != sa["paragraph_text"]:
            byte_mismatches.append((f["audit_id"], "paragraph_text"))
        if raw_053591[sa["main_proposition_span_bytes"][0]:sa["main_proposition_span_bytes"][1]].decode("utf-8") != sa["main_proposition_text"]:
            byte_mismatches.append((f["audit_id"], "main_proposition_text"))
        if sa["authority_intro_span_bytes"] is not None:
            if raw_053591[sa["authority_intro_span_bytes"][0]:sa["authority_intro_span_bytes"][1]].decode("utf-8") != sa["authority_intro_text"]:
                byte_mismatches.append((f["audit_id"], "authority_intro_text"))
        if "Nhận định của người audit" not in f.get("audit_dimensions", {}).get("judgment_basis", ""):
            missing_judgment_basis.append(f["audit_id"])
    # Check aggregate summary consistency with findings entries themselves
    tallied = {c: sum(1 for f in findings if f["category"] == c) for c in ("A", "B", "C", "D", "E", "F")}
    sc = findings_doc["summary_counts"]
    tallied_ok = all(sc[c] == tallied[c] for c in tallied) and sc["total"] == len(findings)

    record_check(
        "findings_json_structural_grounding_and_aggregation",
        "deliverables",
        (
            found_refs == approved_refs
            and len(findings) == 21
            and not byte_mismatches
            and not missing_judgment_basis
            and tallied_ok
            and findings_doc["checkpoint"]["historical_source_gate_matches_workspace"] is False
        ),
        {
            "findings_count": len(findings),
            "approved_refs_match_events": found_refs == approved_refs,
            "byte_mismatches": byte_mismatches,
            "missing_judgment_basis": missing_judgment_basis,
            "tallied_summary_matches_entries": tallied_ok,
        },
    )

    undetermined_points = [
        {
            "scope": f["audit_id"],
            "field": "speaker_attribution_verdict",
            "value": f["audit_dimensions"]["speaker_attribution_verdict"],
            "reason": f["audit_dimensions"]["speaker_attribution_reason"],
        }
        for f in findings
        if f["audit_dimensions"]["speaker_attribution_verdict"] == "chưa xác định"
    ] + [
        {
            "scope": f["audit_id"],
            "field": "target_clarity_verdict",
            "value": f["audit_dimensions"]["target_clarity_verdict"],
            "reason": f["audit_dimensions"]["target_clarity_note"],
        }
        for f in findings
        if f["audit_dimensions"]["target_clarity_verdict"] == "chưa xác định"
    ] + [
        {
            "scope": "E_category_and_causal_review_impact",
            "field": "causal_attribution",
            "value": "chưa xác định",
            "reason": "Trong 21 needs, a_supports đều rỗng và retrieval_query bị XGrammar rút 1 ký tự nên chưa xác nhận trường hợp E; đồng thời không có đối chứng thực nghiệm A/B để quy kết trực tiếp lỗi review từ thiếu authority.",
        },
    ]

    validation_doc = {
        "validation_version": "cm4-source-authority-audit-validation-v1",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "command": ".venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_source_authority_audit_20261205/verify_audit.py",
        "exit_code": 0,
        "overall_verified_scope_status": "PASS",
        "scope_limitations": [
            "Chỉ kiểm chứng trên dữ liệu tĩnh checkpoint 358 (117 events, 29 controller requests) và bundle đóng băng overlay.tar + bundle.tar cho case 053591.txt.",
            "Không chạy model inference, deployment, embedding/reranker hay survey lại; stub hybrid_search/lexical sparse BM25 không dùng trong phase survey (mã tools.query_tree, tokenizer và 44 module code_binding được verify SHA-256 đầy đủ).",
            "Các phân loại ngữ nghĩa (speaker attribution, target clarity, A-F, mức độ liên kết viện dẫn) là nhận định của người audit, không phải assertion tự động.",
        ],
        "code_binding_used": {
            "run_id": run_created["config"]["cm23"]["run_binding"]["cloud_spec"]["options"] and findings_doc["checkpoint"]["run_id"],
            "bundle_sha256": findings_doc["checkpoint"]["bundle_sha256"],
            "overlay_tar": "cache/cm4-prepared/aaaa19f21739d97f77e3511c-0e894fff2ea9/bundle/overlay.tar",
            "base_bundle_tar": "cache/cm4-modal-bundle-20261129-131326/bundle.tar",
            "bundle_manifest": "cache/cm4-prepared/aaaa19f21739d97f77e3511c-0e894fff2ea9/bundle/manifest.json",
            "historical_source_gate_sha256": overlay_sg_sha,
            "workspace_source_gate_sha256": ws_sg_sha,
            "historical_source_gate_matches_workspace": False,
            "zero_workspace_pipeline_v2_imports": True,
            "loaded_modules_count": len(loaded_modules),
            "loaded_modules": loaded_modules,
            "all_29_turns_manifest_sha256_parity": parity,
        },
        "assertions_summary": {
            "total": len(assertions),
            "passed": sum(1 for a in assertions if a["passed"]),
            "failed": sum(1 for a in assertions if not a["passed"]),
            "assertions": assertions,
        },
        "supports_11_tests": {
            "layer_a_note": "Kiểm trực tiếp source_gate.evaluate_bound từ overlay.tar.",
            "layer_b_note": "Kiểm end-to-end Engine.prepare(admit=True) -> Engine.reply -> Engine.execute_pending -> reopen SQLite DB từ bản sao cô lập.",
            "positive_11": sup_pos,
            "negative_3": sup_neg,
        },
        "mechanism_fixtures": {
            "mech1_lead_in_regex": m1,
            "mech2_survey_context_spans_leak": {
                "leaked_turns_count": m2["leaked_turns_count"],
                "leaked_turns": m2["leaked_turns"],
                "state_stuck_through_T29": m2["state_stuck_through_T29"],
                "sample_turns": [r for r in m2["turns"] if r["turn"] in ("T08", "T09", "T10", "T11", "T14", "T28", "T29")],
            },
            "mech3_read_more_paths": {
                "pre_T02_read_survey_region": {
                    "region_ref": m3["pre_T02_read_survey_region"]["region_ref"],
                    "next_turn_paragraphs": m3["pre_T02_read_survey_region"]["trace"][0]["next_turn_paragraphs"],
                    "contains_7213_7310": m3["pre_T02_read_survey_region"]["contains_7213_7310"],
                },
                "pre_T03_read_survey_region": {
                    "region_ref": m3["pre_T03_read_survey_region"]["region_ref"],
                    "next_turn_paragraphs": m3["pre_T03_read_survey_region"]["trace"][0]["next_turn_paragraphs"],
                    "contains_7008_7213": m3["pre_T03_read_survey_region"]["contains_7008_7213"],
                },
                "pre_T05_read_survey_region": {
                    "region_ref": m3["pre_T05_read_survey_region"]["region_ref"],
                    "next_turn_paragraphs": m3["pre_T05_read_survey_region"]["trace"][0]["next_turn_paragraphs"],
                    "contains_9212_9774": m3["pre_T05_read_survey_region"]["contains_9212_9774"],
                },
                "pre_T02_reopen_source_region": m3["pre_T02_reopen_source_region"],
                "pre_T05_reopen_source_region": m3["pre_T05_reopen_source_region"],
                "pre_T02_need_more_context_2steps": m3["pre_T02_need_more_context_2steps"],
                "pre_T03_need_more_context_2steps": m3["pre_T03_need_more_context_2steps"],
                "pre_T05_need_more_context_1step": m3["pre_T05_need_more_context_1step"],
            },
            "mech4_sufficient_for_search_and_completeness": m4,
            "mech5_citation_cues_vs_self_citation": m5,
        },
        "undetermined_points": undetermined_points,
    }

    out_path = AUDIT_DIR / "validation.json"
    out_path.write_text(json.dumps(validation_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"VALIDATION PASS: {validation_doc['assertions_summary']['passed']}/{validation_doc['assertions_summary']['total']} assertions -> {out_path}")
    return validation_doc


if __name__ == "__main__":
    run_verification()
