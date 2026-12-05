"""Inspect full paragraph contexts of candidate A->B pairs across the 5 discovery queries."""

from contextlib import closing
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline_v2.full_search.source_tools import SourceToolsSession
from pipeline_v2.sparse_bm25.index import SparseSession


CANDIDATES_TO_INSPECT = [
    # 017984.txt
    ("017984.txt", "019533.txt", True, "p000010", None),
    ("017984.txt", "082632.txt", True, "p000010", None),
    ("017984.txt", "021115.txt", True, "p000010", None),
    ("017984.txt", "089381.txt", True, "p000016", None),
    ("017984.txt", "012280.txt", False, "p000009", None),
    ("017984.txt", "077511.txt", False, "p000009", None),
    ("017984.txt", "041470.txt", False, "p000014", None),
    # 090579.txt
    ("090579.txt", "025362.txt", True, "p000031", None),
    ("090579.txt", "015355.txt", False, "p000031", None),
    ("090579.txt", "052271.txt", False, "p000031", None),
    # 021095.txt
    ("021095.txt", "070847.txt", True, "p000005", None),
    ("021095.txt", "087624.txt", True, "p000073", None),
    ("021095.txt", "011064.txt", True, "p000023", None),
    ("021095.txt", "028933.txt", True, "p000050", None),
    ("021095.txt", "073900.txt", True, "p000056", None),
    ("021095.txt", "012856.txt", False, "p000073", None),
    ("021095.txt", "025361.txt", False, "p000023", None),
    ("021095.txt", "064690.txt", False, "p000054", None),
    # 078522.txt
    ("078522.txt", "026498.txt", True, "p000007", None),
    ("078522.txt", "035023.txt", False, "p000005", None),
    ("078522.txt", "038386.txt", False, "p000003", None),
    # 013909.txt
    ("013909.txt", "058857.txt", True, "p000034", None),
    ("013909.txt", "090203.txt", True, "p000031", None),
    ("013909.txt", "006222.txt", True, "p000032", None),
    ("013909.txt", "040639.txt", True, "p000030", None),
    ("013909.txt", "067440.txt", True, "p000027", None),
    ("013909.txt", "061508.txt", False, "p000031", None),
    ("013909.txt", "028393.txt", False, "p000027", None),
]


def full_map(sources, cid):
    page = sources.case_map(cid, offset=0, limit=100)
    items = list(page["items"])
    while page["next_offset"] is not None:
        page = sources.case_map(cid, offset=page["next_offset"], limit=100)
        items.extend(page["items"])
    return items


def main():
    lines = []
    with closing(SparseSession(ROOT)) as lexical:
        with closing(SourceToolsSession(ROOT, snapshot=lexical)) as sources:
            maps = {}
            for qid, bid, is_gold, a_handle, _ in CANDIDATES_TO_INSPECT:
                if qid not in maps:
                    maps[qid] = {it["handle"]: it for it in full_map(sources, qid)}
                if bid not in maps:
                    maps[bid] = {it["handle"]: it for it in full_map(sources, bid)}
                arow = maps[qid][a_handle]
                a_open = sources.open_source(qid, sources.sources[qid], handles=[a_handle], byte_budget=2500)
                a_frag = a_open["fragments"][0]
                a_text = a_frag["text"]
                a_span = a_frag["span_bytes"]

                # search in B using A's parent paragraph
                raw_a_para = sources._raw(qid)[arow["span_bytes"][0]:arow["span_bytes"][1]].decode("utf-8")
                sc = sources.search_case(case_id=bid, text=raw_a_para, mode="lexical", limit=2)
                lines.append("=" * 80)
                lines.append(f"PAIR {qid} -> {bid} | train_gold={is_gold} | A={a_handle} (m={arow.get('observed_marker')}, span={a_span}, pending={a_open['pending_spans']})")
                lines.append(f"--- A excerpt ({a_span}, sha={a_frag['text_sha256'][:12]}) ---")
                lines.append(a_text.replace("\r\n", "\n"))
                for idx, hit in enumerate(sc["hits"], 1):
                    b_open = sources.open_source(bid, sources.sources[bid], hit_spans=[hit["span_bytes"]], byte_budget=2500)
                    b_ex = b_open["fragments"][0] if b_open["fragments"] else None
                    lines.append(f"--- B hit #{idx} (score={hit['score']:.3f}, span={b_ex['span_bytes'] if b_ex else hit['span_bytes']}, pending={b_open['pending_spans']}) ---")
                    if b_ex:
                        lines.append(b_ex["text"].replace("\r\n", "\n"))
                # Also print B's first 600 bytes (header/judge/court file if present)
                b_head = sources._raw(bid)[:600].decode("utf-8", errors="replace").replace("\r\n", "\n")
                lines.append(f"--- B head [:600] ---\n{b_head}")
    out = ROOT / "pipeline_v2/reviews/m5_discovery_review_v1/pair_details_dump.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    print("Wrote", out, "lines=", len(lines))


if __name__ == "__main__":
    main()
