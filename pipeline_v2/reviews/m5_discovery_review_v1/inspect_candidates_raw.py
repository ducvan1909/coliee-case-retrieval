"""Inspect raw A and B paragraphs for positive and hard non-gold candidates across the 5 discovery queries."""

from contextlib import closing
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline_v2.full_search.source_tools import SourceToolsSession
from pipeline_v2.sparse_bm25.index import SparseSession


def full_case_text(sources, case_id):
    return sources._raw(case_id).decode("utf-8")


def full_case_map(sources, case_id):
    cmap = sources.case_map(case_id, offset=0, limit=100)
    items = list(cmap["items"])
    while cmap["next_offset"] is not None:
        cmap = sources.case_map(case_id, offset=cmap["next_offset"], limit=100)
        items.extend(cmap["items"])
    return items


def read_excerpt(sources, case_id, span_bytes):
    res = sources.open_source(case_id, start_byte=span_bytes[0], end_byte=span_bytes[1], max_bytes=4096)
    return res["excerpts"][0] if res["excerpts"] else None


def main():
    deep = json.loads((ROOT / "pipeline_v2/reviews/m5_discovery_review_v1/discovery_5queries_deep.json").read_text(encoding="utf-8"))
    insp = {x["query_id"]: x for x in json.loads((ROOT / "pipeline_v2/reviews/m5_discovery_review_v1/discovery_5queries_inspection.json").read_text(encoding="utf-8"))}

    report_lines = []
    with closing(SparseSession(ROOT)) as lexical:
        with closing(SourceToolsSession(ROOT, snapshot=lexical)) as sources:
            for entry in deep:
                qid = entry["query"]["case_id"]
                q_items = full_case_map(sources, qid)
                q_by_handle = {it["handle"]: it for it in q_items}
                report_lines.append("=" * 80)
                report_lines.append(f"QUERY {qid} (units={len(q_items)}, anchors={entry['query']['anchor_unit_count']}, gold={entry['gold_count']})")
                report_lines.append("Anchor rows in A:")
                for it in q_items:
                    if it.get("anchor_refs"):
                        txt = sources._raw(qid)[it["span_bytes"][0]:it["span_bytes"][1]].decode("utf-8").replace("\r\n", " ")
                        report_lines.append(f"  {it['handle']} m={it.get('observed_marker')} {it['span_bytes']} anchors={it['anchor_refs']}: {txt[:240]}")

                report_lines.append("\nGOLD hits:")
                for gid, hits in entry["gold_hits_across_all_a_paragraphs"].items():
                    g_text = full_case_text(sources, gid)
                    report_lines.append(f"  GOLD {gid} (len={len(g_text)} chars): total_hits={len(hits)}")
                    # Sort hits by (channel=='passage', rank)
                    sorted_hits = sorted(hits, key=lambda h: (0 if h["channel"] == "passage" else 1, h["rank"]))
                    for h in sorted_hits[:3]:
                        ah = h["a_handle"]
                        arow = q_by_handle[ah]
                        atxt = sources._raw(qid)[arow["span_bytes"][0]:arow["span_bytes"][1]].decode("utf-8").replace("\r\n", " ")
                        btxt = ""
                        if h["b_span"]:
                            btxt = sources._raw(gid)[h["b_span"][0]:h["b_span"][1]].decode("utf-8").replace("\r\n", " ")
                        else:
                            sc = sources.search_case(case_id=gid, text=atxt, mode="lexical", limit=1)
                            if sc["hits"]:
                                sp = sc["hits"][0]["span_bytes"]
                                btxt = f"[search_case {sp}] " + sources._raw(gid)[sp[0]:sp[1]].decode("utf-8").replace("\r\n", " ")
                        report_lines.append(f"    hit A={ah} (m={h['a_marker']}, anchor={h['a_has_anchor']}) ch={h['channel']} r={h['rank']} sc={h['score']}")
                        report_lines.append(f"      A_txt: {atxt[:240]}")
                        report_lines.append(f"      B_txt: {btxt[:240]}")
                    if not hits:
                        sc = sources.search_case(case_id=gid, text=full_case_text(sources, qid)[:4000], mode="lexical", limit=2)
                        report_lines.append(f"    NO paragraph hit in top-10; B intro: {g_text[:240].replace(chr(10), ' ')}")
                        if sc["hits"]:
                            sp = sc["hits"][0]["span_bytes"]
                            report_lines.append(f"    search_case(B, A[:4000]) score={sc['hits'][0]['score']:.2f}: {sources._raw(gid)[sp[0]:sp[1]].decode('utf-8').replace(chr(10), ' ')[:220]}")

                report_lines.append("\nHARD NON-GOLD candidates (fixed_opened + deep top5):")
                fixed_ng = insp[qid]["non_gold_opened_by_fixed"]
                deep_ng_map = {x["case_id"]: x for x in entry["top10_hard_non_gold_across_a_paragraphs"]}
                seen_ng = []
                for c in fixed_ng + list(deep_ng_map.keys())[:5]:
                    if c not in seen_ng:
                        seen_ng.append(c)
                for cid in seen_ng[:6]:
                    ctext = full_case_text(sources, cid)
                    sigs = deep_ng_map.get(cid, {}).get("sample_sigs", [])
                    report_lines.append(f"  NON-GOLD {cid} (in_fixed={cid in fixed_ng}, deep_hits={deep_ng_map.get(cid, {}).get('hit_count', 0)}, len={len(ctext)} chars): B_intro={ctext[:200].replace(chr(10), ' ')}")
                    for s in sigs[:2]:
                        ah = s["a_handle"]
                        arow = q_by_handle[ah]
                        atxt = sources._raw(qid)[arow["span_bytes"][0]:arow["span_bytes"][1]].decode("utf-8").replace("\r\n", " ")
                        sc = sources.search_case(case_id=cid, text=atxt, mode="lexical", limit=1)
                        btxt = ""
                        if sc["hits"]:
                            sp = sc["hits"][0]["span_bytes"]
                            btxt = f"[sp={sp} sc={sc['hits'][0]['score']:.2f}] " + sources._raw(cid)[sp[0]:sp[1]].decode("utf-8").replace("\r\n", " ")
                        report_lines.append(f"    sig A={ah} m={s['a_marker']} ch={s['channel']} r={s['rank']} sc={s['score']}: A={atxt[:180]}")
                        report_lines.append(f"      B_match={btxt[:200]}")

    out_path = ROOT / "pipeline_v2/reviews/m5_discovery_review_v1/candidates_raw_preview.txt"
    out_path.write_text("\n".join(report_lines), encoding="utf-8")
    print("Wrote", out_path, "lines=", len(report_lines))


if __name__ == "__main__":
    main()
