"""Examine the 5 discovery queries, their gold cases, and top BM25/M5 retrieval hits."""

from contextlib import closing
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline_v2.full_search.source_tools import SourceToolsSession
from pipeline_v2.sparse_bm25.index import SparseSession


SUPPRESSED_RE = re.compile(r"<FRAGMENT_SUPPRESSED>|\[?\d{4}\]?\s+\d*\s*(?:F\.C\.|F\.C\.A\.|F\.T\.R\.|S\.C\.R\.|SCC|FCA|FC|CanLII|D\.L\.R\.|N\.R\.|Imm\. L\.R\.)[^\n]{0,60}")


def inspect_case(sources, case_id):
    raw = sources._raw(case_id)
    text = raw.decode("utf-8")
    cmap = sources.case_map(case_id, offset=0, limit=100)
    total = cmap["total"]
    items = list(cmap["items"])
    while cmap["next_offset"] is not None:
        cmap = sources.case_map(case_id, offset=cmap["next_offset"], limit=100)
        items.extend(cmap["items"])
    anchor_items = [it for it in items if it.get("anchor_refs")]
    return {
        "case_id": case_id,
        "bytes": len(raw),
        "total_units": total,
        "anchor_unit_count": len(anchor_items),
        "anchor_handles": [it["handle"] for it in anchor_items[:15]],
        "first_300_chars": text[:300].replace("\r\n", " "),
        "citation_matches_in_raw": SUPPRESSED_RE.findall(text)[:15],
    }


def main():
    labels = json.loads((ROOT / "data/task1_train_files_2026/clean_task1_train_labels_2026.json").read_text(encoding="utf-8"))
    queries = ["017984.txt", "090579.txt", "021095.txt", "078522.txt", "013909.txt"]

    out = []
    with closing(SparseSession(ROOT)) as lexical:
        with closing(SourceToolsSession(ROOT, snapshot=lexical)) as sources:
            for q in queries:
                q_info = inspect_case(sources, q)
                gold = labels[q]
                gold_infos = []
                for g in gold:
                    gi = inspect_case(sources, g)
                    gold_infos.append(gi)

                # Search corpus using ALL anchor paragraphs of A (or up to 10) to see where gold ranks
                cmap = sources.case_map(q, offset=0, limit=100)
                items = list(cmap["items"])
                while cmap["next_offset"] is not None:
                    cmap = sources.case_map(q, offset=cmap["next_offset"], limit=100)
                    items.extend(cmap["items"])

                gold_set = set(gold)
                anchor_hits_for_gold = {g: [] for g in gold}
                hard_non_gold = {}
                for it in items:
                    if it.get("unit_kind") != "paragraph":
                        continue
                    previews = [p["text"] for p in it.get("previews", []) if p["text"].strip()]
                    if not previews:
                        continue
                    ptext = previews[0]
                    for ch in ("case", "passage"):
                        res = lexical.search(ptext, ch, 10, q, unique_cases=True)
                        for r, h in enumerate(res["hits"], 1):
                            cid = h["case_id"]
                            if cid in gold_set:
                                anchor_hits_for_gold[cid].append({
                                    "a_handle": it["handle"],
                                    "a_marker": it.get("observed_marker"),
                                    "a_has_anchor": bool(it.get("anchor_refs")),
                                    "channel": ch,
                                    "rank": r,
                                    "score": round(h["score"], 3),
                                    "b_passage_id": h.get("passage_id"),
                                    "b_span": h.get("span_bytes"),
                                })
                            elif r <= 3:
                                hard_non_gold.setdefault(cid, []).append({
                                    "a_handle": it["handle"],
                                    "a_marker": it.get("observed_marker"),
                                    "channel": ch,
                                    "rank": r,
                                    "score": round(h["score"], 3),
                                    "b_passage_id": h.get("passage_id"),
                                })

                top_hard = sorted(
                    ((cid, len(sigs), min(s["rank"] for s in sigs), max(s["score"] for s in sigs), sigs[:3])
                     for cid, sigs in hard_non_gold.items()),
                    key=lambda x: (-x[1], x[2], -x[3])
                )[:10]

                out.append({
                    "query": q_info,
                    "gold_count": len(gold),
                    "gold_details": gold_infos,
                    "gold_hits_across_all_a_paragraphs": anchor_hits_for_gold,
                    "top10_hard_non_gold_across_a_paragraphs": [
                        {"case_id": c, "hit_count": cnt, "best_rank": br, "max_score": ms, "sample_sigs": s}
                        for c, cnt, br, ms, s in top_hard
                    ],
                })
                print(f"=== {q} (bytes={q_info['bytes']}, units={q_info['total_units']}, anchors={q_info['anchor_unit_count']}, gold={len(gold)}) ===")
                for g in gold:
                    gh = anchor_hits_for_gold[g]
                    best = min((h["rank"] for h in gh), default=None)
                    print(f"  GOLD {g}: {len(gh)} paragraph hits (best rank={best}), sample={gh[:2]}")
                print(f"  TOP HARD NON-GOLD: {[(c, cnt, br) for c, cnt, br, _, _ in top_hard[:5]]}")

    path = ROOT / "pipeline_v2/reviews/m5_discovery_review_v1/discovery_5queries_deep.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Saved:", path)


if __name__ == "__main__":
    main()
