"""Inspect the first 5 discovery queries, gold labels, exposure, and M5 fixed baseline retrieval."""

from contextlib import closing
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline_v2.full_search.source_tools import SourceToolsSession
from pipeline_v2.m4 import M3Tools
from pipeline_v2.m5 import FixedSchedule, run_fixed_baseline
from pipeline_v2.sparse_bm25.index import SparseSession


def main():
    root = ROOT
    cohort = json.loads((root / "pipeline_v2/artifacts/m0_20261105_v2/cohort.json").read_text(encoding="utf-8"))
    ledger = json.loads((root / "pipeline_v2/artifacts/m0_20261105_v2/exposure_ledger.json").read_text(encoding="utf-8"))
    labels = json.loads((root / "data/task1_train_files_2026/clean_task1_train_labels_2026.json").read_text(encoding="utf-8"))

    first5 = cohort["discovery_queries"][:5]
    holdout = set(cohort["holdout_queries"])
    excluded = {e["query_id"] if isinstance(e, dict) and "query_id" in e else (e.get("case_id") if isinstance(e, dict) else e) for e in cohort["excluded_queries"]}
    ledger_by_id = {e["case_id"]: e["reasons"] for e in ledger["entries"]}

    summary = []
    with closing(SparseSession(root)) as lexical:
        with closing(SourceToolsSession(root, snapshot=lexical)) as sources:
            for q in first5:
                gold = labels.get(q, [])
                gold_set = set(gold)
                assert q not in holdout, f"{q} in holdout!"
                assert q not in excluded, f"{q} in excluded!"
                # Run M5 live-like settings (byte_budget=2048, map_limit=5)
                tools = M3Tools(sources, lexical, q, byte_budget=2048, map_limit=5)
                res = run_fixed_baseline(tools)
                cands = [p["candidate_id"] for p in res["pairs"]]
                opened = [p["candidate_id"] for p in res["pairs"] if p["open_status"] in {"opened", "partial"}]
                gold_in_pool = [c for c in cands if c in gold_set]
                gold_opened = [c for c in opened if c in gold_set]
                non_gold_opened = [c for c in opened if c not in gold_set]
                non_gold_top = [c for c in cands if c not in gold_set][:10]

                # Also check case-level and passage-level BM25 using full query (first 8000 chars) for gold coverage
                q_text = (root / "data/task1_train_files_2026/cases" / q).read_text(encoding="utf-8")
                case_bm25 = lexical.search(q_text[:8000], "case", 100, q, unique_cases=True)
                case_hits = [h["case_id"] for h in case_bm25["hits"]]
                gold_ranks_case_bm25 = {g: (case_hits.index(g) + 1 if g in case_hits else None) for g in gold}
                passage_bm25 = lexical.search(q_text[:8000], "passage", 100, q, unique_cases=True)
                passage_hits = [h["case_id"] for h in passage_bm25["hits"]]
                gold_ranks_passage_bm25 = {g: (passage_hits.index(g) + 1 if g in passage_hits else None) for g in gold}

                entry = {
                    "query_id": q,
                    "ledger_exposure": ledger_by_id.get(q, []),
                    "gold_count": len(gold),
                    "gold": gold,
                    "gold_exposure_in_ledger": {g: len(ledger_by_id.get(g, [])) for g in gold},
                    "fixed_schedule_needs": len(res["source_needs"]),
                    "fixed_schedule_candidates": len(cands),
                    "fixed_schedule_opened": opened,
                    "gold_in_fixed_pool": gold_in_pool,
                    "gold_opened_by_fixed": gold_opened,
                    "non_gold_opened_by_fixed": non_gold_opened,
                    "non_gold_top10_fixed": non_gold_top,
                    "gold_ranks_case_bm25_top100": gold_ranks_case_bm25,
                    "gold_ranks_passage_bm25_top100": gold_ranks_passage_bm25,
                    "top10_case_bm25": case_hits[:10],
                    "top10_passage_bm25": passage_hits[:10],
                    "fixed_coverage": res["coverage"],
                }
                summary.append(entry)
                print(json.dumps({
                    "q": q,
                    "gold_cnt": len(gold),
                    "needs": len(res["source_needs"]),
                    "cands": len(cands),
                    "gold_in_pool": gold_in_pool,
                    "gold_opened": gold_opened,
                    "non_gold_opened": non_gold_opened,
                    "gold_ranks_case_bm25": gold_ranks_case_bm25,
                }, ensure_ascii=False))

    out = root / "pipeline_v2/reviews/m5_discovery_review_v1/discovery_5queries_inspection.json"
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Saved:", out)


if __name__ == "__main__":
    main()
