"""Analyze bounded Modal pilot results against curated dossiers, AG reference labels, and train gold."""

import json
from pathlib import Path
import sqlite3

OUT_DIR = Path(__file__).resolve().parent
DOSSIERS_PATH = OUT_DIR / "dossiers.json"
PILOT_DIR = OUT_DIR / "pilot_v1"
SUMMARY_PATH = PILOT_DIR / "pilot_run_summary.json"
INSPECTION_PATH = OUT_DIR / "discovery_5queries_inspection.json"
DEEP_PATH = OUT_DIR / "discovery_5queries_deep.json"


def main():
    dossiers_doc = json.loads(DOSSIERS_PATH.read_text(encoding="utf-8"))
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    inspection = json.loads(INSPECTION_PATH.read_text(encoding="utf-8")) if INSPECTION_PATH.exists() else None
    deep = json.loads(DEEP_PATH.read_text(encoding="utf-8")) if DEEP_PATH.exists() else None

    dossiers = dossiers_doc["dossiers"]
    by_pair = {(d["query_id"], d["candidate_id"]): d for d in dossiers}

    rows = []
    usage_totals = {
        "requests": 0,
        "retries": 0,
        "actions": 0,
        "admitted_input_tokens": 0,
        "reported_input_tokens": 0,
        "reported_output_tokens": 0,
        "charged_input_tokens": 0,
        "charged_output_tokens": 0,
        "observed_transport_elapsed_ms": 0.0,
        "reported_provider_latency_ms": 0.0,
        "unknown_receipts": 0,
        "errors": 0,
        "truncations": 0,
    }
    receipts_sum_in = 0
    receipts_sum_out = 0
    receipts_sum_lat = 0.0

    for q_entry in summary["queries"]:
        qid = q_entry["query_id"]
        rep_path = Path(q_entry["report_path"])
        if not rep_path.is_absolute():
            rep_path = Path(__file__).resolve().parents[3] / rep_path
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        res = rep["result"]
        u = res["usage"]
        for k in (
            "requests", "retries", "actions",
            "admitted_input_tokens", "reported_input_tokens", "reported_output_tokens",
            "charged_input_tokens", "charged_output_tokens",
            "observed_transport_elapsed_ms", "reported_provider_latency_ms", "unknown_receipts",
        ):
            usage_totals[k] += u.get(k, 0)

        receipts = q_entry["receipts"]
        for r in receipts:
            receipts_sum_in += r.get("input_tokens") or 0
            receipts_sum_out += r.get("output_tokens") or 0
            receipts_sum_lat += r.get("latency_ms") or 0.0
            if r.get("status") != "received":
                usage_totals["errors"] += 1
            if r.get("finish_reason") == "length":
                usage_totals["truncations"] += 1

        # Match assessments in fixed order with receipts
        assessments = res["assessments"]
        for idx, (ass, rec) in enumerate(zip(assessments, receipts)):
            cid = ass["candidate_id"]
            dos = by_pair[(qid, cid)]
            ag = dos["ag_proposed_label"]
            pred_rel = ass["case_relation"]
            pred_loc = ass["passage_location"]
            ag_rel = ag["ag_proposed_case_relation"]
            ag_loc = ag["ag_proposed_passage_location"]

            # Inspect target sqlite event log too
            ctx = next(c for c in res["assessment_contexts"] if c["candidate_id"] == cid and c["source_need_id"] == ass["source_need_id"])
            t_dir = Path(ctx["run_dir"])
            if not t_dir.is_absolute():
                t_dir = Path(__file__).resolve().parents[3] / t_dir
            ev_kinds = []
            db_path = t_dir / "events.sqlite3"
            if db_path.exists():
                with sqlite3.connect(db_path) as conn:
                    for (blob,) in conn.execute("SELECT record FROM events ORDER BY seq"):
                        obj = json.loads(blob.decode("utf-8"))
                        ev_kinds.append(obj.get("kind") or ("init" if "config" in obj else "unknown"))

            rows.append({
                "dossier_id": dos["dossier_id"],
                "query_id": qid,
                "candidate_id": cid,
                "source_need_id": ass["source_need_id"],
                "train_gold_noticed": dos["train_gold_noticed"],
                "ag_proposed_case_relation": ag_rel,
                "ag_proposed_passage_location": ag_loc,
                "model_case_relation": pred_rel,
                "model_passage_location": pred_loc,
                "model_reason": ass["reason"],
                "model_reason_len": len(ass["reason"]),
                "model_speaker_recorded": ass["speaker"],
                "relation_matches_ag": pred_rel == ag_rel,
                "location_matches_ag": pred_loc == ag_loc,
                "input_tokens": rec["input_tokens"],
                "output_tokens": rec["output_tokens"],
                "latency_ms": round(rec["latency_ms"], 1),
                "finish_reason": rec["finish_reason"],
                "call_id": rec["call_id"],
                "event_kinds": ev_kinds,
            })

    rel_labels = ["supported", "plausible", "similarity_only", "contradicted", "unknown"]
    rel_cm = {g: {p: 0 for p in rel_labels} for g in rel_labels}
    for r in rows:
        rel_cm[r["ag_proposed_case_relation"]][r["model_case_relation"]] += 1

    loc_labels = ["pinpoint", "bounded", "unresolved"]
    loc_cm = {g: {p: 0 for p in loc_labels} for g in loc_labels}
    for r in rows:
        loc_cm[r["ag_proposed_passage_location"]][r["model_passage_location"]] += 1

    # Diagnostic gold alignment (treating supported/plausible as positive)
    pos_set = {"supported", "plausible"}
    tp = sum(1 for r in rows if r["train_gold_noticed"] and r["model_case_relation"] in pos_set)
    fn = sum(1 for r in rows if r["train_gold_noticed"] and r["model_case_relation"] not in pos_set)
    fp = sum(1 for r in rows if not r["train_gold_noticed"] and r["model_case_relation"] in pos_set)
    tn = sum(1 for r in rows if not r["train_gold_noticed"] and r["model_case_relation"] not in pos_set)

    # Compare M5 default vs full-query BM25 vs all-paragraph BM25 from inspection files
    baseline_matrix = {}
    if inspection:
        m5_pool_tp = m5_opened_tp = m5_gold = m5_pool = m5_opened_total = 0
        case_top10 = case_top20 = case_top50 = case_top100 = 0
        pass_top10 = pass_top20 = pass_top50 = pass_top100 = 0
        per_query_baseline = []
        for q in inspection:
            gold_cnt = q["gold_count"]
            m5_gold += gold_cnt
            m5_pool += q["fixed_schedule_candidates"]
            m5_opened_total += len(q["fixed_schedule_opened"])
            m5_pool_tp += len(q["gold_in_fixed_pool"])
            m5_opened_tp += len(q["gold_opened_by_fixed"])

            cr = q["gold_ranks_case_bm25_top100"]
            pr = q["gold_ranks_passage_bm25_top100"]
            c10 = sum(1 for r in cr.values() if r is not None and r <= 10)
            c20 = sum(1 for r in cr.values() if r is not None and r <= 20)
            c50 = sum(1 for r in cr.values() if r is not None and r <= 50)
            c100 = sum(1 for r in cr.values() if r is not None and r <= 100)
            p10 = sum(1 for r in pr.values() if r is not None and r <= 10)
            p20 = sum(1 for r in pr.values() if r is not None and r <= 20)
            p50 = sum(1 for r in pr.values() if r is not None and r <= 50)
            p100 = sum(1 for r in pr.values() if r is not None and r <= 100)
            case_top10 += c10
            case_top20 += c20
            case_top50 += c50
            case_top100 += c100
            pass_top10 += p10
            pass_top20 += p20
            pass_top50 += p50
            pass_top100 += p100
            per_query_baseline.append({
                "query_id": q["query_id"],
                "gold_count": gold_cnt,
                "m5_default_pool_size": q["fixed_schedule_candidates"],
                "m5_default_pool_gold": len(q["gold_in_fixed_pool"]),
                "m5_default_opened_gold": len(q["gold_opened_by_fixed"]),
                "full_query_case_bm25_top20": c20,
                "full_query_case_bm25_top100": c100,
                "full_query_passage_bm25_top20": p20,
                "full_query_passage_bm25_top100": p100,
            })

        baseline_matrix = {
            "total_gold_across_5_queries": m5_gold,
            "m5_default_fixed_schedule": {
                "executed": True,
                "pool_size_total": m5_pool,
                "opened_total": m5_opened_total,
                "pool_gold_recall_count": m5_pool_tp,
                "pool_gold_recall_rate": round(m5_pool_tp / m5_gold, 4),
                "opened_gold_recall_count": m5_opened_tp,
                "opened_gold_recall_rate": round(m5_opened_tp / m5_gold, 4),
            },
            "full_query_case_bm25": {
                "executed": True,
                "top10_gold_recall": case_top10,
                "top10_rate": round(case_top10 / m5_gold, 4),
                "top20_gold_recall": case_top20,
                "top20_rate": round(case_top20 / m5_gold, 4),
                "top50_gold_recall": case_top50,
                "top50_rate": round(case_top50 / m5_gold, 4),
                "top100_gold_recall": case_top100,
                "top100_rate": round(case_top100 / m5_gold, 4),
            },
            "full_query_passage_bm25": {
                "executed": True,
                "top10_gold_recall": pass_top10,
                "top10_rate": round(pass_top10 / m5_gold, 4),
                "top20_gold_recall": pass_top20,
                "top20_rate": round(pass_top20 / m5_gold, 4),
                "top50_gold_recall": pass_top50,
                "top50_rate": round(pass_top50 / m5_gold, 4),
                "top100_gold_recall": pass_top100,
                "top100_rate": round(pass_top100 / m5_gold, 4),
            },
            "per_query": per_query_baseline,
        }
    if deep:
        all_p_case_tp = 0
        all_p_pass_tp = 0
        union_all_p = 0
        total_g = 0
        for q in deep:
            total_g += q["gold_count"]
            for gid, hits in q["gold_hits_across_all_a_paragraphs"].items():
                has_case = any(h["channel"] == "case" and h["rank"] <= 10 for h in hits)
                has_pass = any(h["channel"] == "passage" and h["rank"] <= 10 for h in hits)
                if has_case:
                    all_p_case_tp += 1
                if has_pass:
                    all_p_pass_tp += 1
                if has_case or has_pass:
                    union_all_p += 1
        baseline_matrix["all_paragraphs_lexical_scan_top10_per_para"] = {
            "executed": True,
            "total_gold": total_g,
            "case_bm25_top10_gold_recall": all_p_case_tp,
            "passage_bm25_top10_gold_recall": all_p_pass_tp,
            "union_case_or_passage_top10_gold_recall": union_all_p,
            "union_rate": round(union_all_p / total_g, 4),
        }

    analysis = {
        "pilot_metadata": {
            "app": summary["app"],
            "model": summary["model"],
            "model_revision": summary["model_revision"],
            "vllm_version": summary["vllm_version"],
            "tokenizer_fingerprint": summary["tokenizer_fingerprint"],
            "prompt_fingerprint": summary["prompt_fingerprint"],
            "dossier_count": len(rows),
        },
        "usage_reconciliation": {
            **usage_totals,
            "receipts_count": len(summary["all_receipts"]),
            "receipts_sum_input_tokens": receipts_sum_in,
            "receipts_sum_output_tokens": receipts_sum_out,
            "receipts_sum_latency_ms": round(receipts_sum_lat, 2),
            "usage_matches_receipts": (
                usage_totals["reported_input_tokens"] == receipts_sum_in
                and usage_totals["reported_output_tokens"] == receipts_sum_out
                and usage_totals["requests"] == len(summary["all_receipts"])
            ),
            "startup_seconds": round(summary["all_receipts"][0]["startup_seconds"], 3),
        },
        "metrics": {
            "exact_case_relation_vs_ag": sum(1 for r in rows if r["relation_matches_ag"]),
            "exact_case_relation_rate": round(sum(1 for r in rows if r["relation_matches_ag"]) / len(rows), 4),
            "exact_passage_location_vs_ag": sum(1 for r in rows if r["location_matches_ag"]),
            "exact_passage_location_rate": round(sum(1 for r in rows if r["location_matches_ag"]) / len(rows), 4),
            "case_relation_confusion_vs_ag": rel_cm,
            "passage_location_confusion_vs_ag": loc_cm,
            "curated_diagnostic_gold_binary_supported_or_plausible": {"tp": tp, "fn": fn, "fp": fp, "tn": tn},
        },
        "mismatches_vs_ag": [r for r in rows if not r["relation_matches_ag"] or not r["location_matches_ag"]],
        "per_dossier": rows,
        "baseline_matrix": baseline_matrix,
    }

    out_path = PILOT_DIR / "pilot_analysis.json"
    out_path.write_text(json.dumps(analysis, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "usage_reconciliation": analysis["usage_reconciliation"],
        "metrics": analysis["metrics"],
        "mismatches": [
            {
                "id": r["dossier_id"],
                "gold": r["train_gold_noticed"],
                "ag": f"{r['ag_proposed_case_relation']}/{r['ag_proposed_passage_location']}",
                "model": f"{r['model_case_relation']}/{r['model_passage_location']}",
                "reason": r["model_reason"],
            }
            for r in analysis["mismatches_vs_ag"]
        ],
        "baseline_matrix": baseline_matrix,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
