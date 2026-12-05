"""Empirical verification of historical host behavior and the 5 structural mechanisms.

All checks execute strictly inside historical_bundle.isolated_historical_env(),
which loads code, configs, tokenizers, and 053591 artifacts solely from the frozen
overlay.tar + base bundle.tar archives with zero workspace fallback.
"""
from copy import deepcopy
import importlib
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import historical_bundle as hb


def load_turn_records():
    """Return ordered per-turn records (T01..T29) from events.sqlite3 + manifests."""
    conn = sqlite3.connect(f"file:{hb.EVENTS_DB_PATH}?mode=ro", uri=True)
    try:
        rows = {seq: json.loads(rec) for seq, rec in conn.execute("SELECT seq, record FROM events ORDER BY seq")}
    finally:
        conn.close()

    run_created = rows[1]
    turns = []
    max_turn = (max(rows) - 1) // 4
    for turn in range(1, max_turn + 1):
        admitted = rows[4 * turn - 2]
        req_result = rows[4 * turn - 1]
        action_started = rows[4 * turn]
        action_result = rows[4 * turn + 1]
        man_name = Path(admitted["cm_manifest_path"]).name
        man_path = hb.MANIFESTS_DIR / man_name
        manifest = json.loads(man_path.read_bytes())
        turns.append({
            "turn": turn,
            "turn_label": f"T{turn:02d}",
            "pre_seq": 4 * (turn - 1) + 1,
            "seqs": [4 * turn - 2, 4 * turn - 1, 4 * turn, 4 * turn + 1],
            "admitted": admitted,
            "req_result": req_result,
            "action_started": action_started,
            "action_result": action_result,
            "manifest_path": str(man_path),
            "manifest": manifest,
            "rendered_payload": json.loads(admitted["payload"]),
        })
    return run_created, turns


def build_eval_payload(turn_rec, query_source_hash):
    """Build exact Layer A evaluate_bound payload matching frozen engine.py:3605-3609."""
    admitted = turn_rec["admitted"]
    manifest = turn_rec["manifest"]
    payload = deepcopy(json.loads(admitted["payload"]))
    payload["m6"] = deepcopy(manifest["dispatch_m6"])
    payload["excerpts"] = deepcopy(admitted["excerpts"])
    payload["current_payload_source_refs"] = deepcopy(admitted["current_payload_source_refs"])
    payload["query_source_hash"] = query_source_hash
    return payload


def probe_all_turn_manifest_parity(info, runtime_cache, turns):
    """Replay prepare(admit=False) from truncated state for all T01..T29 and check bit-exact SHA parity."""
    results = []
    for t in turns:
        with TemporaryDirectory(prefix=f"cm4_parity_t{t['turn']:02d}_") as sdir:
            engine, loaded = hb.boot_historical_engine(
                info,
                Path(sdir),
                truncate_after_seq=t["pre_seq"],
                runtime_cache=runtime_cache,
            )
            prep = engine.prepare(admit=False)
            exp_man = t["manifest"]
            got_man = prep["manifest"]
            payload_ok = got_man["payload_sha256"] == exp_man["payload_sha256"]
            schema_ok = got_man["schema_sha256"] == exp_man["schema_sha256"]
            prompt_ok = (
                got_man["cm_prompt_spec"]["rendered_prompt_sha256"]
                == exp_man["cm_prompt_spec"]["rendered_prompt_sha256"]
            )
            assert payload_ok and schema_ok and prompt_ok, (
                f"Parity mismatch at {t['turn_label']}: payload={payload_ok}, schema={schema_ok}, prompt={prompt_ok}"
            )
            results.append({
                "turn": t["turn_label"],
                "pre_seq": t["pre_seq"],
                "payload_sha256": got_man["payload_sha256"],
                "schema_sha256": got_man["schema_sha256"],
                "rendered_prompt_sha256": got_man["cm_prompt_spec"]["rendered_prompt_sha256"],
                "all_exact_match": True,
                "loaded_module_count": len(loaded),
            })
    return results


def _read_source_gate_from_db(db_path):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT seq, record FROM events ORDER BY seq").fetchall()
    finally:
        conn.close()
    last_gate = {}
    for _seq, rec_blob in rows:
        rec = json.loads(rec_blob)
        cm_ctx = rec.get("cm_context") or {}
        if "source_gate" in cm_ctx:
            last_gate = cm_ctx["source_gate"]
    return last_gate


def _get_query_paragraphs(info, runtime_cache):
    with TemporaryDirectory(prefix="cm4_qparas_") as tmp_sdir:
        tmp_eng, _ = hb.boot_historical_engine(info, Path(tmp_sdir), truncate_after_seq=5, runtime_cache=runtime_cache)
        return deepcopy(tmp_eng.harness.query_paragraphs)


def _find_requested_args_for_prop(turn_rec, prop_ref):
    act = turn_rec["req_result"]["action"]
    if act["action"] == "assess_source_needs":
        for it in act["args"]["assessments"]:
            if it["requested_args"].get("proposition_ref") == prop_ref:
                return deepcopy(it["requested_args"])
    elif act["action"] == "assess_source_need":
        ra = act["args"]["requested_args"]
        if ra.get("proposition_ref") == prop_ref:
            return deepcopy(ra)
    raise LookupError(f"Could not find requested_args for {prop_ref} in {turn_rec['turn_label']}")


def probe_11_supports_layers(info, runtime_cache, turns, query_source_hash, raw_bytes, qparas):
    """Run BOTH Layer A (source_gate.evaluate_bound) and Layer B (Engine.reply + execute_pending + DB reopen).

    Returns per-scenario positive results plus explicit negative rejection checks.
    """
    sg = importlib.import_module("pipeline_v2.experiments.context_manager_v2.source_gate")
    contracts = importlib.import_module("pipeline_v2.agent_harness.contracts")

    # Exact historical spans and offered wire proposition/support refs from events.sqlite3
    spec_cases = [
        ("N02", 14, "p000018@5559:5859.s2", [("attribution", "p000018@5559:5859.s1")], [[5559, 5750]]),
        ("N09", 1, "p000021.s5", [("attribution", "p000021.s1")], [[6705, 7008]]),
        ("N12", 4, "p000024@8591:9212.s2", [("attribution", "p000024@8591:9212.s1")], [[8591, 8868]]),
        ("N13", 5, "p000024@9212:9918.s1", [("attribution", "p000024@9212:9918.s3")], [[9855, 9918]]),
        ("N14", 5, "p000024@9212:9918.s2", [("attribution", "p000024@9212:9918.s3")], [[9855, 9918]]),
        ("N16", 7, "p000028@10475:11334.s2", [("attribution", "p000028@10475:11334.s1")], [[10475, 10892]]),
        ("N17", 7, "p000028@10475:11334.s3", [("attribution", "p000028@10475:11334.s1")], [[10475, 10892]]),
        ("N18", 7, "p000028@10475:11334.s4", [("attribution", "p000028@10475:11334.s1")], [[10475, 10892]]),
        ("N19", 9, "p000028@11334:12177.s1", [("attribution", "p000028@10475:10691.s1")], [[10475, 10691]]),
        (
            "N20",
            9,
            "p000028@11334:12177.s2",
            [("attribution", "p000028@10475:10691.s1"), ("citation", "p000028@11334:12177.s3")],
            [[10475, 10691], [11909, 12160]],
        ),
        ("N21", 9, "p000028@11334:12177.s3", [("attribution", "p000028@10475:10691.s1")], [[10475, 10691]]),
    ]

    turn_by_num = {t["turn"]: t for t in turns}
    positive_results = []
    for need_id, tnum, prop_ref, supports_spec, expected_spans in spec_cases:
        t = turn_by_num[tnum]
        payload = build_eval_payload(t, query_source_hash)
        orig_req = _find_requested_args_for_prop(t, prop_ref)
        mod_req = deepcopy(orig_req)
        mod_req["a_supports"] = [{"role": r, "span_ref": sref} for r, sref in supports_spec]

        # Layer A: direct historical evaluate_bound
        layer_a = sg.evaluate_bound(payload, mod_req, qparas)
        got_a_spans = [s["span_bytes"] for s in layer_a["a_supports"]]
        assert layer_a["status"] == "approved", f"{need_id} Layer A not approved: {layer_a}"
        assert layer_a["decision"] == "search_needed"
        assert got_a_spans == expected_spans, f"{need_id} Layer A spans mismatch: {got_a_spans} != {expected_spans}"
        for sup, exp_span in zip(layer_a["a_supports"], expected_spans):
            assert sup["text"].encode("utf-8") == raw_bytes[exp_span[0]:exp_span[1]]

        # Layer B: end-to-end Engine.prepare -> Engine.reply -> Engine.execute_pending -> reopen DB
        with TemporaryDirectory(prefix=f"cm4_layerb_{need_id}_") as sdir:
            engine, _ = hb.boot_historical_engine(
                info,
                Path(sdir),
                truncate_after_seq=t["pre_seq"],
                runtime_cache=runtime_cache,
            )
            prep = engine.prepare(admit=True)
            req_id = prep["request_id"]
            if t["req_result"]["action"]["action"] == "assess_source_needs":
                mod_action = {"action": "assess_source_needs", "args": {"items": [mod_req]}}
            else:
                mod_action = {"action": "assess_source_need", "args": mod_req}
            engine.reply(req_id, json.dumps(mod_action, ensure_ascii=False))
            pending_out = engine.execute_pending()

            reopened, _ = hb.boot_historical_engine(
                info,
                Path(sdir),
                clone_from_source=False,
                runtime_cache=runtime_cache,
            )
            source_gate_db = _read_source_gate_from_db(Path(sdir) / "events.sqlite3")
            persisted = source_gate_db[layer_a["source_need_ref"]]
            got_b_spans = [s["span_bytes"] for s in persisted["a_supports"]]
            assert persisted["status"] == "approved", f"{need_id} Layer B status={persisted['status']}"
            assert got_b_spans == expected_spans, f"{need_id} Layer B spans={got_b_spans} != {expected_spans}"
            for sup, exp_span in zip(persisted["a_supports"], expected_spans):
                assert sup["text"].encode("utf-8") == raw_bytes[exp_span[0]:exp_span[1]]

            # Also verify next prepare() keeps the persisted source_gate state intact
            _ = reopened.prepare(admit=False)
            eqb = persisted.get("embedding_query_budget") or {}
            if eqb:
                assert eqb.get("accepted") is True

        positive_results.append({
            "need_id": need_id,
            "turn": t["turn_label"],
            "proposition_ref": prop_ref,
            "injected_supports": mod_req["a_supports"],
            "expected_spans": expected_spans,
            "source_need_ref": layer_a["source_need_ref"],
            "layer_a_status": layer_a["status"],
            "layer_a_spans": got_a_spans,
            "layer_b_status": persisted["status"],
            "layer_b_spans": got_b_spans,
            "layer_b_embedding_query_budget": eqb,
            "layer_b_action_status": pending_out.get("status") if isinstance(pending_out, dict) else None,
        })

    # Negative tests on historical evaluate_bound to verify gate enforcement
    t09 = turn_by_num[9]
    t09_payload = build_eval_payload(t09, query_source_hash)
    base_n19 = _find_requested_args_for_prop(t09, "p000028@11334:12177.s1")
    negative_checks = []

    bad_ref_args = {**deepcopy(base_n19), "a_supports": [{"role": "attribution", "span_ref": "p000028@99999:99999.s1"}]}
    try:
        sg.evaluate_bound(t09_payload, bad_ref_args, qparas)
        raise AssertionError("Expected HarnessError for unoffered support span_ref")
    except contracts.HarnessError as exc:
        negative_checks.append({"case": "unoffered_span_ref", "rejected": True, "error": str(exc)})

    bad_role_args = {**deepcopy(base_n19), "a_supports": [{"role": "proposition", "span_ref": "p000028@10475:10691.s1"}]}
    try:
        sg.evaluate_bound(t09_payload, bad_role_args, qparas)
        raise AssertionError("Expected HarnessError for invalid support role")
    except contracts.HarnessError as exc:
        negative_checks.append({"case": "invalid_support_role", "rejected": True, "error": str(exc)})

    t03 = turn_by_num[3]
    t03_payload = build_eval_payload(t03, query_source_hash)
    t03_args = _find_requested_args_for_prop(t03, "p000021@7008:7213.s1")
    neg_only_ref = next(
        ref for ref, item in t03_payload["m6"]["source_gate_segments"].items() if item.get("negative_only")
    )
    bad_neg_args = {**deepcopy(t03_args), "a_supports": [{"role": "attribution", "span_ref": neg_only_ref}]}
    try:
        sg.evaluate_bound(t03_payload, bad_neg_args, qparas)
        raise AssertionError("Expected HarnessError for negative_only support ref")
    except contracts.HarnessError as exc:
        negative_checks.append({"case": "negative_only_support_ref", "rejected": True, "error": str(exc)})

    return {"positive": positive_results, "negative": negative_checks}


def probe_mech1_lead_in(info, raw_bytes):
    """Test frozen BoundaryIndex.leads and lead_in_span across all relevant 053591 paragraphs."""
    sb = importlib.import_module("pipeline_v2.experiments.context_manager_v2.source_boundaries")
    idx = sb.BoundaryIndex(raw_bytes)
    leads_all = [list(x) for x in idx.leads]
    assert leads_all == [[10475, 10691]], f"Unexpected full-doc leads: {leads_all}"

    checks = [
        ("N01/N02 [14] T14", 5559, 5232, None),
        ("N02 [14] within T14 window", 5750, 5559, None),
        ("N06/N07 [18] T03", 7008, 6705, None),
        ("N08 [18] T02 (s3 starts at 7213)", 7213, 6705, None),
        ("N12 [21] T04", 8868, 8591, None),
        ("N13/N14 [21] T05", 9212, 8591, None),
        ("N19/N20/N21 [25] T09", 11334, 10475, [10475, 10691]),
    ]
    rows = []
    for label, start, scope_start, expected in checks:
        got = idx.lead_in_span(start, scope_start)
        assert got == expected, f"Mech1 {label}: got={got}, expected={expected}"
        rows.append({
            "label": label,
            "start": start,
            "scope_start": scope_start,
            "expected": expected,
            "observed": got,
            "preceding_text": raw_bytes[scope_start:start].decode("utf-8"),
        })
    return {
        "module_path": sb.__file__,
        "all_leads_in_053591": leads_all,
        "only_lead_text": raw_bytes[10475:10691].decode("utf-8"),
        "checks": rows,
    }


def probe_mech2_survey_context_leak(turns):
    """Track cm_context.survey_context_spans and rendered [10475:10691] injection across T01..T29."""
    per_turn = []
    for t in turns:
        payload = t["rendered_payload"]
        excerpts = t["admitted"]["excerpts"]
        action_name = t["action_started"]["action"]["action"]
        cm_ctx = t["action_result"].get("cm_context") or {}
        after_spans = cm_ctx.get("survey_context_spans")
        para_spans = {
            ref: p["span_bytes"]
            for ref, p in (payload.get("m6", {}).get("a_paragraphs") or {}).items()
        }
        segments = payload.get("m6", {}).get("source_gate_segments") or {}
        has_10475_para = any(sp == [10475, 10691] for sp in para_spans.values())
        has_decary_seg = any(v["span_bytes"] == [10475, 10691] for v in segments.values())
        decary_in_excerpts = any(
            row.get("span_bytes") == [10475, 10691] for row in excerpts
        )
        per_turn.append({
            "turn": t["turn_label"],
            "action": action_name,
            "after_survey_context_spans": after_spans,
            "rendered_has_10475_10691_para": has_10475_para,
            "rendered_has_10475_10691_segment": has_decary_seg,
            "admitted_excerpts_has_10475_10691": decary_in_excerpts,
            "rendered_a_paragraphs": para_spans,
            "excerpts_count": len(excerpts),
        })

    leaked_turns = [
        row["turn"] for row in per_turn
        if int(row["turn"][1:]) >= 10 and row["rendered_has_10475_10691_para"]
    ]
    assert all(
        row["after_survey_context_spans"] == [[10475, 10691]]
        for row in per_turn if int(row["turn"][1:]) >= 9
    ), "Expected survey_context_spans == [[10475, 10691]] to remain set from T09 through T29"
    assert leaked_turns == [f"T{k:02d}" for k in range(10, 29)], f"Unexpected leaked turns: {leaked_turns}"
    return {
        "leaked_turns_count": len(leaked_turns),
        "leaked_turns": leaked_turns,
        "state_stuck_through_T29": True,
        "turns": per_turn,
    }


def _find_region_ref_for_span(turn_record, target_start):
    """Map wire alias rK -> canonical handle -> matching survey_region covering target_start."""
    manifest = turn_record["manifest"]
    wire = manifest.get("wire_aliases") or {}
    handles = manifest.get("handles") or {}
    for canonical_id, meta in handles.items():
        if isinstance(meta, dict) and meta.get("kind") == "survey_region":
            s, e = meta["span_bytes"]
            if s <= target_start < e:
                alias = next((k for k, v in wire.items() if v == canonical_id), None)
                return alias, canonical_id, [s, e]
    return None, None, None


def _run_engine_sequence(info, runtime_cache, pre_seq, action_builders, tag):
    """Replay sequence of simulated actions from pre_seq in isolated Engine, recording each step's next prepare."""
    trace = []
    with TemporaryDirectory(prefix=f"cm4_mech3_{tag}_") as sdir:
        engine, _ = hb.boot_historical_engine(
            info,
            Path(sdir),
            truncate_after_seq=pre_seq,
            runtime_cache=runtime_cache,
        )
        for step_idx, action_builder in enumerate(action_builders, 1):
            prep = engine.prepare(admit=True)
            req_id = prep["request_id"]
            rendered_with_m6 = {**prep["payload"], "m6": prep["manifest"]["dispatch_m6"]}
            action_obj = action_builder(prep, rendered_with_m6)
            engine.reply(req_id, json.dumps(action_obj, ensure_ascii=False))
            exec_res = engine.execute_pending()
            next_prep = engine.prepare(admit=False)
            next_m6 = next_prep["manifest"]["dispatch_m6"]
            db_gate = _read_source_gate_from_db(Path(sdir) / "events.sqlite3")
            schema_sup_enum = sorted({
                ref
                for opt in next_prep["manifest"]["schema"]["anyOf"]
                for ref in (
                    ((opt.get("properties") or {}).get("args") or {}).get("properties", {})
                    .get("a_supports", {})
                    .get("items", {})
                    .get("properties", {})
                    .get("span_ref", {})
                    .get("enum")
                    or []
                )
            })
            trace.append({
                "step": step_idx,
                "action_sent": action_obj,
                "exec_status": exec_res.get("status") if isinstance(exec_res, dict) else None,
                "exec_reason": exec_res.get("reason") if isinstance(exec_res, dict) else None,
                "db_source_gate_count": len(db_gate),
                "db_approved_needs": {
                    k: {
                        "proposition_span": v["proposition"]["span_bytes"],
                        "a_supports_spans": [s["span_bytes"] for s in v.get("a_supports", [])],
                        "status": v["status"],
                    }
                    for k, v in db_gate.items() if v.get("status") == "approved"
                },
                "next_turn_paragraphs": {
                    k: {
                        "handle": v.get("paragraph_handle"),
                        "span_bytes": v.get("span_bytes"),
                        "paragraph_coverage": v.get("paragraph_coverage"),
                    }
                    for k, v in (next_m6.get("a_paragraphs") or {}).items()
                },
                "next_turn_selectable_segments": {
                    k: {
                        "span_bytes": v.get("span_bytes"),
                        "proposition_selectable": v.get("proposition_selectable", True),
                        "negative_only": bool(v.get("negative_only")),
                        "citation_cue": bool(v.get("citation_cue")),
                    }
                    for k, v in (next_m6.get("source_gate_segments") or {}).items()
                },
                "next_turn_schema_a_supports_enum": schema_sup_enum,
                "next_turn_survey_read": next_m6.get("survey_read"),
                "next_turn_survey_reopened": deepcopy(next_prep["manifest"]["context"]["survey"].get("reopened")),
                "next_turn_window_boundaries": [
                    {
                        "span_bytes": w.get("span_bytes"),
                        "missing_prefix": w.get("missing_prefix"),
                        "missing_suffix": w.get("missing_suffix"),
                    }
                    for w in (next_m6.get("source_window_boundaries") or [])
                ],
                "next_turn_input_tokens": next_prep["manifest"]["cm_prompt_spec"]["input_tokens"],
            })
    return trace


def _has_span_covering(segs, start, end, *, require_prop_selectable=True):
    return [
        k for k, v in segs.items()
        if not v["negative_only"]
        and (v["proposition_selectable"] or not require_prop_selectable)
        and v["span_bytes"][0] <= start and end <= v["span_bytes"][1]
    ]


def probe_mech3_read_more_paths(info, runtime_cache, turns):
    """Test real isolated Engine feasibility of read_survey_region, reopen_source_region & need_more_context."""
    t_by_num = {t["turn"]: t for t in turns}

    r_p21_t02 = _find_region_ref_for_span(t_by_num[2], 6705)
    r_p21_t03 = _find_region_ref_for_span(t_by_num[3], 6705)
    r_p24_t05 = _find_region_ref_for_span(t_by_num[5], 8591)

    results = {}

    # 3A-1: pre-T02 (N08 p000021@7008:7310) read_survey_region on p000021 [6705:7619]
    assert r_p21_t02[0] is not None
    res_3a_t02 = _run_engine_sequence(
        info, runtime_cache, t_by_num[2]["pre_seq"],
        [lambda _p, _pl: {"action": "read_survey_region", "args": {"region_ref": r_p21_t02[0]}}],
        "3a_t02_read_region",
    )
    segs_3a_t02 = res_3a_t02[0]["next_turn_selectable_segments"]
    results["pre_T02_read_survey_region"] = {
        "region_ref": r_p21_t02,
        "trace": res_3a_t02,
        "contains_6705_7008": _has_span_covering(segs_3a_t02, 6705, 7008),
        "contains_7213_7310": _has_span_covering(segs_3a_t02, 7213, 7310),
    }

    # 3A-2: pre-T03 (N06/N07 p000021@7008:7213) read_survey_region on p000021 [6705:7619]
    assert r_p21_t03[0] is not None
    res_3a_t03 = _run_engine_sequence(
        info, runtime_cache, t_by_num[3]["pre_seq"],
        [lambda _p, _pl: {"action": "read_survey_region", "args": {"region_ref": r_p21_t03[0]}}],
        "3a_t03_read_region",
    )
    segs_3a_t03 = res_3a_t03[0]["next_turn_selectable_segments"]
    results["pre_T03_read_survey_region"] = {
        "region_ref": r_p21_t03,
        "trace": res_3a_t03,
        "contains_6705_7008": _has_span_covering(segs_3a_t03, 6705, 7008),
        "contains_7008_7213": _has_span_covering(segs_3a_t03, 7008, 7213),
    }

    # 3A-3: pre-T05 (N13/N14 p000024@9212:9918) read_survey_region on p000024 [8591:9918]
    assert r_p24_t05[0] is not None
    res_3a_t05 = _run_engine_sequence(
        info, runtime_cache, t_by_num[5]["pre_seq"],
        [lambda _p, _pl: {"action": "read_survey_region", "args": {"region_ref": r_p24_t05[0]}}],
        "3a_t05_read_region",
    )
    segs_3a_t05 = res_3a_t05[0]["next_turn_selectable_segments"]
    results["pre_T05_read_survey_region"] = {
        "region_ref": r_p24_t05,
        "trace": res_3a_t05,
        "contains_8591_8868": _has_span_covering(segs_3a_t05, 8591, 8868),
        "contains_9212_9774": _has_span_covering(segs_3a_t05, 9212, 9774),
    }

    # 3C: reopen_source_region on pre-T02 (r9) & pre-T05 (r14) -> queues for future turn, does NOT load into current window
    res_3c_t02 = _run_engine_sequence(
        info, runtime_cache, t_by_num[2]["pre_seq"],
        [lambda _p, _pl: {"action": "reopen_source_region", "args": {"region_ref": r_p21_t02[0]}}],
        "3c_t02_reopen",
    )
    res_3c_t05 = _run_engine_sequence(
        info, runtime_cache, t_by_num[5]["pre_seq"],
        [lambda _p, _pl: {"action": "reopen_source_region", "args": {"region_ref": r_p24_t05[0]}}],
        "3c_t05_reopen",
    )
    results["pre_T02_reopen_source_region"] = {
        "region_ref": r_p21_t02,
        "next_paragraphs": res_3c_t02[0]["next_turn_paragraphs"],
        "survey_reopened": res_3c_t02[0]["next_turn_survey_reopened"],
        "contains_6705_7008_as_support": _has_span_covering(res_3c_t02[0]["next_turn_selectable_segments"], 6705, 7008, require_prop_selectable=False),
    }
    results["pre_T05_reopen_source_region"] = {
        "region_ref": r_p24_t05,
        "next_paragraphs": res_3c_t05[0]["next_turn_paragraphs"],
        "survey_reopened": res_3c_t05[0]["next_turn_survey_reopened"],
        "contains_8591_8868_as_support": _has_span_covering(res_3c_t05[0]["next_turn_selectable_segments"], 8591, 8868, require_prop_selectable=False),
    }

    def _nmc_builder(target_min_start):
        def _build(_prep, payload):
            segs = payload["m6"]["source_gate_segments"]
            cand = sorted(
                (k, v) for k, v in segs.items()
                if not v.get("negative_only")
                and v.get("proposition_selectable", True)
                and v["span_bytes"][0] >= target_min_start
            )
            sref, seg = cand[0]
            return {
                "action": "assess_source_need",
                "args": {
                    "paragraph_ref": seg["paragraph_ref"],
                    "proposition_ref": sref,
                    "decision": "need_more_context",
                    "attribution": "unknown",
                    "reason_code": "attribution_unclear",
                    "reason": "Need preceding authority or speaker lead-in in this paragraph.",
                    "context_complete": False,
                    "sufficient_for_search": False,
                    "missing_context": "Preceding lead-in sentence missing from current window.",
                },
            }
        return _build

    def _approve_prop_with_left_support(prop_span, sup_spans):
        def _build(_prep, payload):
            segs = payload["m6"]["source_gate_segments"]
            s_prop = next(
                k for k, v in segs.items()
                if not v.get("negative_only") and v.get("proposition_selectable", True) and list(v["span_bytes"]) == prop_span
            )
            s_sups = [
                next(k for k, v in segs.items() if not v.get("negative_only") and list(v["span_bytes"]) == sp)
                for sp in sup_spans
            ]
            return {
                "action": "assess_source_need",
                "args": {
                    "paragraph_ref": segs[s_prop]["paragraph_ref"],
                    "proposition_ref": s_prop,
                    "decision": "search_needed",
                    "attribution": "quoted_source",
                    "reason_code": "quoted_authority",
                    "retrieval_query": "legal authority proposition extracted with expanded context",
                    "context_complete": True,
                    "sufficient_for_search": True,
                    "a_supports": [{"role": "attribution", "span_ref": s} for s in s_sups],
                },
            }
        return _build

    # 3B-1: pre-T02 need_more_context (2 steps + assess N08 [7213:7310] with [6705:7008])
    res_3b_t02 = _run_engine_sequence(
        info, runtime_cache, t_by_num[2]["pre_seq"],
        [_nmc_builder(7213), _nmc_builder(7213), _approve_prop_with_left_support([7213, 7310], [[6705, 7008]])],
        "3b_t02_nmc_2steps_then_approve",
    )
    approved_t02_joint = [
        v for v in res_3b_t02[2]["db_approved_needs"].values()
        if v["proposition_span"] == [7213, 7310] and v["a_supports_spans"] == [[6705, 7008]]
    ]
    assert len(approved_t02_joint) == 1
    results["pre_T02_need_more_context_2steps"] = {
        "step1_paragraphs": res_3b_t02[0]["next_turn_paragraphs"],
        "step1_support_6705_7008_in_schema": "p000021.s1" in res_3b_t02[0]["next_turn_schema_a_supports_enum"],
        "step2_paragraphs": res_3b_t02[1]["next_turn_paragraphs"],
        "step2_support_6705_7008_in_schema": "p000021.s1" in res_3b_t02[1]["next_turn_schema_a_supports_enum"],
        "step2_schema_a_supports_enum": res_3b_t02[1]["next_turn_schema_a_supports_enum"],
        "step3_joint_approved_count": len(approved_t02_joint),
        "step3_joint_record": approved_t02_joint[0],
        "trace": res_3b_t02,
    }

    # 3B-2: pre-T03 need_more_context (2 steps + assess N06 [7008:7125] with [6705:7008])
    res_3b_t03 = _run_engine_sequence(
        info, runtime_cache, t_by_num[3]["pre_seq"],
        [_nmc_builder(7008), _nmc_builder(7008), _approve_prop_with_left_support([7008, 7125], [[6705, 7008]])],
        "3b_t03_nmc_2steps_then_approve",
    )
    approved_t03_joint = [
        v for v in res_3b_t03[2]["db_approved_needs"].values()
        if v["proposition_span"] == [7008, 7125] and v["a_supports_spans"] == [[6705, 7008]]
    ]
    assert len(approved_t03_joint) == 1
    results["pre_T03_need_more_context_2steps"] = {
        "step1_paragraphs": res_3b_t03[0]["next_turn_paragraphs"],
        "step1_support_6705_7008_in_schema": "p000021.s1" in res_3b_t03[0]["next_turn_schema_a_supports_enum"],
        "step2_paragraphs": res_3b_t03[1]["next_turn_paragraphs"],
        "step2_support_6705_7008_in_schema": "p000021.s1" in res_3b_t03[1]["next_turn_schema_a_supports_enum"],
        "step2_schema_a_supports_enum": res_3b_t03[1]["next_turn_schema_a_supports_enum"],
        "step3_joint_approved_count": len(approved_t03_joint),
        "step3_joint_record": approved_t03_joint[0],
        "trace": res_3b_t03,
    }

    # 3B-3: pre-T05 need_more_context (1 step + assess N13 [9212:9774] with [8591:8868] and [8868:9212])
    res_3b_t05 = _run_engine_sequence(
        info, runtime_cache, t_by_num[5]["pre_seq"],
        [_nmc_builder(9212), _approve_prop_with_left_support([9212, 9774], [[8591, 8868], [8868, 9212]])],
        "3b_t05_nmc_1step_then_approve",
    )
    approved_t05_joint = [
        v for v in res_3b_t05[1]["db_approved_needs"].values()
        if v["proposition_span"] == [9212, 9774] and v["a_supports_spans"] == [[8591, 8868], [8868, 9212]]
    ]
    assert len(approved_t05_joint) == 1
    results["pre_T05_need_more_context_1step"] = {
        "step1_paragraphs": res_3b_t05[0]["next_turn_paragraphs"],
        "step1_schema_a_supports_enum": res_3b_t05[0]["next_turn_schema_a_supports_enum"],
        "step1_contains_8591_8868_as_support": _has_span_covering(res_3b_t05[0]["next_turn_selectable_segments"], 8591, 8868, require_prop_selectable=False),
        "step1_contains_8868_9212_as_support": _has_span_covering(res_3b_t05[0]["next_turn_selectable_segments"], 8868, 9212, require_prop_selectable=False),
        "step2_joint_approved_count": len(approved_t05_joint),
        "step2_joint_record": approved_t05_joint[0],
        "trace": res_3b_t05,
    }

    return results


def probe_mech4_completeness(info, runtime_cache, turns, query_source_hash, qparas):
    """Test sufficient_for_search / context_complete / paragraph_complete separation on T03 partial window."""
    sg = importlib.import_module("pipeline_v2.experiments.context_manager_v2.source_gate")
    t03 = next(t for t in turns if t["turn"] == 3)
    payload = build_eval_payload(t03, query_source_hash)
    # N06 historical requested_args: context_complete=True, sufficient_for_search omitted!
    base_n06 = _find_requested_args_for_prop(t03, "p000021@7008:7213.s1")
    assert "sufficient_for_search" not in base_n06 and base_n06["context_complete"] is True

    variants = []
    # 1. Exact historical trace args (context_complete=True, sufficient_for_search omitted on partial window full=False)
    r1 = sg.evaluate_bound(payload, deepcopy(base_n06), qparas)
    assert r1["status"] == "approved" and r1["decision"] == "search_needed"
    assert r1["paragraph_complete"] is False and r1["context_complete"] is False and r1["sufficient_for_search"] is True
    variants.append(("historical_omitted_suff_ctx_true_on_partial", r1))

    # 2. Explicit sufficient_for_search=True + context_complete=False on partial window -> STILL approved!
    a2 = {**deepcopy(base_n06), "context_complete": False, "sufficient_for_search": True}
    r2 = sg.evaluate_bound(payload, a2, qparas)
    assert r2["status"] == "approved" and r2["decision"] == "search_needed"
    assert r2["paragraph_complete"] is False and r2["context_complete"] is False and r2["sufficient_for_search"] is True
    variants.append(("explicit_suff_true_ctx_false_on_partial", r2))

    # 3. Explicit sufficient_for_search=False + context_complete=True -> downgraded to need_more_context
    a3 = {**deepcopy(base_n06), "context_complete": True, "sufficient_for_search": False}
    r3 = sg.evaluate_bound(payload, a3, qparas)
    assert r3["status"] == "unresolved" and r3["decision"] == "need_more_context"
    assert r3["sufficient_for_search"] is False
    variants.append(("explicit_suff_false_ctx_true", r3))

    # 4. sufficient_for_search omitted + context_complete=False -> defaults sufficient_for_search=False -> unresolved
    a4 = {**deepcopy(base_n06), "context_complete": False}
    r4 = sg.evaluate_bound(payload, a4, qparas)
    assert r4["status"] == "unresolved" and r4["decision"] == "need_more_context"
    assert r4["sufficient_for_search"] is False
    variants.append(("omitted_suff_ctx_false", r4))

    return [
        {
            "variant": label,
            "decision": r["decision"],
            "status": r["status"],
            "paragraph_complete": r["paragraph_complete"],
            "context_complete": r["context_complete"],
            "sufficient_for_search": r["sufficient_for_search"],
            "validation_message": r.get("validation_message"),
        }
        for label, r in variants
    ]


def probe_mech5_citation_cues(raw_bytes):
    """Verify citation_lookup.literal_citations coverage vs self_citation header identity coupling."""
    cl = importlib.import_module("pipeline_v2.experiments.context_manager_v2.citation_lookup")

    spans = [
        ("N03 [15]", 5861, 6217, "[2008] F.C.J. No. 601"),
        ("N04 [17]", 6219, 6703, "Imm. L.R. (3d) 52, 324 F.T.R. 71, [2004] F.C.J. No. 1739 (QL)"),
        ("N10 [20]", 8168, 8589, "[2008] F.C.J. No. 1014 & [2005] F.C.J. No. 366 (QL)"),
        ("N12 [21]", 8591, 8868, "[2007] F.C.J. No. 882 (QL) & [2008] F.C.J. No 564 (QL)"),
        ("N15 [25]", 10475, 10892, "(1994), 120 D.L.R (4th) 139"),
        ("N21 [25]", 11909, 12160, "[1995] 3 S.C.R. vii"),
    ]
    rows = []
    for label, s, e, desc in spans:
        sub = raw_bytes[s:e].decode("utf-8")
        cues = cl.literal_citations(sub)
        matched_texts = [sub.encode("utf-8")[l:r].decode("utf-8") for l, r in cues]
        rows.append({
            "label": label,
            "span_bytes": [s, e],
            "contains_citations": desc,
            "literal_citations_matched": matched_texts,
        })

    assert rows[0]["literal_citations_matched"] == []
    assert rows[1]["literal_citations_matched"] == ["324 F.T.R. 71"]
    assert rows[2]["literal_citations_matched"] == []
    assert rows[3]["literal_citations_matched"] == []
    assert rows[4]["literal_citations_matched"] == []
    assert rows[5]["literal_citations_matched"] == []

    header_neutral = b"Citation: 2008 FC 500\nDate: 20080501\nDocket: IMM-1234-07\n\n[1] Text.\n"
    header_fcj = b"Citation: [2008] F.C.J. No. 601\nDate: 20080501\nDocket: IMM-1234-07\n\n[1] Text.\n"
    self_053591 = cl.self_citation(raw_bytes)
    self_neutral = cl.self_citation(header_neutral)
    self_fcj = cl.self_citation(header_fcj)
    assert self_053591 is None
    assert self_neutral is not None and self_neutral[0] == "2008FC500"
    assert self_fcj is None
    assert cl.explicit_citation_key("324 F.T.R. 71") == "324FTR71"
    assert cl.explicit_citation_key("[2008] F.C.J. No. 601") is None

    return {
        "module_path": cl.__file__,
        "regex_pattern": cl._CITATION.pattern,
        "a_citation_pattern": cl._A_CITATION.pattern,
        "source_053591_checks": rows,
        "self_citation_coupling": {
            "053591_header_result": self_053591,
            "neutral_header_key": list(self_neutral),
            "fcj_reporter_header_self_citation": self_fcj,
            "explicit_key_324_ftr_71": cl.explicit_citation_key("324 F.T.R. 71"),
            "explicit_key_2008_fcj_601": cl.explicit_citation_key("[2008] F.C.J. No. 601"),
        },
    }


def run_all_mechanisms(info, runtime_cache, raw_bytes, turns, query_source_hash):
    """Execute all isolated host and mechanism probes and return structured dict."""
    qparas = _get_query_paragraphs(info, runtime_cache)
    supports = probe_11_supports_layers(info, runtime_cache, turns, query_source_hash, raw_bytes, qparas)
    mech1 = probe_mech1_lead_in(info, raw_bytes)
    mech2 = probe_mech2_survey_context_leak(turns)
    mech3 = probe_mech3_read_more_paths(info, runtime_cache, turns)
    mech4 = probe_mech4_completeness(info, runtime_cache, turns, query_source_hash, qparas)
    mech5 = probe_mech5_citation_cues(raw_bytes)
    return {
        "supports_11": supports,
        "mech1_lead_in": mech1,
        "mech2_survey_context_leak": mech2,
        "mech3_read_more_paths": mech3,
        "mech4_completeness": mech4,
        "mech5_citation_cues": mech5,
    }


if __name__ == "__main__":
    run_created, turns = load_turn_records()
    query_source_hash = run_created["config"]["identity"]["query_source_hash"]
    with hb.isolated_historical_env() as info:
        cache = {}
        raw_bytes = (info["staged_root"] / "data/task1_train_files_2026/cases/053591.txt").read_bytes()
        parity = probe_all_turn_manifest_parity(info, cache, turns)
        res = run_all_mechanisms(info, cache, raw_bytes, turns, query_source_hash)
        loaded_after = hb.verify_loaded_modules(info)

    print(f"PARITY ALL TURNS: {len(parity)}/{len(turns)} exact matches")
    print(f"LOADED ISOLATED MODULES: {len(loaded_after)} (source_gate={next(m['sha256'][:12] for m in loaded_after if m['module'].endswith('.source_gate'))})")
    print("SUPPORTS POS:", len(res["supports_11"]["positive"]), "NEG:", len(res["supports_11"]["negative"]))
    print("MECH1 all_leads:", res["mech1_lead_in"]["all_leads_in_053591"])
    for r in res["mech1_lead_in"]["checks"]:
        print("  MECH1:", r["label"], "->", r["observed"])
    print("MECH2 leaked_turns:", res["mech2_survey_context_leak"]["leaked_turns_count"], res["mech2_survey_context_leak"]["leaked_turns"])
    for k in ("pre_T02_read_survey_region", "pre_T03_read_survey_region", "pre_T05_read_survey_region"):
        v = res["mech3_read_more_paths"][k]
        print("  MECH3A", k, "alias=", v["region_ref"][0], "next_paras=", v["trace"][0]["next_turn_paragraphs"], "left_ok=", [kk for kk in v if kk.startswith("contains_") and v[kk]])
    for k in ("pre_T02_reopen_source_region", "pre_T05_reopen_source_region"):
        print("  MECH3C", k, res["mech3_read_more_paths"][k])
    for k in ("pre_T02_need_more_context_2steps", "pre_T03_need_more_context_2steps", "pre_T05_need_more_context_1step"):
        v = res["mech3_read_more_paths"][k]
        print("  MECH3B", k, {kk: vv for kk, vv in v.items() if kk != "trace"})
    for r in res["mech4_completeness"]:
        print("  MECH4:", r)
    for r in res["mech5_citation_cues"]["source_053591_checks"]:
        print("  MECH5:", r["label"], "matched=", r["literal_citations_matched"])
    print("MECH5 self_citation:", res["mech5_citation_cues"]["self_citation_coupling"])
