"""Build the 20 provenance-verified A->B dossiers and sample manifest from discovery queries."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline_v2.agent_harness.contracts import SourceExcerpt
from provenance import build_query_m5_collection, verify_all_dossiers

COHORT_PATH = ROOT / "pipeline_v2/artifacts/m0_20261105_v2/cohort.json"
LEDGER_PATH = ROOT / "pipeline_v2/artifacts/m0_20261105_v2/exposure_ledger.json"
LABELS_PATH = ROOT / "data/task1_train_files_2026/clean_task1_train_labels_2026.json"
CASES_DIR = ROOT / "data/task1_train_files_2026/cases"
OUT_DIR = Path(__file__).resolve().parent

QUERY_ORDER = ["017984.txt", "090579.txt", "021095.txt", "078522.txt", "013909.txt"]
PARA_RE = re.compile(br"(?m)^\s*\[(\d+)\](?:\r?\n|\s|$)")


def _para_markers(raw_bytes: bytes):
    """Return list of (para_num: int, start_byte: int)."""
    return [(int(m.group(1)), m.start()) for m in PARA_RE.finditer(raw_bytes)]


def _slice_record(case_id: str, span_start: int, span_end: int, origin: str, note: str):
    """Slice exact UTF-8 bytes from disk and construct verified SourceExcerpt dict."""
    rel_path = f"data/task1_train_files_2026/cases/{case_id}"
    raw_bytes = (ROOT / rel_path).read_bytes()
    source_hash = sha256(raw_bytes).hexdigest()
    if not (0 <= span_start < span_end <= len(raw_bytes)):
        raise ValueError(f"Invalid byte span {(span_start, span_end)} for {case_id} (len={len(raw_bytes)})")
    frag_bytes = raw_bytes[span_start:span_end]
    # Verify exact UTF-8 boundary
    text = frag_bytes.decode("utf-8")
    text_hash = sha256(frag_bytes).hexdigest()
    ex = SourceExcerpt(
        case_id=case_id,
        source_hash=source_hash,
        span_bytes=(span_start, span_end),
        text=text,
        text_sha256=text_hash,
        provenance={"origin": origin, "note": note},
    )
    rec = ex.to_record()
    rec["path"] = rel_path
    return rec, len(raw_bytes), source_hash


def _span_head(raw_bytes: bytes, max_bytes: int = 700):
    """Return byte span of case header up to first paragraph [1] or trimmed line boundary."""
    markers = _para_markers(raw_bytes)
    first_para = markers[0][1] if markers else min(len(raw_bytes), max_bytes)
    end = min(first_para, max_bytes)
    if end < first_para:
        nl = raw_bytes.rfind(b"\n", 0, end)
        if nl > 80:
            end = nl
    # Trim trailing blank whitespace cleanly
    while end > 0 and raw_bytes[end - 1 : end] in (b"\r", b"\n", b" "):
        end -= 1
    return (0, end)


def _span_paras(raw_bytes: bytes, start_para: int, end_para: int, occurrence: int = 0, max_bytes: int = 2800):
    """Find byte span from start_para through end_para at given occurrence (0=1st, 1=2nd for bilingual EN-after-FR)."""
    markers = _para_markers(raw_bytes)
    hits = [idx for idx, (num, _) in enumerate(markers) if num == start_para]
    if len(hits) <= occurrence:
        raise ValueError(f"Paragraph [{start_para}] occurrence {occurrence} not found (found {len(hits)})")
    start_idx = hits[occurrence]
    start_byte = markers[start_idx][1]
    # Advance forward from start_idx until after end_para
    end_byte = len(raw_bytes)
    found_end = False
    for idx in range(start_idx, len(markers)):
        num, pos = markers[idx]
        if found_end and pos > start_byte:
            end_byte = pos
            break
        if num == end_para:
            found_end = True
    if not found_end:
        raise ValueError(f"End paragraph [{end_para}] not found after [{start_para}] occ={occurrence}")

    truncated = False
    if end_byte - start_byte > max_bytes:
        cut = raw_bytes.rfind(b"\n", start_byte, start_byte + max_bytes)
        if cut > start_byte + 200:
            end_byte = cut
        else:
            end_byte = start_byte + max_bytes
        truncated = True

    while end_byte > start_byte and raw_bytes[end_byte - 1 : end_byte] in (b"\r", b"\n", b" "):
        end_byte -= 1
    return (start_byte, end_byte), truncated


def _unread_complement(total_bytes: int, read_spans: list[tuple[int, int]]):
    """Compute sorted unread byte intervals inside [0, total_bytes)."""
    merged = []
    for s, e in sorted(read_spans):
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    unread = []
    cur = 0
    for s, e in merged:
        if cur < s:
            unread.append([cur, s])
        cur = max(cur, e)
    if cur < total_bytes:
        unread.append([cur, total_bytes])
    return unread


def _build_spec():
    """Return curated 20 A->B dossier specifications grounded in raw text."""
    return [
        # --- 017984.txt (3 gold + 2 non-gold) ---
        {
            "dossier_id": "d01_017984_082632",
            "query_id": "017984.txt",
            "candidate_id": "082632.txt",
            "source_need_id": "p000010",
            "a_anchor_refs": ["9"],
            "a_specs": [{"kind": "paras", "start": 8, "end": 10, "occ": 0, "max_bytes": 2400}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 2, "occ": 0, "max_bytes": 1200},
                {"kind": "paras", "start": 9, "end": 10, "occ": 0, "max_bytes": 2600},
            ],
            "retrieval_signals": ["curated_case_bm25_rank_13", "m5_historical_opened_head_only"],
            "missing_evidence_note": "Candidate [3]-[8] and [11]-end unread; sufficient here because [1]-[2] and [9]-[10] align directly with T-1256-92/T-700-92 SOR/91-433.",
            "ag_proposed_case_relation": "supported",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "adopted_reasoning"},
            "rationale": "017984 [9] explicitly adopts the reasons in T-1256-92 / T-700-92 rejecting vested-right and SOR/91-433 arguments; 082632 [1],[9]-[10] is a companion Rouleau J. Hong Kong retired-person refusal applying SOR/91-433 and s. 114(3) on identical wording.",
        },
        {
            "dossier_id": "d02_017984_089381",
            "query_id": "017984.txt",
            "candidate_id": "089381.txt",
            "source_need_id": "p000016",
            "a_anchor_refs": ["15"],
            "a_specs": [{"kind": "paras", "start": 14, "end": 16, "occ": 0, "max_bytes": 2600}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 1, "occ": 0, "max_bytes": 900},
                {"kind": "paras", "start": 10, "end": 11, "occ": 0, "max_bytes": 2500},
            ],
            "retrieval_signals": ["curated_passage_bm25_lam_citation"],
            "missing_evidence_note": "Candidate [2]-[9] and [12]-end unread; [10]-[11] states the exact Lam interview rule later set aside by SOR/92-133.",
            "ag_proposed_case_relation": "supported",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "017984 [15] explicitly cites 'Lam' as having been set aside by SOR/92-133 on visa-officer discretion to refuse without interview; 089381 [1],[10]-[11] is 'Mr. Lam' raising that exact Schedule I Factor 9 interview obligation.",
        },
        {
            "dossier_id": "d03_017984_021115",
            "query_id": "017984.txt",
            "candidate_id": "021115.txt",
            "source_need_id": "p000002",
            "a_anchor_refs": [],
            "a_specs": [{"kind": "paras", "start": 1, "end": 2, "occ": 0, "max_bytes": 1800}],
            "b_specs": [{"kind": "paras", "start": 1, "end": 2, "occ": 0, "max_bytes": 1800}],
            "retrieval_signals": ["m5_historical_head_span_diagnostic", "curated_incomplete_context"],
            "missing_evidence_note": "Intentional incomplete-context example matching M5 [1]-[3] opening failure: query analysis/citations [8]-[16] and candidate standard-of-review [14]-[16] are unread.",
            "ag_proposed_case_relation": "unknown",
            "ag_proposed_passage_location": "unresolved",
            "ag_proposed_speaker": {"role": "unknown", "mode": "unknown"},
            "rationale": "Both excerpts only contain introductory facts/prayers ([1]-[2]); neither shows any citation marker in A nor any legal principle in B, so A->B reliance cannot be verified or refuted from current spans.",
        },
        {
            "dossier_id": "d04_017984_012280",
            "query_id": "017984.txt",
            "candidate_id": "012280.txt",
            "source_need_id": "p000009",
            "a_anchor_refs": ["8"],
            "a_specs": [{"kind": "paras", "start": 7, "end": 9, "occ": 0, "max_bytes": 2400}],
            "b_specs": [
                {"kind": "head", "max_bytes": 750},
                {"kind": "paras", "start": 22, "end": 23, "occ": 0, "max_bytes": 2400},
            ],
            "retrieval_signals": ["curated_hard_non_gold_bm25_top1_p000009"],
            "missing_evidence_note": "Candidate [1]-[21] and [24]-end unread; headnote + [22]-[23] clearly show trademark extension of time unrelated to 017984.",
            "ag_proposed_case_relation": "similarity_only",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "Both excerpts mention discretionary extension of time, but 017984 [8] applies Federal Court Act s. 18.1(2) on an immigration refusal while 012280 is Toys 'R' Us trademark appeal citing Income Tax / Exchequer Court Act.",
        },
        {
            "dossier_id": "d05_017984_041470",
            "query_id": "017984.txt",
            "candidate_id": "041470.txt",
            "source_need_id": "p000014",
            "a_anchor_refs": ["13"],
            "a_specs": [{"kind": "paras", "start": 12, "end": 14, "occ": 0, "max_bytes": 2600}],
            "b_specs": [
                {"kind": "head", "max_bytes": 800},
                {"kind": "paras", "start": 8, "end": 8, "occ": 0, "max_bytes": 2200},
            ],
            "retrieval_signals": ["curated_hard_non_gold_same_statute_s114"],
            "missing_evidence_note": "Candidate [1]-[7], [9]-end and tail of [8] beyond 2200 bytes unread; sufficient to distinguish Vidal/Dadwah backlog s.114(2) H&C propositions from para 4.23(6) retired-category guidelines.",
            "ag_proposed_case_relation": "similarity_only",
            "ag_proposed_passage_location": "bounded",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "Same statutory family (Immigration Act s. 114(2) ministerial discretion/guidelines), but 017984 [13] addresses retired-category para. 4.23(6) waiver whereas 041470 addresses Vidal/Dadwah Refugee Claims Backlog H&C exemptions with no citation link.",
        },

        # --- 090579.txt (1 gold + 2 non-gold) ---
        {
            "dossier_id": "d06_090579_025362",
            "query_id": "090579.txt",
            "candidate_id": "025362.txt",
            "source_need_id": "p000031",
            "a_anchor_refs": ["10", "11"],
            "a_specs": [{"kind": "paras", "start": 9, "end": 11, "occ": 1, "max_bytes": 2600}],
            "b_specs": [
                {"kind": "head", "max_bytes": 750},
                {"kind": "paras", "start": 55, "end": 56, "occ": 1, "max_bytes": 2400},
            ],
            "retrieval_signals": ["curated_passage_bm25_rank_1_p000031"],
            "missing_evidence_note": "Query French half & other EN paragraphs unread; candidate [1]-[54] and [57]-end unread; exact clean-hands passage verified.",
            "ag_proposed_case_relation": "supported",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "090579 [10] explicitly cites Justice Teitelbaum's reasons and quotes 'applicant is adamantly seeking judicial review, her conduct is relevant and must be beyond reproach'; 025362 (Teitelbaum, J., 2005 FC 1475) [55]-[56] contains that exact holding verbatim.",
        },
        {
            "dossier_id": "d07_090579_015355",
            "query_id": "090579.txt",
            "candidate_id": "015355.txt",
            "source_need_id": "p000031_head",
            "a_anchor_refs": ["10", "11"],
            "a_specs": [
                {"kind": "head", "max_bytes": 650},
                {"kind": "paras", "start": 9, "end": 11, "occ": 1, "max_bytes": 2600},
            ],
            "b_specs": [
                {"kind": "head", "max_bytes": 700},
                {"kind": "paras", "start": 17, "end": 18, "occ": 1, "max_bytes": 2200},
            ],
            "retrieval_signals": ["curated_hard_non_gold_same_judge_same_day", "m5_historical_opened"],
            "missing_evidence_note": "Candidate [1]-[16] and [19]-end unread; [17]-[18] addresses IFA in Mexico rather than clean hands.",
            "ag_proposed_case_relation": "similarity_only",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "Hard retrieval trap: both 090579 (2010 FC 569) and 015355 (2010 FC 570) are bilingual Federal Court decisions by Pinard J. issued on June 1, 2010, but 015355 [17]-[18] addresses IFA/H&C risk rather than clean hands or Teitelbaum J.",
        },
        {
            "dossier_id": "d08_090579_052271",
            "query_id": "090579.txt",
            "candidate_id": "052271.txt",
            "source_need_id": "p000031_head",
            "a_anchor_refs": ["10", "11"],
            "a_specs": [
                {"kind": "head", "max_bytes": 650},
                {"kind": "paras", "start": 9, "end": 11, "occ": 1, "max_bytes": 2600},
            ],
            "b_specs": [
                {"kind": "head", "max_bytes": 700},
                {"kind": "paras", "start": 10, "end": 11, "occ": 0, "max_bytes": 2400},
            ],
            "retrieval_signals": ["curated_hard_non_gold_clean_hands_post_dated"],
            "missing_evidence_note": "Candidate [1]-[9] and [12]-end unread; header date and [10] attribution already refute A->B.",
            "ag_proposed_case_relation": "contradicted",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "quoted_source", "mode": "quotation"},
            "rationale": "Direct contradiction on date and judge attribution: 090579 was decided June 1, 2010 (Pinard, J.) and [10] refers to Justice Teitelbaum's reasons, whereas 052271 was decided later on July 20, 2010 (Shore, J.) and itself quotes clean-hands cases including Pinard J.",
        },

        # --- 021095.txt (3 gold + 2 non-gold) ---
        {
            "dossier_id": "d09_021095_070847",
            "query_id": "021095.txt",
            "candidate_id": "070847.txt",
            "source_need_id": "p000005",
            "a_anchor_refs": ["5"],
            "a_specs": [{"kind": "paras", "start": 4, "end": 6, "occ": 0, "max_bytes": 1800}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 1, "occ": 0, "max_bytes": 900},
                {"kind": "paras", "start": 30, "end": 31, "occ": 0, "max_bytes": 2600},
            ],
            "retrieval_signals": ["curated_passage_bm25_rank_1_p000005"],
            "missing_evidence_note": "Candidate [2]-[29] unread; [1] and [30]-[31] directly verify the T-1523-01 order quoted verbatim.",
            "ag_proposed_case_relation": "supported",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "adopted_reasoning"},
            "rationale": "021095 [5] quotes verbatim Prothonotary Hargrave's February 10, 2003 order on T-1523-01 ('I have some real doubts as to the success of application T-1523-01...') citing para. 31; 070847 [1],[31] contains the exact order and sentence.",
        },
        {
            "dossier_id": "d10_021095_087624",
            "query_id": "021095.txt",
            "candidate_id": "087624.txt",
            "source_need_id": "p000073",
            "a_anchor_refs": ["73"],
            "a_specs": [{"kind": "paras", "start": 72, "end": 74, "occ": 0, "max_bytes": 2400}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 1, "occ": 0, "max_bytes": 900},
                {"kind": "paras", "start": 8, "end": 9, "occ": 0, "max_bytes": 2400},
            ],
            "retrieval_signals": ["curated_passage_bm25_rank_1_p000073"],
            "missing_evidence_note": "Candidate [2]-[7] and [10] unread; [9] holds the exact 3-part test cited.",
            "ag_proposed_case_relation": "supported",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "adopted_reasoning"},
            "rationale": "021095 [73] cites '124 F.T.R. 251 (T.D.), per Dube, J., at para. 9' and quotes the three tests ('1) was the information... 2) are the facts... 3) might the filing... serious prejudice'); 087624 [1],[9] is Dubé J. stating those exact three tests at para. 9.",
        },
        {
            "dossier_id": "d11_021095_011064",
            "query_id": "021095.txt",
            "candidate_id": "011064.txt",
            "source_need_id": "p000023",
            "a_anchor_refs": ["23"],
            "a_specs": [{"kind": "paras", "start": 22, "end": 24, "occ": 0, "max_bytes": 2500}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 1, "occ": 0, "max_bytes": 900},
                {"kind": "paras", "start": 39, "end": 40, "occ": 0, "max_bytes": 2600},
            ],
            "retrieval_signals": ["curated_passage_bm25_para39_match"],
            "missing_evidence_note": "Candidate [2]-[38] and [41]-end unread; [39] quotes Lemieux J. verbatim but suppressed citation hides reporter string '244 F.T.R. 256'.",
            "ag_proposed_case_relation": "plausible",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "quoted_source", "mode": "quotation"},
            "rationale": "021095 [23] quotes 'As I view the law on the point in this Court...' citing '244 F.T.R. 256 (T.D.), at para. 39' while attributing the quote to Lemieux, J.; 011064 (O'Keefe, J.) contains that verbatim Lemieux J. quotation at [39], creating a strong match with minor nested-attribution/suppressed-reporter uncertainty.",
        },
        {
            "dossier_id": "d12_021095_012856",
            "query_id": "021095.txt",
            "candidate_id": "012856.txt",
            "source_need_id": "p000073",
            "a_anchor_refs": ["73"],
            "a_specs": [{"kind": "paras", "start": 72, "end": 74, "occ": 0, "max_bytes": 2400}],
            "b_specs": [
                {"kind": "head", "max_bytes": 650},
                {"kind": "paras", "start": 12, "end": 13, "occ": 0, "max_bytes": 1600},
                {"kind": "paras", "start": 17, "end": 17, "occ": 0, "max_bytes": 1600},
            ],
            "retrieval_signals": ["curated_hard_non_gold_rule312_reply"],
            "missing_evidence_note": "Candidate [1]-[11], [14]-[16], [18]-end unread; [12]-[13],[17] show 2006 FC Rule 312 analysis unrelated to 124 F.T.R. 251 Dube J.",
            "ag_proposed_case_relation": "similarity_only",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "Both address leave to file reply affidavits in judicial review/NOC proceedings, but 021095 [73] cites Dube J. (124 F.T.R. 251) whereas 012856 (Teitelbaum J., Aug 17, 2006) applies four-factor Rule 312 test (citing 2006 FC 385) with no citation link.",
        },
        {
            "dossier_id": "d13_021095_064690",
            "query_id": "021095.txt",
            "candidate_id": "064690.txt",
            "source_need_id": "p000054",
            "a_anchor_refs": ["54"],
            "a_specs": [{"kind": "paras", "start": 53, "end": 55, "occ": 0, "max_bytes": 1800}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 1, "occ": 0, "max_bytes": 900},
                {"kind": "paras", "start": 50, "end": 52, "occ": 0, "max_bytes": 2600},
            ],
            "retrieval_signals": ["curated_hard_non_gold_shared_aquagem_test"],
            "missing_evidence_note": "Candidate [2]-[49] and [53]-end unread; both quote the shared Federal Court of Appeal standard-of-review test at para. 19.",
            "ag_proposed_case_relation": "similarity_only",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "quoted_source", "mode": "quotation"},
            "rationale": "Both 021095 [53]-[55] and 064690 [50]-[52] discuss Rule 51 appeals of prothonotaries and cite the Federal Court of Appeal reformulation at para. 19 (Aqua-Gem/Decary J.A.), sharing a common appellate authority without A citing B.",
        },

        # --- 078522.txt (1 gold + 2 non-gold) ---
        {
            "dossier_id": "d14_078522_026498",
            "query_id": "078522.txt",
            "candidate_id": "026498.txt",
            "source_need_id": "p000007",
            "a_anchor_refs": ["6"],
            "a_specs": [{"kind": "paras", "start": 5, "end": 7, "occ": 0, "max_bytes": 2200}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 1, "occ": 0, "max_bytes": 900},
                {"kind": "paras", "start": 44, "end": 46, "occ": 0, "max_bytes": 2400},
            ],
            "retrieval_signals": ["curated_passage_bm25_rank_1_p000007"],
            "missing_evidence_note": "Candidate [2]-[43] and [47]-end unread; [1] and [44]-[46] confirm Rothstein J. exemplary-after-general damages holding.",
            "ag_proposed_case_relation": "supported",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "adopted_reasoning"},
            "rationale": "078522 [6] cites 'a decision of Mr. Justice Rothstein of the Trial Division' for 'before dealing with exemplary damages, general damages must first be assessed'; 026498 [1],[45]-[46] is Rothstein J. holding exactly that following Stone and Linden JJ.A.",
        },
        {
            "dossier_id": "d15_078522_035023",
            "query_id": "078522.txt",
            "candidate_id": "035023.txt",
            "source_need_id": "p000005",
            "a_anchor_refs": ["5", "6"],
            "a_specs": [{"kind": "paras", "start": 4, "end": 6, "occ": 0, "max_bytes": 2200}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 1, "occ": 0, "max_bytes": 900},
                {"kind": "paras", "start": 45, "end": 46, "occ": 0, "max_bytes": 2500},
            ],
            "retrieval_signals": ["curated_hard_non_gold_shared_stone_linden_wrong_judge"],
            "missing_evidence_note": "Candidate [2]-[44] and [47]-end unread; [1] + [45]-[46] directly refute A's Rothstein J. attribution.",
            "ag_proposed_case_relation": "contradicted",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "quoted_source", "mode": "quotation"},
            "rationale": "078522 [5]-[6] refers to Stone and Linden JJ.A. and specifically attributes the Trial Division rule to 'Mr. Justice Rothstein of the Trial Division', whereas 035023 is a February 2, 2001 decision of McKeown J. itself quoting Stone and Linden JJ.A. as third-party FCA precedent.",
        },
        {
            "dossier_id": "d16_078522_038386",
            "query_id": "078522.txt",
            "candidate_id": "038386.txt",
            "source_need_id": "p000003",
            "a_anchor_refs": ["3"],
            "a_specs": [{"kind": "paras", "start": 2, "end": 4, "occ": 0, "max_bytes": 2200}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 1, "occ": 0, "max_bytes": 900},
                {"kind": "paras", "start": 4, "end": 4, "occ": 0, "max_bytes": 1800},
            ],
            "retrieval_signals": ["m5_historical_opened", "curated_hard_non_gold_fed_court_rules"],
            "missing_evidence_note": "Candidate [2]-[3] and [5]-end unread; [1],[4] show patent statement-of-claim motion to strike under rule 419(1), distinct from default judgment notice in A [3].",
            "ag_proposed_case_relation": "similarity_only",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "Both involve Federal Court Rules procedure and IP claims, but 078522 [3] evaluates former Rule 331(A) notice on trademark default judgment whereas 038386 [1],[4] evaluates rule 419(1) motion to strike patent pleadings with no citation connection.",
        },

        # --- 013909.txt (2 gold + 2 non-gold) ---
        {
            "dossier_id": "d17_013909_058857",
            "query_id": "013909.txt",
            "candidate_id": "058857.txt",
            "source_need_id": "p000034",
            "a_anchor_refs": ["30"],
            "a_specs": [{"kind": "paras", "start": 29, "end": 31, "occ": 0, "max_bytes": 2400}],
            "b_specs": [
                {"kind": "head", "max_bytes": 700},
                {"kind": "paras", "start": 11, "end": 13, "occ": 1, "max_bytes": 2200},
            ],
            "retrieval_signals": ["curated_passage_bm25_rank_1_p000034"],
            "missing_evidence_note": "Query French half & earlier EN paras unread; Candidate French half & [14]-end unread; verbatim [2010] FCJ No 500 para 12 match verified.",
            "ag_proposed_case_relation": "supported",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "adopted_reasoning"},
            "rationale": "013909 [30] quotes verbatim 'The Court would note that the burden of proof rests on the applicants...' citing '[2010] FCJ No 500 at paragraph 12'; 058857 (Boivin J., 2010 FC 413, April 20, 2010) contains that exact sentence verbatim at [12].",
        },
        {
            "dossier_id": "d18_013909_067440",
            "query_id": "013909.txt",
            "candidate_id": "067440.txt",
            "source_need_id": "p000027",
            "a_anchor_refs": ["23"],
            "a_specs": [{"kind": "paras", "start": 22, "end": 24, "occ": 0, "max_bytes": 2200}],
            "b_specs": [
                {"kind": "paras", "start": 1, "end": 2, "occ": 0, "max_bytes": 2000},
                {"kind": "paras", "start": 22, "end": 23, "occ": 0, "max_bytes": 1800},
            ],
            "retrieval_signals": ["curated_gold_non_top10_bm25_diagnostic"],
            "missing_evidence_note": "Candidate [3]-[21] (including [16] IRPA s.96) and [24]-end unread; B header lacks citation string '[2011] FCJ No 153' and matching subjective/objective fear passage appears at [23] rather than cited para 16.",
            "ag_proposed_case_relation": "plausible",
            "ag_proposed_passage_location": "bounded",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "013909 [23] argues subjective fear is essential citing '[2011] FCJ No 153 at paragraph 16'; 067440 [23] states the two-component subjective/objective fear principle in an IRB judicial review, but missing neutral citation in B and para 16 vs 23 discrepancy leave minor verification uncertainty.",
        },
        {
            "dossier_id": "d19_013909_061508",
            "query_id": "013909.txt",
            "candidate_id": "061508.txt",
            "source_need_id": "p000031",
            "a_anchor_refs": ["27"],
            "a_specs": [
                {"kind": "head", "max_bytes": 650},
                {"kind": "paras", "start": 26, "end": 28, "occ": 0, "max_bytes": 2200},
            ],
            "b_specs": [
                {"kind": "head", "max_bytes": 650},
                {"kind": "paras", "start": 49, "end": 50, "occ": 1, "max_bytes": 2200},
            ],
            "retrieval_signals": ["curated_hard_non_gold_shared_2007_fcj_970"],
            "missing_evidence_note": "Remaining French/English paragraphs of A and B unread; both excerpts explicitly attribute the verbatim rule to [2007] FCJ No 970 at para 7.",
            "ag_proposed_case_relation": "contradicted",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "quoted_source", "mode": "quotation"},
            "rationale": "013909 (2012 FC 573) [27] and 061508 (2012 FC 258) [50] both quote the exact same sentence attributing it to a common 2007 third case '[2007] FCJ No 970 at paragraph 7' (plus [2011] FCJ No 693 at para 21), proving shared source C rather than A relying on 061508.",
        },
        {
            "dossier_id": "d20_013909_028393",
            "query_id": "013909.txt",
            "candidate_id": "028393.txt",
            "source_need_id": "p000027_head",
            "a_anchor_refs": ["23"],
            "a_specs": [
                {"kind": "head", "max_bytes": 650},
                {"kind": "paras", "start": 22, "end": 24, "occ": 0, "max_bytes": 2200},
            ],
            "b_specs": [
                {"kind": "head", "max_bytes": 650},
                {"kind": "paras", "start": 22, "end": 24, "occ": 1, "max_bytes": 2400},
            ],
            "retrieval_signals": ["m5_historical_opened", "curated_hard_non_gold_post_dated_same_judge"],
            "missing_evidence_note": "Candidate [1]-[21] and [25]-end unread; judgment date May 14, 2012 vs June 15, 2012 already refutes citation.",
            "ag_proposed_case_relation": "contradicted",
            "ag_proposed_passage_location": "pinpoint",
            "ag_proposed_speaker": {"role": "court", "mode": "own_reasoning"},
            "rationale": "Direct chronological impossibility: both are by Scott J., but 013909 (2012 FC 573) was decided May 14, 2012 whereas 028393 (2012 FC 759) was decided later on June 15, 2012, making it impossible for 013909 to cite 028393.",
        },
    ]


def main():
    cohort = json.loads(COHORT_PATH.read_text(encoding="utf-8"))
    ledger = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    gold_map = json.loads(LABELS_PATH.read_text(encoding="utf-8"))

    # Cross-check discovery order, unexposed status in exposure_ledger, & holdout isolation
    disc5 = cohort["discovery_queries"][:5]
    if disc5 != QUERY_ORDER:
        raise ValueError(f"Manifest order mismatch: {disc5} != {QUERY_ORDER}")
    holdout_set = set(cohort["holdout_queries"])
    ledger_by_case = {row["case_id"]: row["reasons"] for row in ledger["entries"]}
    if holdout_set & set(QUERY_ORDER):
        raise ValueError("Holdout overlap detected in discovery queries!")
    for qid in QUERY_ORDER:
        if qid in ledger_by_case:
            raise ValueError(f"Discovery query {qid} unexpectedly present in exposure_ledger.json: {ledger_by_case[qid]}")

    specs = _build_spec()
    dossiers = []
    manifest_rows = []
    label_counts = {}
    gold_counts = {True: 0, False: 0}

    for item in specs:
        qid = item["query_id"]
        cid = item["candidate_id"]
        if cid in holdout_set:
            raise ValueError(f"Candidate {cid} is in holdout_queries!")
        q_gold = cid in gold_map.get(qid, [])
        gold_counts[q_gold] += 1

        q_raw = (CASES_DIR / qid).read_bytes()
        b_raw = (CASES_DIR / cid).read_bytes()
        q_hash = sha256(q_raw).hexdigest()
        b_hash = sha256(b_raw).hexdigest()

        a_excerpts = []
        a_spans = []
        for s in item["a_specs"]:
            if s["kind"] == "head":
                sp = _span_head(q_raw, s["max_bytes"])
                note = "case_header"
            else:
                sp, trunc = _span_paras(q_raw, s["start"], s["end"], s["occ"], s["max_bytes"])
                note = f"paras_{s['start']}_{s['end']}_occ{s['occ']}" + ("_truncated" if trunc else "")
            rec, _, _ = _slice_record(qid, sp[0], sp[1], "curated_query_excerpt", note)
            a_excerpts.append(rec)
            a_spans.append(sp)

        b_excerpts = []
        b_spans = []
        for s in item["b_specs"]:
            if s["kind"] == "head":
                sp = _span_head(b_raw, s["max_bytes"])
                note = "case_header"
            else:
                sp, trunc = _span_paras(b_raw, s["start"], s["end"], s["occ"], s["max_bytes"])
                note = f"paras_{s['start']}_{s['end']}_occ{s['occ']}" + ("_truncated" if trunc else "")
            rec, _, _ = _slice_record(cid, sp[0], sp[1], "curated_candidate_excerpt", note)
            b_excerpts.append(rec)
            b_spans.append(sp)

        lbl = item["ag_proposed_case_relation"]
        label_counts[lbl] = label_counts.get(lbl, 0) + 1

        dossier = {
            "dossier_id": item["dossier_id"],
            "query_id": qid,
            "query_source_hash": q_hash,
            "candidate_id": cid,
            "candidate_source_hash": b_hash,
            "source_need_id": item["source_need_id"],
            "source_need_kind": "anchor",
            "a_handle": item["source_need_id"],
            "a_anchor_refs": item["a_anchor_refs"],
            "retrieval_signals": item["retrieval_signals"],
            "a_excerpts": a_excerpts,
            "b_excerpts": b_excerpts,
            "missing_evidence": item["missing_evidence_note"],
            "unread_spans": {
                "query_unread_bytes": _unread_complement(len(q_raw), a_spans),
                "candidate_unread_bytes": _unread_complement(len(b_raw), b_spans),
            },
            # Strictly separated reference fields (never sent inside model payload)
            "train_gold_noticed": q_gold,
            "ag_proposed_label": {
                "ag_proposed_case_relation": item["ag_proposed_case_relation"],
                "ag_proposed_passage_location": item["ag_proposed_passage_location"],
                "ag_proposed_speaker": item["ag_proposed_speaker"],
                "rationale": item["rationale"],
                "independent_verification_required": True,
                "status": "proposed",
            },
        }
        dossiers.append(dossier)

        manifest_rows.append({
            "dossier_id": item["dossier_id"],
            "query_id": qid,
            "candidate_id": cid,
            "source_need_id": item["source_need_id"],
            "train_gold_noticed": q_gold,
            "ag_proposed_case_relation": item["ag_proposed_case_relation"],
            "ag_proposed_passage_location": item["ag_proposed_passage_location"],
            "independent_verification_required": True,
            "a_spans_bytes": [list(sp) for sp in a_spans],
            "b_spans_bytes": [list(sp) for sp in b_spans],
            "retrieval_signals": item["retrieval_signals"],
            "missing_evidence": item["missing_evidence_note"],
        })

    # Verify all raw-byte SHA-256 provenance and build clean M5 collections
    verify_all_dossiers(ROOT, dossiers)
    by_query = {}
    for d in dossiers:
        by_query.setdefault(d["query_id"], []).append(d)
    for qid in QUERY_ORDER:
        col = build_query_m5_collection(qid, by_query[qid])
        col_json = json.dumps(col)
        for forbidden in ("train_gold", "ag_proposed", "independent_verification", "holdout"):
            if forbidden in col_json:
                raise AssertionError(f"Leakage detected ({forbidden}) in collection for {qid}")

    dossiers_doc = {
        "schema_version": "m5-discovery-curated-dossiers-v1",
        "status": "proposed",
        "independent_verification_required": True,
        "cohort_artifact": "pipeline_v2/artifacts/m0_20261105_v2/cohort.json",
        "exposure_ledger": "pipeline_v2/artifacts/m0_20261105_v2/exposure_ledger.json",
        "gold_source": "data/task1_train_files_2026/clean_task1_train_labels_2026.json",
        "query_order": QUERY_ORDER,
        "counts": {
            "total_dossiers": len(dossiers),
            "train_gold_true": gold_counts[True],
            "train_gold_false": gold_counts[False],
            "ag_proposed_case_relation": label_counts,
        },
        "dossiers": dossiers,
    }

    manifest_doc = {
        "schema_version": "m5-discovery-sample-manifest-v1",
        "status": "proposed",
        "selection_policy": {
            "cohort": "first 5 discovery queries in cohort.json manifest order (017984, 090579, 021095, 078522, 013909)",
            "holdout_and_test_untouched": True,
            "target_balance": "10 train_gold_noticed=true + 10 hard non-gold candidates selected via full/passage BM25 hits, M5 historical opens, shared-precedent traps, and 1 intentional incomplete-header gold diagnostic",
            "query_gold_availability_note": "090579 and 078522 only have 1 train gold each in clean_task1_train_labels_2026.json, so allocation across the 5 queries is (3G+2NG, 1G+2NG, 3G+2NG, 1G+2NG, 2G+2NG) = 10G + 10NG = 20.",
            "shortfalls": "20 dossiers total capped at 20 Modal pilot requests; 'unknown' is represented by 1 intentional opening-only gold diagnostic (d03) rather than missing corpus examples; 19/20 dossiers have verified full/bounded pinpoint excerpts while d03 reflects M5's [1]-[3] opening-span failure.",
        },
        "counts": dossiers_doc["counts"],
        "samples": manifest_rows,
    }

    (OUT_DIR / "dossiers.json").write_text(json.dumps(dossiers_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "sample_manifest.json").write_text(json.dumps(manifest_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"written": True, "counts": dossiers_doc["counts"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
