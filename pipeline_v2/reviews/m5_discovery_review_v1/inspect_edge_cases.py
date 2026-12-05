"""Inspect edge-case paragraphs for dossier curation accuracy."""
from contextlib import closing
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from pipeline_v2.full_search.source_tools import SourceToolsSession
from pipeline_v2.sparse_bm25.index import SparseSession

out = []
with closing(SparseSession(ROOT)) as lexical:
    with closing(SourceToolsSession(ROOT, snapshot=lexical)) as sources:
        # 1. Check 011064 [38]-[41]
        out.append("=== 011064 around [38]-[41] ===")
        res = sources.open_source("011064.txt", sources.sources["011064.txt"], byte_budget=4000, hit_spans=[(16035, 21000)])
        out.append(res["fragments"][0]["text"])

        # 2. Check all 017984 paragraphs (full case is short, 21 units)
        out.append("\n=== 017984 full text ===")
        raw_17984 = (ROOT / "data/task1_train_files_2026/cases/017984.txt").read_text(encoding="utf-8")
        out.append(raw_17984)

        # 3. Search 021095 against 073900 and 011064 full text keywords
        out.append("\n=== 021095 paragraphs citing/matching 011064 or 073900 ===")
        raw_21095 = (ROOT / "data/task1_train_files_2026/cases/021095.txt").read_text(encoding="utf-8")
        for para in raw_21095.split("\n["):
            low = para.lower()
            if any(k in low for k in ["muldoon", "implied undertaking", "244 f.t.r.", "aronovitch", "hargrave", "sherman", "monograph", "161 f.t.r.", "220 f.t.r.", "o'keefe"]):
                out.append("[" + para[:700])

        # 4. Check 067440 [15]-[24] vs 013909 [23]
        out.append("\n=== 067440 [15]-[24] ===")
        raw_67440 = (ROOT / "data/task1_train_files_2026/cases/067440.txt").read_text(encoding="utf-8")
        for para in raw_67440.split("\n["):
            if para.startswith(("15]", "16]", "17]", "18]", "22]", "23]", "24]")):
                out.append("[" + para[:800])

        # 5. Check 052271 French/English structure & dates
        out.append("\n=== 090579 head [:900] & 052271 head [:1200] ===")
        out.append((ROOT / "data/task1_train_files_2026/cases/090579.txt").read_text(encoding="utf-8")[:900])
        out.append("--- 052271 ---")
        out.append((ROOT / "data/task1_train_files_2026/cases/052271.txt").read_text(encoding="utf-8")[:1200])

Path(__file__).with_name("edge_cases_dump.txt").write_text("\n".join(out), encoding="utf-8")
print("Wrote edge_cases_dump.txt", sum(len(x) for x in out), "chars")
