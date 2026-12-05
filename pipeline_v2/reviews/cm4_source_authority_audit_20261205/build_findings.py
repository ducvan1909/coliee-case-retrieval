"""Read-only forensic audit of source-authority selection for all 21 search needs in case 053591.txt.

Reads ONLY original checkpoint 358 / 117-event artifacts, exact historical bundle overlay.tar
(ea28fe3a43c24dc8d0895d52), and replay terminal-review.json (for downstream need_id cross-reference).
Never modifies production, snapshot/gold, historical artifacts, or owners/grants, and never
executes inference or modal calls.
"""
import copy
import hashlib
import json
import os
import sqlite3
import sys
import tarfile

REPO_ROOT = r"G:\Git\coliee-case-retrieval"

RECOVERY_DIR = os.path.join(REPO_ROOT, "pipeline_v2", "reviews", "cm4_v5_catalog_recovery_20261204")
RESTORED_WORK = os.path.join(RECOVERY_DIR, "restored", "work")
DB_PATH = os.path.join(RESTORED_WORK, "native", "session", "events.sqlite3")
GEN358_PATH = os.path.join(RECOVERY_DIR, "generation358.json")
SOURCE_CONTRACT_PATH = os.path.join(RECOVERY_DIR, "source-contract.json")
WAVE_PLAN_PATH = os.path.join(
    RESTORED_WORK,
    "waves",
    "f8348e7e908d7c3a0acdaf31ba09a9b98c9988e2e176525cbbafda65cf3bfa8a",
    "plan.json",
)
OVERLAY_TAR_PATH = os.path.join(
    REPO_ROOT,
    "cache",
    "cm4-prepared",
    "aaaa19f21739d97f77e3511c-0e894fff2ea9",
    "bundle",
    "overlay.tar",
)
REPLAY_TR_PATH = os.path.join(
    REPO_ROOT,
    "cache",
    "cm4-prepared",
    "0d9d2632e0d5f468ac7b5e23-51e845e0fbdb",
    "execution",
    "terminal-review.json",
)
OUT_DIR = os.path.join(REPO_ROOT, "pipeline_v2", "reviews", "cm4_source_authority_audit_20261205")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def expand_tool_specs(rendered_payload):
    m6 = rendered_payload.get("m6", {})
    lib = m6.get("tool_field_specs", {})

    def exp(val):
        if isinstance(val, dict):
            if set(val) == {"spec_ref"}:
                return exp(lib[val["spec_ref"]])
            return {k: exp(v) for k, v in val.items()}
        if isinstance(val, list):
            return [exp(x) for x in val]
        return val

    tools = []
    for t in rendered_payload.get("available_tools", []):
        tc = copy.deepcopy(t)
        if "parameters" in tc and lib:
            tc["parameters"] = exp(tc["parameters"])
        tools.append(tc)
    return tools


def resolve_choices(node, choices_map):
    if isinstance(node, dict):
        if "choices_from" in node and isinstance(node["choices_from"], str):
            key = node["choices_from"].split(".")[-1]
            return {**node, "resolved_enum": choices_map.get(key, [])}
        return {k: resolve_choices(v, choices_map) for k, v in node.items()}
    if isinstance(node, list):
        return [resolve_choices(x, choices_map) for x in node]
    return node


def slice_text(raw_bytes, span):
    return raw_bytes[span[0]:span[1]].decode("utf-8")


# Per-need structural authority metadata grounded in full 053591.txt bytes (verified against raw_bytes).
# Each entry maps gate_ref -> structural facts + classification.
AUDIT_CLASSIFICATION = {
    "gate-bca39c68daebbffbb129a79a": {
        "audit_id": "N01",
        "paragraph_num": "[14]",
        "category": "A",
        "subcategory": "speaker_in_main_sentence_unnamed_case_authority",
        "authority_intro_span": [5559, 5591],
        "closing_or_citation_span": None,
        "authority_status": "Speaker/quote intro ('The officer further noted that \"') is inside the main sentence; no named case precedent exists anywhere in paragraph [14] or adjacent [13]/[15].",
        "expected_support_spans": [],
        "expected_support_refs": [],
        "reading_path_needed": False,
        "notes": [
            "Model set attribution='court' although the sentence quotes the PRRA officer ('The officer further noted that...').",
            "Quote spans across N01 and N02 (missing closing quote in N01 and ungrouped).",
            "Preceding part of [14] ([5232, 5559], screened in T13) contains only facts about Vania's psychological state/mental health care in Mexico; no authority text was omitted by partial delivery in T14.",
        ],
    },
    "gate-e6f067df6faa95a03383a05b": {
        "audit_id": "N02",
        "paragraph_num": "[14]",
        "category": "B",
        "subcategory": "delivered_speaker_attribution_omitted_unnamed_case",
        "authority_intro_span": [5559, 5591],
        "closing_or_citation_span": None,
        "authority_status": "Main sentence starts 'However, the concept of the best interest of a child...' without the speaker frame ('The officer further noted that \"') in p000018@5559:5859.s1 ([5559, 5750]). Paragraph [14] contains no named case precedent.",
        "expected_support_spans": [[5559, 5750]],
        "expected_support_refs": ["p000018@5559:5859.s1"],
        "reading_path_needed": False,
        "notes": [
            "p000018@5559:5859.s1 was delivered in the same turn T14 and was selectable in a_supports.span_ref, yet model emitted a_supports=[].",
            "Model also set attribution='court' instead of 'lower_tribunal' and did not group N01+N02.",
            "Distinction: omitted support s1 supplies speaker/quote-frame attribution ('The officer further noted that...'), NOT a named case citation (none exists in [14]).",
        ],
    },
    "gate-c87848c92130ac3c0fe1993f": {
        "audit_id": "N03",
        "paragraph_num": "[15]",
        "category": "A",
        "subcategory": "self_contained_with_inline_citation",
        "authority_intro_span": None,
        "closing_or_citation_span": [6160, 6217],
        "authority_status": "Full single-sentence paragraph; inline citation (<FRAGMENT_SUPPRESSED> [2008] F.C.J. No. 601 (<FRAGMENT_SUPPRESSED>) is inside the main sentence [5861, 6217].",
        "expected_support_spans": [],
        "expected_support_refs": [],
        "reading_path_needed": False,
        "notes": [
            "Case name is masked by <FRAGMENT_SUPPRESSED> in source corpus, not by payload truncation.",
            "citation_lookup.literal_citations() does not match F.C.J., so no .citation1 segment was generated.",
        ],
    },
    "gate-944f4c200724479585c6e64e": {
        "audit_id": "N04",
        "paragraph_num": "[17]",
        "category": "A",
        "subcategory": "self_contained_with_inline_citations",
        "authority_intro_span": None,
        "closing_or_citation_span": [6587, 6703],
        "authority_status": "Full single-sentence paragraph; inline citations (<FRAGMENT_SUPPRESSED> Imm. L.R. (3d) 52, 324 F.T.R. 71, <FRAGMENT_SUPPRESSED> [2004] F.C.J. No. 1739 (QL)) are inside the main sentence [6219, 6703].",
        "expected_support_spans": [],
        "expected_support_refs": [],
        "reading_path_needed": False,
        "notes": [
            "p000020.citation1 ([6634, 6647]: '324 F.T.R. 71') was offered in a_supports.span_ref in T11 and not selected (omitting it prevents exact CitationLookup.match, though the literal citation text is already inside proposition.text).",
            "Model labeled attribution='court' even though the sentence begins 'the applicants argue firstly...'.",
        ],
    },
    "gate-4bded563a9d24d6471aae0ed": {
        "audit_id": "N05",
        "paragraph_num": "[18]",
        "category": "A",
        "subcategory": "outer_authority_intro_in_main_sentence",
        "authority_intro_span": [6705, 6822],
        "closing_or_citation_span": None,
        "authority_status": "Lead-in 'In Level, where the extrinsic evidence in question was a medical report, the Court stated at para. 21 that:' is inside the main sentence [6705, 7008].",
        "expected_support_spans": [],
        "expected_support_refs": [],
        "reading_path_needed": False,
        "notes": [
            "Full reporter citations for [17] (324 F.T.R. 71 / [2004] F.C.J. No. 1739 (QL), with <FRAGMENT_SUPPRESSED> case names) appear in preceding paragraph [17] (p000020, not yet delivered at T01), while 'Level' at para. 21 is explicitly named inside N05 itself.",
        ],
    },
    "gate-2b53a870b6f210bf464149eb": {
        "audit_id": "N06",
        "paragraph_num": "[18]",
        "category": "C",
        "subcategory": "missing_outer_authority_leadin_in_partial_turn",
        "authority_intro_span": [6705, 6822],
        "closing_or_citation_span": None,
        "authority_status": "Sentence inside the Level para. 21 block quote; outer authority ([6705, 7008], 'In Level, ... the Court stated at para. 21 that:') was NOT delivered in T03's rendered payload (only [7008, 7213] delivered).",
        "expected_support_spans": [[6705, 7008]],
        "expected_support_refs": [],
        "reading_path_needed": True,
        "reading_path_used": False,
        "notes": [
            "Host BoundaryIndex.lead_in_span() failed to match 'the Court stated at para. 21 that:' because regex requires colon directly after 'stated'.",
            "Reading/reopen paths existed in T03 (read_survey_region & reopen_source_region r10 -> [6705, 7008]; need_more_context; show_source_need_details r2), and model did not use any of them.",
            "Note also: read_survey_region on [6705, 7008] replaces the active window with [6705, 7008] alone, and need_more_context on [7008, 7213] extends right first ([7008, 7619]), not left to [6705, 7008].",
        ],
    },
    "gate-17983cab1d4246cd5d73bee1": {
        "audit_id": "N07",
        "paragraph_num": "[18]",
        "category": "C",
        "subcategory": "missing_outer_authority_leadin_in_partial_turn",
        "authority_intro_span": [6705, 6822],
        "closing_or_citation_span": None,
        "authority_status": "Sentence inside the Level para. 21 block quote; outer authority ([6705, 7008], 'In Level, ...') was NOT delivered in T03's rendered payload (only [7008, 7213] delivered).",
        "expected_support_spans": [[6705, 7008]],
        "expected_support_refs": [],
        "reading_path_needed": True,
        "reading_path_used": False,
        "notes": [
            "Same turn T03 as N06. Outer lead-in [6705, 7008] absent from excerpts and a_supports.",
            "Reading/reopen paths existed (read_survey_region & reopen_source_region r10 -> [6705, 7008]; need_more_context; show_source_need_details r2); unused by model.",
        ],
    },
    "gate-8535ae4414d00238cb373ae0": {
        "audit_id": "N08",
        "paragraph_num": "[18]",
        "category": "C",
        "subcategory": "missing_outer_authority_leadin_in_partial_turn",
        "authority_intro_span": [6705, 6822],
        "closing_or_citation_span": None,
        "authority_status": "Sentence inside the Level para. 21 block quote; outer authority ([6705, 7008], 'In Level, ...') was NOT delivered in T02's rendered payload (only [7008, 7310] delivered).",
        "expected_support_spans": [[6705, 7008]],
        "expected_support_refs": [],
        "reading_path_needed": True,
        "reading_path_used": False,
        "notes": [
            "T01 delivered full p000021 [6705, 7619], where model assessed only s1 and s5, leaving [7008, 7310] for T02.",
            "BoundaryIndex.lead_in_span() failed on 'stated at para. 21 that:', so T02 lacked [6705, 7008] in excerpts and a_supports.",
            "Reading/reopen paths existed in T02 (read_survey_region & reopen_source_region r9 -> [6705, 7008]; need_more_context; show_source_need_details r3); unused by model.",
        ],
    },
    "gate-0016d716728f9f6e8c2bbe4d": {
        "audit_id": "N09",
        "paragraph_num": "[18]",
        "category": "B",
        "subcategory": "outer_authority_delivered_selectable_omitted_nested_quote",
        "authority_intro_span": [6705, 6822],
        "closing_or_citation_span": [7310, 7420],
        "authority_status": "Nested quote inside Level para. 21: main sentence names inner Lord Loreburn L.C. in <FRAGMENT_SUPPRESSED> (H.L.) at page 182, while outer authority Level (p000021.s1 [6705, 7008]) was delivered and selectable in T01 but NOT retained.",
        "expected_support_spans": [[6705, 7008]],
        "expected_support_refs": ["p000021.s1"],
        "reading_path_needed": False,
        "notes": [
            "Full p000021 [6705, 7619] was delivered in T01 and p000021.s1 was selectable in a_supports.span_ref.",
            "Model left a_supports=[] and attribution='court'; text lead-in of Level was lost at source_gate (may contribute to downstream review ambiguity, though causal attribution to specific downstream errors requires controlled ablation).",
        ],
    },
    "gate-ca9f1c37ead7de82419f9579": {
        "audit_id": "N10",
        "paragraph_num": "[20]",
        "category": "A",
        "subcategory": "self_contained_with_inline_citations",
        "authority_intro_span": None,
        "closing_or_citation_span": [8458, 8589],
        "authority_status": "Full single-sentence paragraph; both inline citations (<FRAGMENT_SUPPRESSED> [2008] F.C.J. No. 1014 (<FRAGMENT_SUPPRESSED> [2005] F.C.J. No. 366 (QL)) are inside [8168, 8589].",
        "expected_support_spans": [],
        "expected_support_refs": [],
        "reading_path_needed": False,
        "notes": [
            "Case names are masked by <FRAGMENT_SUPPRESSED> in source corpus; attribution='party' matches 'the applicants submit'.",
            "Paragraph [20] mixes two separate case citations with factual premises; no external A context is missing.",
        ],
    },
    "gate-6603c1c5e0735fb8004aca59": {
        "audit_id": "N11",
        "paragraph_num": "[21]",
        "category": "A",
        "subcategory": "outer_authority_intro_in_main_sentence",
        "authority_intro_span": [8591, 8765],
        "closing_or_citation_span": None,
        "authority_status": "Outer authority 'Justice Lagacé ... <FRAGMENT_SUPPRESSED> [2008] F.C.J. No 564 (QL), at paras. 23-24:' is inside the main sentence [8591, 8868].",
        "expected_support_spans": [],
        "expected_support_refs": [],
        "reading_path_needed": False,
        "notes": [
            "Sentence quotes the first sentence of Lagacé's para. 23 ('The applicants submit...'); the substantive legal rule follows in N12-N14 (ungrouped).",
        ],
    },
    "gate-3b7c9c364d2954267ba90663": {
        "audit_id": "N12",
        "paragraph_num": "[21]",
        "category": "B",
        "subcategory": "outer_authority_delivered_selectable_omitted_nested_quote",
        "authority_intro_span": [8591, 8765],
        "closing_or_citation_span": [8868, 8971],
        "authority_status": "Nested authority inside Lagacé's quote: main sentence has inner <FRAGMENT_SUPPRESSED> [2007] F.C.J. No. 882 (QL), at para. 1, while outer authority Lagacé / [2008] F.C.J. No 564 (p000024@8591:9212.s1 [8591, 8868]) was delivered and selectable in T04 but NOT retained.",
        "expected_support_spans": [[8591, 8868]],
        "expected_support_refs": ["p000024@8591:9212.s1"],
        "reading_path_needed": False,
        "notes": [
            "Both s1 ([8591, 8868]) and s2 ([8868, 9212]) were delivered in T04 and s1 was selectable in a_supports.span_ref.",
            "Model left a_supports=[] and attribution='court'.",
        ],
    },
    "gate-6ce6f1cce90e2732e7d1c18e": {
        "audit_id": "N13",
        "paragraph_num": "[21]",
        "category": "C",
        "subcategory": "missing_outer_authority_and_above_referent_plus_omitted_trailing_citation",
        "authority_intro_span": [8591, 8765],
        "closing_or_citation_span": [9855, 9918],
        "authority_status": "Continues Lagacé's quote & cites '(<FRAGMENT_SUPPRESSED>, above, at para. 7)', ending mid-quote. Both outer Lagacé ([8591, 8868]) and the 'above' referent [2007] F.C.J. No. 882 ([8868, 9212]) were NOT delivered in T05; additionally, trailing citation s3 ([9855, 9918], 'para. 8') WAS delivered in T05 and not kept.",
        "expected_support_spans": [[8591, 8868], [8868, 9212], [9855, 9918]],
        "expected_support_refs": ["p000024@9212:9918.s3"],
        "reading_path_needed": True,
        "reading_path_used": False,
        "notes": [
            "Windowing split p000024 into T04 ([8591, 9212]) and T05 ([9212, 9918]); BoundaryIndex.lead_in_span() failed on both 'at paras. 23-24:' and 'at para. 1:', so T05 received NO lead-in context.",
            "Reading/reopen paths existed in T05 (read_survey_region & reopen_source_region r14 -> [8591, 9212], r18 -> [8868, 9212]; need_more_context would extend left to [8591, 9918]; show_source_need_details r3..r7); unused by model.",
            "Co-occurring B failure: p000024@9212:9918.s3 ([9855, 9918]) was delivered & selectable in T05 and omitted.",
        ],
    },
    "gate-75d1ce27efa3f851831a9d99": {
        "audit_id": "N14",
        "paragraph_num": "[21]",
        "category": "C",
        "subcategory": "missing_outer_authority_and_above_referent_plus_omitted_trailing_citation",
        "authority_intro_span": [8591, 8765],
        "closing_or_citation_span": [9855, 9918],
        "authority_status": "Concluding sentence of nested quote ('Thus the focus is on hardship, which has a risk component, not on risk as such.\"') with NO citation inside [9774, 9855]. Both outer Lagacé ([8591, 8868]) and 'above' referent [2007] F.C.J. No. 882 ([8868, 9212]) were NOT delivered in T05; trailing citation s3 ([9855, 9918]) WAS delivered in T05 and omitted, then screened in T06.",
        "expected_support_spans": [[8591, 8868], [8868, 9212], [9855, 9918]],
        "expected_support_refs": ["p000024@9212:9918.s3"],
        "reading_path_needed": True,
        "reading_path_used": False,
        "notes": [
            "Reading/reopen paths existed in T05 (read_survey_region & reopen_source_region r14 -> [8591, 9212], r18 -> [8868, 9212]; need_more_context would extend left to [8591, 9918]); unused by model.",
            "Co-occurring B failure: trailing citation p000024@9212:9918.s3 ([9855, 9918]: '(Emphasis added.) (<FRAGMENT_SUPPRESSED>, above, at para. 8).') was delivered & selectable in T05, omitted from a_supports, and screened out in T06 as truncated/no_search_needed.",
        ],
    },
    "gate-0e9d656d35655b3e6d89a563": {
        "audit_id": "N15",
        "paragraph_num": "[25]",
        "category": "A",
        "subcategory": "outer_authority_intro_in_main_sentence_with_nested_refs",
        "authority_intro_span": [10475, 10693],
        "closing_or_citation_span": None,
        "authority_status": "Outer authority (<FRAGMENT_SUPPRESSED> D.L.R (4th) 139 at paras 11 and 12, Justice Décary stated:) AND inner references (Suresh, Baker) are all inside the main sentence [10475, 10892].",
        "expected_support_spans": [],
        "expected_support_refs": [],
        "reading_path_needed": False,
        "notes": [
            "In T08 only [10475, 10892] was delivered; no separate support span exists for Décary.",
            "Original retrieval_query='S' collapsed to 1 char under XGrammar pattern='\\S' (cannot infer Suresh vs outer Décary from 1-char collapse; attribution='court').",
        ],
    },
    "gate-d15f48491b33fac5421df835": {
        "audit_id": "N16",
        "paragraph_num": "[25]",
        "category": "B",
        "subcategory": "outer_authority_delivered_selectable_omitted_nested_ref",
        "authority_intro_span": [10475, 10693],
        "closing_or_citation_span": None,
        "authority_status": "Sentence 2 of Justice Décary's quote (mentions Baker inside quote). Outer authority p000028@10475:11334.s1 ([10475, 10892], D.L.R (4th) 139 / Justice Décary) was delivered and selectable in T07, NOT retained.",
        "expected_support_spans": [[10475, 10892]],
        "expected_support_refs": ["p000028@10475:11334.s1"],
        "reading_path_needed": False,
        "notes": [
            "Model assessed s2, s3, s4 in T07 without selecting s1 in a_supports and without grouping.",
        ],
    },
    "gate-cdebb18e4eff4ebaed9fe6b0": {
        "audit_id": "N17",
        "paragraph_num": "[25]",
        "category": "B",
        "subcategory": "outer_authority_delivered_selectable_omitted_nested_ref",
        "authority_intro_span": [10475, 10693],
        "closing_or_citation_span": None,
        "authority_status": "Sentence 3 of Justice Décary's quote (mentions Suresh inside quote). Outer authority p000028@10475:11334.s1 ([10475, 10892], D.L.R (4th) 139 / Justice Décary) was delivered and selectable in T07, NOT retained.",
        "expected_support_spans": [[10475, 10892]],
        "expected_support_refs": ["p000028@10475:11334.s1"],
        "reading_path_needed": False,
        "notes": [
            "Model assessed s2, s3, s4 in T07 without selecting s1 in a_supports.",
        ],
    },
    "gate-6c35990037854db56f029f94": {
        "audit_id": "N18",
        "paragraph_num": "[25]",
        "category": "B",
        "subcategory": "outer_authority_delivered_selectable_omitted_no_inner_name",
        "authority_intro_span": [10475, 10693],
        "closing_or_citation_span": None,
        "authority_status": "Sentence 4 of Justice Décary's quote (no case name inside [11225, 11334]). Outer authority p000028@10475:11334.s1 ([10475, 10892], D.L.R (4th) 139 / Justice Décary) was delivered and selectable in T07, NOT retained.",
        "expected_support_spans": [[10475, 10892]],
        "expected_support_refs": ["p000028@10475:11334.s1"],
        "reading_path_needed": False,
        "notes": [
            "Deferred in downstream replay (replay_need_id=None, status=search_deferred).",
        ],
    },
    "gate-67a07b4d1427e5a6256560ac": {
        "audit_id": "N19",
        "paragraph_num": "[25]",
        "category": "B",
        "subcategory": "outer_authority_delivered_via_context_span_selectable_omitted",
        "authority_intro_span": [10475, 10693],
        "closing_or_citation_span": None,
        "authority_status": "Sentence 5 of Justice Décary's quote (mentions Baker, supra, at paragraph 75). Outer lead-in p000028@10475:10691.s1 ([10475, 10691], D.L.R (4th) 139 / Justice Décary) WAS delivered via survey_context_spans and selectable in a_supports in T09, NOT retained.",
        "expected_support_spans": [[10475, 10691]],
        "expected_support_refs": ["p000028@10475:10691.s1"],
        "reading_path_needed": False,
        "notes": [
            "BoundaryIndex.lead_in_span() matched 'Justice Décary stated:' in T09, delivering [10475, 10691] alongside [11334, 12177].",
            "Deferred in downstream replay (replay_need_id=None, status=search_deferred).",
        ],
    },
    "gate-7b979879fbd591969fa386f7": {
        "audit_id": "N20",
        "paragraph_num": "[25]",
        "category": "B",
        "subcategory": "outer_authority_delivered_via_context_span_selectable_omitted",
        "authority_intro_span": [10475, 10693],
        "closing_or_citation_span": [11909, 12160],
        "authority_status": "Sentence 6 of Justice Décary's quote (mentions Justice Nadon). Outer lead-in p000028@10475:10691.s1 ([10475, 10691], D.L.R (4th) 139 / Justice Décary) AND nested closing citation s3 ([11909, 12160]) WERE delivered and selectable in T09, NOT retained.",
        "expected_support_spans": [[10475, 10691], [11909, 12160]],
        "expected_support_refs": ["p000028@10475:10691.s1", "p000028@11334:12177.s3"],
        "reading_path_needed": False,
        "notes": [
            "Model left a_supports=[] and attribution='court'.",
        ],
    },
    "gate-c2c8955b94fcf911008478c9": {
        "audit_id": "N21",
        "paragraph_num": "[25]",
        "category": "B",
        "subcategory": "outer_authority_delivered_via_context_span_selectable_omitted",
        "authority_intro_span": [10475, 10693],
        "closing_or_citation_span": [12160, 12177],
        "authority_status": "Sentence 7 of Justice Décary's quote (contains nested F.C.A. / [1995] 3 S.C.R. vii citation). Outer lead-in p000028@10475:10691.s1 ([10475, 10691], D.L.R (4th) 139 / Justice Décary) WAS delivered via survey_context_spans and selectable in T09, NOT retained.",
        "expected_support_spans": [[10475, 10691]],
        "expected_support_refs": ["p000028@10475:10691.s1"],
        "reading_path_needed": False,
        "notes": [
            "Also s2 ([11633, 11909], Justice Nadon) and s4 ([12160, 12177], '[Emphasis added.]') were delivered in T09; s4 was screened as truncated in T10.",
        ],
    },
}


# Independent 7-dimension audit judgments (Nhận định của người audit - manual legal/semantic evaluation,
# NOT automatically proven by host schema/code assertions). Ambiguous cases are marked "chưa xác định".
INDEPENDENT_AUDIT_DIMENSIONS = {
    "gate-bca39c68daebbffbb129a79a": {  # N01 [14]
        "main_sentence_has_required_source_text": True,
        "main_sentence_source_text_note": "Chứa khung dẫn lời người ra quyết định ('The officer further noted that \"'), nhưng đoạn [14] KHÔNG có án lệ được viện dẫn.",
        "missing_part_in_actual_model_input": "none_in_paragraph_no_named_case",
        "missing_part_in_input_note": "Phần trước của [14] ([5232, 5559], đã screen tại T13) chỉ nêu tình tiết y tế/bối cảnh thực tế, không chứa authority bị cắt.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "incorrect",
        "speaker_attribution_expected": "lower_tribunal",
        "speaker_attribution_reason": "Câu mở bằng 'The officer further noted that \"...' là lời của PRRA/H&C officer, không phải Tòa án ('court').",
        "target_clarity_verdict": "no_named_case_authority",
        "target_clarity_note": "Không có án lệ nào được nêu tên trong [14]; trích dẫn của officer bị cắt dở giữa N01 và N02 (dấu ngoặc kép chưa đóng).",
        "needed_action": ["fix_attribution", "group_quote_with_N02", "review_whether_officer_remark_needs_case_search"],
        "needed_action_rationale": "Cần sửa attribution='lower_tribunal', gom N01+N02 thành trọn trích dẫn của officer, và xác định lại có thật sự cần search án lệ cho phát biểu tổng quát của officer hay không.",
    },
    "gate-e6f067df6faa95a03383a05b": {  # N02 [14]
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Bắt đầu trực tiếp từ 'However, the concept of the best interest of a child...' mà thiếu khung người nói ('The officer further noted that \"'). Không có tên án lệ trong [14].",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "Câu khung s1 ([5559, 5750]) có mặt trong T14 ngay trước s2.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000018@5559:5859.s1"],
        "speaker_attribution_verdict": "incorrect",
        "speaker_attribution_expected": "lower_tribunal",
        "speaker_attribution_reason": "Là câu tiếp nối trong phát biểu của officer tại [14]; gán 'court' khiến lời officer biến thành phát biểu trực tiếp của Tòa án.",
        "target_clarity_verdict": "no_named_case_authority",
        "target_clarity_note": "Chỉ thiếu khung người nói của officer (s1), không có án lệ nào bị ẩn.",
        "needed_action": ["select_a_supports(s1)", "fix_attribution", "group_quote_with_N01"],
        "needed_action_rationale": "Nếu tách riêng s2 phải gắn s1 làm support attribution và sửa attribution='lower_tribunal'; tốt hơn là gom với N01.",
    },
    "gate-c87848c92130ac3c0fe1993f": {  # N03 [15]
        "main_sentence_has_required_source_text": True,
        "main_sentence_source_text_note": "Nguyên văn 1 câu đầy đủ kèm citation nội dòng '<FRAGMENT_SUPPRESSED> [2008] F.C.J. No. 601 (<FRAGMENT_SUPPRESSED>)'. Tên án bị che sẵn trong corpus.",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "Toàn bộ đoạn [15] ([5861, 6217]) được giao đầy đủ tại T11.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "correct",
        "speaker_attribution_expected": "court",
        "speaker_attribution_reason": "Tòa án phát biểu trực tiếp nguyên tắc chuẩn xem xét lại (standard of review).",
        "target_clarity_verdict": "clear_but_corpus_masked",
        "target_clarity_note": "Một target duy nhất [2008] F.C.J. No. 601 (tên vụ án bị <FRAGMENT_SUPPRESSED> từ dữ liệu gốc; chú ý citation_lookup không tạo .citation1 cho F.C.J. và retrieval_query bị XGrammar rút thành 'F').",
        "needed_action": ["none_for_authority_or_attribution"],
        "needed_action_rationale": "Đủ authority và đúng speaker ở bước source_gate; chỉ bị giới hạn ngoài bước chọn nguồn (query 1 ký tự 'F' và thiếu reporter cue F.C.J.).",
    },
    "gate-944f4c200724479585c6e64e": {  # N04 [17]
        "main_sentence_has_required_source_text": True,
        "main_sentence_source_text_note": "Nguyên văn 1 câu đầy đủ chứa chuỗi parallel citations 'Imm. L.R. (3d) 52, 324 F.T.R. 71, ... [2004] F.C.J. No. 1739 (QL)'.",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "Toàn bộ đoạn [17] ([6219, 6703]) được giao đầy đủ tại T11.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000020.citation1"],
        "speaker_attribution_verdict": "incorrect",
        "speaker_attribution_expected": "party",
        "speaker_attribution_reason": "Câu bắt đầu bằng 'In the case at bar, the applicants argue firstly, that...' (lập luận của đương sự về việc chưa được cung cấp báo cáo WHO), KHÔNG phải nhận định của 'court'.",
        "target_clarity_verdict": "mixed_party_facts_with_single_case_citations",
        "target_clarity_note": "Trộn tình tiết vụ án (tài liệu WHO tại Mexico) với 3 parallel citations của cùng một án lệ (chính là Level ở [18]); trong T11 có sẵn cue p000020.citation1 ('324 F.T.R. 71') nhưng model không chọn.",
        "needed_action": ["fix_attribution", "optionally_select_citation1"],
        "needed_action_rationale": "Cần sửa attribution='party', có thể giữ cue p000020.citation1 hoặc tách rõ phần lập luận thực chất của đương sự và nguyên tắc pháp lý dẫn kèm.",
    },
    "gate-4bded563a9d24d6471aae0ed": {  # N05 [18] s1
        "main_sentence_has_required_source_text": True,
        "main_sentence_source_text_note": "Chứa khung dẫn nguồn ngoại: 'In Level, ... the Court stated at para. 21 that:' kèm câu đầu trích dẫn (full reporter citation của Level nằm ở [17]).",
        "missing_part_in_actual_model_input": "none_in_paragraph_full_cite_in_prior_paragraph",
        "missing_part_in_input_note": "T01 giao trọn đoạn [18] ([6705, 7619]); đoạn [17] chứa parallel citations chưa được giao ở T01 nhưng 'Level, para. 21' đã nằm ngay trong N05.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source vs court (contract chưa phân định rạch ròi cho án lệ được Tòa án trích dẫn trực tiếp)",
        "speaker_attribution_reason": "Câu trích trực tiếp đoạn 21 từ án lệ Level; gán 'court' có thể hợp lý nếu hiểu Tòa đang trích chuẩn mực án lệ, nhưng xét theo khung người phát biểu gốc trong ngoặc trích thì đó là 'quoted_source' (Level).",
        "target_clarity_verdict": "clear_outer_level_though_quote_fragmented",
        "target_clarity_note": "Target là án lệ Level (para. 21), tuy nhiên N05 chỉ giữ câu 1 và tách rời khỏi phần còn lại của đoạn trích Level (N06–N09).",
        "needed_action": ["group_block_quote_N05_to_N09", "clarify_attribution_quoted_vs_court"],
        "needed_action_rationale": "Cần gom N05–N09 thành một cụm trích dẫn thống nhất từ Level (kèm đối chiếu citation ở [17] khi cần) và quy định rõ chuẩn attribution.",
    },
    "gate-2b53a870b6f210bf464149eb": {  # N06 [18]
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Câu trần giữa đoạn trích của Level ('The source of the information is not of itself a differentiating matter...'), không có tên án hay khung dẫn.",
        "missing_part_in_actual_model_input": "outer_authority_missing_from_input",
        "missing_part_in_input_note": "T03 chỉ giao phần dư [7008, 7213]; phần đầu [6705, 7008] ('In Level, ... stated at para. 21 that:') không được giao trong input T03 do lead_in_span() hụt mẫu.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Level) vs court",
        "speaker_attribution_reason": "Thuộc lời trích từ Level (đã mất khung dẫn trong T03), model gán 'court' dựa trên cửa sổ cụt.",
        "target_clarity_verdict": "unresolved_without_missing_context",
        "target_clarity_note": "Đứng một mình câu N06 không rõ thuộc Level hay nhận định mới của Tòa hiện tại.",
        "needed_action": ["read_more_context_2_steps", "select_a_supports(p000021.s1)", "group_with_N05_N09", "clarify_attribution"],
        "needed_action_rationale": "Trong T03 phải gọi need_more_context 2 lượt (vì lượt 1 mở sang phải [7008:7619], lượt 2 mới mở sang trái tới [6705:7619]) rồi chọn p000021.s1 vào a_supports hoặc sửa host truyền lead-in trực tiếp.",
    },
    "gate-17983cab1d4246cd5d73bee1": {  # N07 [18]
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Câu trần ('The question is whether the applicant had the opportunity of dealing with the evidence.') trong đoạn trích Level, không có tên án hay khung dẫn.",
        "missing_part_in_actual_model_input": "outer_authority_missing_from_input",
        "missing_part_in_input_note": "Cùng turn T03 như N06: phần đầu [6705, 7008] vắng mặt trong T03.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Level) vs court",
        "speaker_attribution_reason": "Cùng đoạn trích Level bị cụt đầu ở T03.",
        "target_clarity_verdict": "unresolved_without_missing_context",
        "target_clarity_note": "Không tự định danh được authority nếu thiếu [6705, 7008].",
        "needed_action": ["read_more_context_2_steps", "select_a_supports(p000021.s1)", "group_with_N05_N09", "clarify_attribution"],
        "needed_action_rationale": "Giống N06: thiếu s1 do lỗi lead-in + thứ tự mở rộng sang phải trước của need_more_context.",
    },
    "gate-8535ae4414d00238cb373ae0": {  # N08 [18]
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Câu 'This is what the long-established authorities indicate the rules of procedural fairness require.' không chứa tên án hay khung dẫn.",
        "missing_part_in_actual_model_input": "outer_authority_missing_from_input",
        "missing_part_in_input_note": "T02 chỉ giao [7008, 7310]; phần đầu [6705, 7008] ('In Level, ...') không được giao trong T02.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Level) vs court",
        "speaker_attribution_reason": "Thuộc phần kết đoạn trích của Level (trước khi Level trích Lord Loreburn); vắng khung dẫn trong T02.",
        "target_clarity_verdict": "unresolved_without_missing_context",
        "target_clarity_note": "Chỉ có đại từ 'This' và cụm chung 'long-established authorities', phụ thuộc hoàn toàn vào [6705, 7008].",
        "needed_action": ["read_more_context_2_steps", "select_a_supports(p000021.s1)", "group_with_N05_N09", "clarify_attribution"],
        "needed_action_rationale": "Trong T02 cũng cần 2 lượt need_more_context để kéo [6705, 7008] vào cửa sổ rồi gắn p000021.s1.",
    },
    "gate-0016d716728f9f6e8c2bbe4d": {  # N09 [18]
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Có tên nguồn lồng trong ('In the well known words of Lord Loreburn L.C. in <FRAGMENT_SUPPRESSED> (H.L.) at page 182:'), nhưng thiếu authority ngoài Level (p000021.s1).",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "T01 giao trọn đoạn [18] ([6705, 7619]); p000021.s1 nằm sẵn ngay trong T01 và chọn được.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000021.s1"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Lord Loreburn L.C. được trích qua Level)",
        "speaker_attribution_reason": "Tồn tại 2 lớp trích dẫn (Beaudry J. -> Level -> Lord Loreburn L.C., H.L.); model gán 'court' và bỏ qua s1 nên mất phân tầng.",
        "target_clarity_verdict": "mixed_outer_and_inner",
        "target_clarity_note": "Trộn authority ngoài (Level, đã giao ở T01 nhưng bị bỏ) và authority trong (Lord Loreburn L.C. / H.L. bị mask tên).",
        "needed_action": ["select_a_supports(p000021.s1)", "disambiguate_outer_Level_vs_inner_Loreburn", "clarify_attribution"],
        "needed_action_rationale": "Model đáng lẽ phải chọn p000021.s1 làm support và tách/định rõ đích truy hồi là Level hay án House of Lords được trích trong Level.",
    },
    "gate-ca9f1c37ead7de82419f9579": {  # N10 [20]
        "main_sentence_has_required_source_text": True,
        "main_sentence_source_text_note": "Đầy đủ nguyên đoạn [20] ([8168, 8589]), gồm 2 citation inline '[2008] F.C.J. No. 1014' và '[2005] F.C.J. No. 366 (QL)'.",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "Toàn bộ đoạn [20] được giao đầy đủ tại T12.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "correct",
        "speaker_attribution_expected": "party",
        "speaker_attribution_reason": "Câu bắt đầu 'Secondly, the applicants submit...' — model gán attribution='party' đúng.",
        "target_clarity_verdict": "multiple_authorities_mixed",
        "target_clarity_note": "Đủ text nguồn nhưng chứa HAI án lệ khác nhau ([2008] F.C.J. No. 1014 và [2005] F.C.J. No. 366 (QL)) trộn cùng tình tiết establishment/loss of ties của đương sự trong một search need.",
        "needed_action": ["split_or_disambiguate_2_authorities"],
        "needed_action_rationale": "Không thiếu support span từ context, nhưng về truy hồi cần tách hoặc tạo 2 mục truy hồi tương ứng 2 authority thay vì 1 need gộp + 1 ký tự 'F'.",
    },
    "gate-6603c1c5e0735fb8004aca59": {  # N11 [21] s1
        "main_sentence_has_required_source_text": True,
        "main_sentence_source_text_note": "Chứa authority ngoài 'Justice Lagacé ... [2008] F.C.J. No 564 (QL), at paras. 23-24:' ngay trong câu chính.",
        "missing_part_in_actual_model_input": "none_in_window_trailing_sentences_in_T05",
        "missing_part_in_input_note": "T04 giao [8591, 9212] (gồm s1=[8591,8868] và s2=[8868,9212]); phần sau của [21] ([9212, 9918]) ở T05.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "mixed",
        "speaker_attribution_expected": "quoted_source (Justice Lagacé tóm tắt lập luận 'The applicants submit...' trong vụ đó)",
        "speaker_attribution_reason": "Trộn 3 tầng: Tòa hiện tại dẫn Justice Lagacé ([2008] F.C.J. No 564), còn vế sau dấu hai chấm là 'The applicants submit...' (lời đương sự trong vụ của Lagacé); gán 'court' làm mờ chủ thể thực sự.",
        "target_clarity_verdict": "mixed_outer_authority_and_party_submission",
        "target_clarity_note": "Dù có đủ citation của Lagacé, phần mệnh đề sau dấu hai chấm mới chỉ là tóm tắt lập luận đương sự trong vụ cũ (quy tắc pháp lý thực chất bắt đầu ở N12–N14).",
        "needed_action": ["group_with_N12_N14_or_reassess_rule_vs_party_frame", "clarify_attribution"],
        "needed_action_rationale": "Nên giữ s1 như phần dẫn ngữ cảnh/gom cụm với N12–N14 thay vì để nguyên một search need độc lập gán attribution='court'.",
    },
    "gate-3b7c9c364d2954267ba90663": {  # N12 [21] s2
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Chỉ có authority lồng bên trong ('Instructively, this Court asserts in <FRAGMENT_SUPPRESSED> [2007] F.C.J. No. 882 (QL), at para. 1:'), thiếu authority ngoài Justice Lagacé [2008] F.C.J. No 564 (QL).",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "s1 ([8591, 8868]) được giao và chọn được trong T04 cùng lúc với s2.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000024@8591:9212.s1"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Justice Lagacé trích [2007] F.C.J. No. 882)",
        "speaker_attribution_reason": "Cụm 'this Court asserts...' nằm BÊN TRONG đoạn trích của Justice Lagacé (s1), không phải phát ngôn trực tiếp của Beaudry J.; model gán 'court' và bỏ qua s1.",
        "target_clarity_verdict": "mixed_outer_and_inner",
        "target_clarity_note": "Có hai authority rõ (Lagacé 2008 ở ngoài và 2007 FCJ 882 ở trong), nhưng thiếu s1 khiến quan hệ trích dẫn hai tầng bị phẳng hóa.",
        "needed_action": ["select_a_supports(s1)", "disambiguate_outer_Lagace_vs_inner_2007FCJ882", "clarify_attribution"],
        "needed_action_rationale": "Phải chọn s1 vào a_supports và tách/xác định đích truy hồi là Lagacé (2008), 2007 FCJ 882, hay cả hai.",
    },
    "gate-6ce6f1cce90e2732e7d1c18e": {  # N13 [21]
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Chỉ có tham chiếu hồi chỉ '(<FRAGMENT_SUPPRESSED>, above, at para. 7)' và bị đứt câu trước '. Thus'. Thiếu cả Lagacé ([8591,8868]), vật quy chiếu 'above' ([2007] F.C.J. No. 882 ở [8868,9212]), và đoạn chốt para. 8 ở s3.",
        "missing_part_in_actual_model_input": "left_authorities_missing_from_input_while_trailing_s3_present",
        "missing_part_in_input_note": "T05 chỉ giao [9212, 9918]: vắng mặt [8591, 9212] bên trái (do lead_in_span hụt mẫu), nhưng s3 ([9855, 9918], 'para. 8') CÓ MẶT trong T05 và cũng bị model bỏ qua.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000024@9212:9918.s3"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Lagacé trích 2007 FCJ 882)",
        "speaker_attribution_reason": "Cùng trích dẫn 2 tầng như N12; gán 'court' do mất khung trên.",
        "target_clarity_verdict": "unresolved_anaphoric_above_and_missing_outer",
        "target_clarity_note": "'<FRAGMENT_SUPPRESSED>, above, at para. 7' bất định nếu không có [8868, 9212] ([2007] F.C.J. No. 882) và [8591, 8868] (Lagacé).",
        "needed_action": ["read_more_context_1_step", "select_a_supports(s1,s2,s3)", "group_N13_N14_with_s3", "clarify_attribution"],
        "needed_action_rationale": "Trong T05 cần gọi need_more_context 1 lượt (vì đang chạm cuối đoạn 9918, host mở sang trái trọn [8591, 9918]) để gắn s1+s2, đồng thời gắn s3 và gom N13+N14 (câu bị tách giữa ngoặc kép).",
    },
    "gate-75d1ce27efa3f851831a9d99": {  # N14 [21]
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Chỉ là mảnh kết câu trích dẫn ('Thus the focus is on hardship, which has a risk component, not on risk as such.\"'), hoàn toàn không có tên án hay citation.",
        "missing_part_in_actual_model_input": "left_authorities_missing_from_input_while_trailing_s3_present",
        "missing_part_in_input_note": "T05 thiếu [8591, 9212] bên trái; có sẵn s3 ([9855, 9918]: '(Emphasis added.) (<FRAGMENT_SUPPRESSED>, above, at para. 8).') ngay trong T05 nhưng model bỏ qua (rồi T06 screen s3 là truncated).",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000024@9212:9918.s3"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Lagacé trích 2007 FCJ 882)",
        "speaker_attribution_reason": "Mảnh kết trích dẫn nhiều tầng; bị gán 'court'.",
        "target_clarity_verdict": "no_authority_in_fragment_and_missing_outer",
        "target_clarity_note": "Không có tên nguồn nào trong N14; phụ thuộc hoàn toàn vào gom với N13 và đọc ngược [8591, 9212] + gắn s3.",
        "needed_action": ["read_more_context_1_step", "select_a_supports(s1,s2,s3)", "group_N13_N14_with_s3", "clarify_attribution"],
        "needed_action_rationale": "Nên gom trực tiếp với N13 thay vì tạo 1 need mồ côi không có authority.",
    },
    "gate-0e9d656d35655b3e6d89a563": {  # N15 [25] s1 (T08)
        "main_sentence_has_required_source_text": True,
        "main_sentence_source_text_note": "Chứa cả authority ngoài ('<FRAGMENT_SUPPRESSED> D.L.R (4th) 139 at paras 11 and 12, Justice Décary stated:') lẫn 2 tên án lồng trong ('Suresh', 'Baker').",
        "missing_part_in_actual_model_input": "none_for_intro_and_s1_remaining_quote_assessed_in_T07_T09",
        "missing_part_in_input_note": "T08 giao riêng phần còn sót [10475, 10892] sau khi T07 đánh giá s2–s4. Không thiếu authority dẫn nhập vì Décary + Suresh + Baker đều nằm trong s1.",
        "valid_support_refs_offered_in_turn": False,
        "offered_relevant_support_refs": [],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Justice Décary bình luận về Suresh và Baker) vs court",
        "speaker_attribution_reason": "Dù có khung 'Justice Décary stated:', model vẫn gán 'court' và phần chữ trong T08 gồm cả lời Tòa hiện tại ('It is worth reiterating...') lẫn câu đầu trích Décary.",
        "target_clarity_verdict": "chưa xác định",
        "target_clarity_note": "Giữ đủ cả authority ngoài (Décary / D.L.R) lẫn hai án nội tại (Suresh, Baker) KHÔNG đồng nghĩa đã xác định đúng target: retrieval_query bị rút gọn thành 'S' và cần chọn rõ target ngoài, trong, hay tách riêng.",
        "needed_action": ["disambiguate_outer_Decary_vs_inner_Suresh_Baker", "group_with_N16_N21", "clarify_attribution"],
        "needed_action_rationale": "Phải phân tách câu dẫn nhập của Tòa / authority ngoài (Décary) với tham chiếu Suresh & Baker bên trong và nối với N16–N21.",
    },
    "gate-d15f48491b33fac5421df835": {  # N16 [25] s2 (T07)
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Nêu 'with Baker' bên trong trích dẫn của Justice Décary, không có authority ngoài Décary / D.L.R.",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "T07 giao [10475, 11334]; s1 ([10475, 10892]) có mặt và chọn được trong T07.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000028@10475:11334.s1"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Justice Décary)",
        "speaker_attribution_reason": "Phát biểu nằm trong trích dẫn của Justice Décary về Baker; bị gán 'court' và không giữ s1.",
        "target_clarity_verdict": "mixed_outer_and_inner",
        "target_clarity_note": "Trong câu có tên nội tại Baker, nhưng thiếu support ngoài (s1: Décary / 120 D.L.R (4th) 139).",
        "needed_action": ["select_a_supports(s1)", "disambiguate_outer_vs_Baker", "group_with_N15_N21", "clarify_attribution"],
        "needed_action_rationale": "Cần chọn s1 làm support attribution và xác định rõ target là Décary hay Baker.",
    },
    "gate-cdebb18e4eff4ebaed9fe6b0": {  # N17 [25] s3 (T07)
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Nêu 'with Suresh' bên trong trích dẫn của Justice Décary, không có authority ngoài Décary / D.L.R.",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "T07 giao s1 ([10475, 10892]) và cho phép chọn vào a_supports.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000028@10475:11334.s1"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Justice Décary)",
        "speaker_attribution_reason": "Phát biểu của Justice Décary về Suresh; bị gán 'court'.",
        "target_clarity_verdict": "mixed_outer_and_inner",
        "target_clarity_note": "Có tên Suresh ở trong, thiếu support s1 (Décary) ở ngoài.",
        "needed_action": ["select_a_supports(s1)", "disambiguate_outer_vs_Suresh", "group_with_N15_N21", "clarify_attribution"],
        "needed_action_rationale": "Giống N16: phải giữ s1 để không mất tầng Décary.",
    },
    "gate-6c35990037854db56f029f94": {  # N18 [25] s4 (T07)
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Câu ngắn ('It is not the role of the courts to re-examine the weight given to the different factors by the officers.'), hoàn toàn không nêu tên án nào.",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "T07 giao s1 ([10475, 10892]) và cho phép chọn vào a_supports.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000028@10475:11334.s1"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Justice Décary)",
        "speaker_attribution_reason": "Lời của Justice Décary trong ngoặc trích; bị gán 'court'.",
        "target_clarity_verdict": "missing_outer_no_inner_name",
        "target_clarity_note": "Không có tên authority nào trong câu; không giữ s1 khiến need đứng trơ không rõ nguồn.",
        "needed_action": ["select_a_supports(s1)", "group_with_N15_N21", "clarify_attribution"],
        "needed_action_rationale": "Bắt buộc chọn s1 hoặc gom với N15–N21.",
    },
    "gate-67a07b4d1427e5a6256560ac": {  # N19 [25] (T09)
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Chỉ có tham chiếu hồi chỉ nội tại '(Baker, supra, at paragraph 75)', thiếu authority ngoài Justice Décary / D.L.R.",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "T09 được host giao p000028@10475:10691.s1 ([10475, 10691], D.L.R (4th) 139 / Justice Décary) qua survey_context_spans.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000028@10475:10691.s1"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Justice Décary nhắc lại Baker)",
        "speaker_attribution_reason": "Là tóm lược của Justice Décary về chuẩn mực 'alert, alive and sensitive' trong Baker; bị gán 'court'.",
        "target_clarity_verdict": "mixed_outer_and_inner",
        "target_clarity_note": "Có 'Baker, supra, para 75' bên trong nhưng mất authority ngoài Décary dù host đã cấp đúng s1 qua survey_context_spans.",
        "needed_action": ["select_a_supports(10475:10691.s1)", "disambiguate_outer_Decary_vs_Baker", "group_with_N15_N21", "clarify_attribution"],
        "needed_action_rationale": "Cần chọn p000028@10475:10691.s1 và gom cụm trích dẫn Décary.",
    },
    "gate-7b979879fbd591969fa386f7": {  # N20 [25] (T09)
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Nêu 'justly stated by Justice Nadon' bên trong trích dẫn Décary, nhưng thiếu CẢ authority ngoài (Décary ở 10475:10691.s1) LẪN citation của Justice Nadon nằm ở câu sau (s3: [1995] 3 S.C.R. vii).",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "Cả p000028@10475:10691.s1 và p000028@11334:12177.s3 đều có mặt và chọn được trong T09.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000028@10475:10691.s1", "p000028@11334:12177.s3"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Justice Décary dẫn lại Justice Nadon)",
        "speaker_attribution_reason": "Hai tầng authority lồng nhau (Décary dẫn Justice Nadon) nhưng gán chung 'court'.",
        "target_clarity_verdict": "mixed_outer_and_inner_split_citation",
        "target_clarity_note": "Citation kết câu [1995] 3 S.C.R. vii đi cùng ý của Justice Nadon bị tách sang N21 (s3), đồng thời thiếu s1 ngoài của Décary.",
        "needed_action": ["select_a_supports(10475:10691.s1, 11334:12177.s3)", "group_N20_N21_with_N15_N19", "clarify_attribution"],
        "needed_action_rationale": "Cần chọn cả hai supports hoặc gom N20+N21 vào cụm trích dẫn Décary.",
    },
    "gate-c2c8955b94fcf911008478c9": {  # N21 [25] (T09)
        "main_sentence_has_required_source_text": False,
        "main_sentence_source_text_note": "Chứa phần kết '(F.C.A.), leave to appeal refused, [1995] 3 S.C.R. vii)' (gắn với Justice Nadon ở N20), nhưng thiếu authority ngoài Justice Décary / D.L.R.",
        "missing_part_in_actual_model_input": "none_missing_in_input",
        "missing_part_in_input_note": "T09 giao sẵn p000028@10475:10691.s1 qua survey_context_spans.",
        "valid_support_refs_offered_in_turn": True,
        "offered_relevant_support_refs": ["p000028@10475:10691.s1"],
        "speaker_attribution_verdict": "chưa xác định",
        "speaker_attribution_expected": "quoted_source (Justice Décary trích / quy chiếu đến quyết định F.C.A. bị S.C.C. từ chối kháng cáo)",
        "speaker_attribution_reason": "Tiếp nối đoạn trích Décary + Nadon; bị gán 'court'.",
        "target_clarity_verdict": "mixed_outer_and_inner_split_citation",
        "target_clarity_note": "Giữ đuôi citation S.C.R. của án trong (tách từ N20), thiếu outer Décary dù s1 đã giao.",
        "needed_action": ["select_a_supports(10475:10691.s1)", "group_with_N20_and_N15_N19", "clarify_attribution"],
        "needed_action_rationale": "Gắn p000028@10475:10691.s1 và nối với N20 để giữ nguyên cặp Justice Nadon + [1995] 3 S.C.R. vii.",
    },
}


def compute_independent_dimension_summary(findings):
    """Aggregate independent dimension distributions directly from the 21 per-need audit records."""
    return {
        "sufficient_source_text_in_main_sentence": {
            "total_true": sum(1 for f in findings if f["audit_dimensions"]["main_sentence_has_required_source_text"] is True),
            "true_with_named_case_or_judicial_authority": sum(
                1 for f in findings
                if f["audit_dimensions"]["main_sentence_has_required_source_text"] is True
                and f["audit_dimensions"]["target_clarity_verdict"] != "no_named_case_authority"
            ),
            "true_speaker_intro_only_no_named_case": sum(
                1 for f in findings
                if f["audit_dimensions"]["main_sentence_has_required_source_text"] is True
                and f["audit_dimensions"]["target_clarity_verdict"] == "no_named_case_authority"
            ),
            "false_missing_frame_or_authority_in_main": sum(
                1 for f in findings if f["audit_dimensions"]["main_sentence_has_required_source_text"] is False
            ),
            "clean_single_authority_right_attribution_in_main": sum(
                1 for f in findings
                if f["audit_dimensions"]["main_sentence_has_required_source_text"] is True
                and f["audit_dimensions"]["speaker_attribution_verdict"] == "correct"
                and f["audit_dimensions"]["target_clarity_verdict"] == "clear_but_corpus_masked"
            ),
        },
        "missing_from_actual_model_input": {
            "category_c_missing_left_authority_from_input": sum(1 for f in findings if f["category"] == "C"),
            "category_c_ids": [f["audit_id"] for f in findings if f["category"] == "C"],
        },
        "missing_text_despite_delivered_selectable_in_turn": {
            "category_b_primary": sum(1 for f in findings if f["category"] == "B"),
            "category_b_ids": [f["audit_id"] for f in findings if f["category"] == "B"],
            "category_b_plus_c_with_selectable_trailing_s3": sum(
                1 for f in findings if bool(f["audit_assessment"]["expected_support_refs_in_turn"])
            ),
            "ids_tested_in_11_supports_scenarios": [
                f["audit_id"] for f in findings if bool(f["audit_assessment"]["expected_support_refs_in_turn"])
            ],
        },
        "speaker_attribution_verdict_counts": {
            v: sum(1 for f in findings if f["audit_dimensions"]["speaker_attribution_verdict"] == v)
            for v in ("correct", "incorrect", "mixed", "chưa xác định")
        },
        "target_clarity_verdict_counts": {
            val: [f["audit_id"] for f in findings if f["audit_dimensions"]["target_clarity_verdict"] == val]
            for val in dict.fromkeys(f["audit_dimensions"]["target_clarity_verdict"] for f in findings)
        },
        "attribution_or_target_issues_note": "Các nhóm speaker sai/mơ hồ và target trộn/mất tầng chồng lấn nhau trên nhiều needs.",
    }


def check_frozen_source_gate_provenance():
    """Compare frozen overlay.tar source_gate.py SHA vs current workspace WITHOUT importing workspace code."""
    with tarfile.open(OVERLAY_TAR_PATH, "r") as tf:
        tar_bytes = tf.extractfile("pipeline_v2/experiments/context_manager_v2/source_gate.py").read()
    ws_path = os.path.join(REPO_ROOT, "pipeline_v2", "experiments", "context_manager_v2", "source_gate.py")
    ws_bytes = open(ws_path, "rb").read()
    tar_sha = hashlib.sha256(tar_bytes).hexdigest()
    ws_sha = hashlib.sha256(ws_bytes).hexdigest()
    return {
        "historical_overlay_source_gate_sha256": tar_sha,
        "workspace_source_gate_sha256": ws_sha,
        "historical_source_gate_matches_workspace": tar_sha == ws_sha,
    }


def main():
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    rows = conn.execute("SELECT seq, record FROM events ORDER BY seq").fetchall()
    conn.close()
    events = [(seq, json.loads(rec)) for seq, rec in rows]
    assert len(events) == 117

    fq = events[0][1]["full_query"]
    raw_bytes = fq["text"].encode("utf-8")
    source_hash = hashlib.sha256(raw_bytes).hexdigest()
    assert source_hash == "3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989"
    assert len(raw_bytes) == 13312

    with open(GEN358_PATH, "r", encoding="utf-8") as f:
        gen358 = json.load(f)
    with open(SOURCE_CONTRACT_PATH, "r", encoding="utf-8") as f:
        source_contract = json.load(f)
    with open(WAVE_PLAN_PATH, "r", encoding="utf-8") as f:
        wave_plan = json.load(f)
    with open(REPLAY_TR_PATH, "r", encoding="utf-8") as f:
        replay_tr = json.load(f)

    wave_need_by_gate = {
        it["source_need_ref"]: it["action"]["args"]["_m6_need"]["source_need_id"]
        for it in wave_plan["items"]
    }
    replay_sa_needs = replay_tr["survey_audit"]["needs"]

    # Map effects
    eff_by_rid = {}
    eff_root = os.path.join(RESTORED_WORK, "effects")
    for dirname in sorted(os.listdir(eff_root)):
        apath = os.path.join(eff_root, dirname, "attempt.json")
        with open(apath, "r", encoding="utf-8") as f:
            att = json.load(f)
        rid = att["controller_request_binding"]["request_id"]
        eff_by_rid[rid] = {"effect_dir": dirname, "attempt_path": apath, "attempt": att}

    # Build turns
    turns = []
    by_rid = {}
    act_to_rid = {}
    for seq, ev in events:
        k = ev["kind"]
        if k == "request_admitted":
            rid = ev["request_id"]
            t = {"turn": len(turns) + 1, "request_id": rid, "seq_admit": seq, "admit": ev}
            turns.append(t)
            by_rid[rid] = t
        elif k == "request_result":
            by_rid[ev["request_id"]]["seq_result"] = seq
            by_rid[ev["request_id"]]["result"] = ev
        elif k == "action_started":
            rid = ev["request_id"]
            by_rid[rid]["seq_act_start"] = seq
            by_rid[rid]["act_start"] = ev
            by_rid[rid]["action_id"] = ev["action_id"]
            act_to_rid[ev["action_id"]] = rid
        elif k == "action_result":
            rid = act_to_rid[ev["action_id"]]
            by_rid[rid]["seq_act_result"] = seq
            by_rid[rid]["act_result"] = ev

    prev_sg = {}
    gate_creation_turn = {}
    all_raw_had_supports = False
    for t in turns:
        rid = t["request_id"]
        eff = eff_by_rid[rid]
        mpath = os.path.join(RESTORED_WORK, "native", "session", "manifests", f"{rid}.json")
        rpath = os.path.join(RESTORED_WORK, "native", "raw_requests", rid, "text.txt")
        ppath = os.path.join(RESTORED_WORK, "native", "raw_requests", rid, "provider_result.json")
        with open(mpath, "r", encoding="utf-8") as f:
            man = json.load(f)
        with open(rpath, "r", encoding="utf-8") as f:
            raw_txt = f.read()
        with open(ppath, "r", encoding="utf-8") as f:
            prov = json.load(f)

        args0 = eff["attempt"]["payload"]["args"][0]
        args1 = eff["attempt"]["payload"]["args"][1]
        instr = t["admit"]["cm_prompt_spec"]["instructions"]
        prefix = instr + "\n\nM4 payload (JSON):\n"
        assert args0.startswith(prefix)
        rendered_payload = json.loads(args0[len(prefix):])
        assert hashlib.sha256(args0.encode("utf-8")).hexdigest() == man["cm_prompt_spec"]["rendered_prompt_sha256"]
        assert args1 == man["schema"]
        assert raw_txt == t["result"]["raw_model_reply"]

        raw_obj = json.loads(raw_txt)
        if raw_obj.get("action") == "assess_source_needs":
            for it in raw_obj["args"]["items"]:
                if it.get("a_supports"):
                    all_raw_had_supports = True

        t["manifest"] = man
        t["manifest_rel"] = os.path.relpath(mpath, REPO_ROOT).replace("\\", "/")
        t["attempt_rel"] = os.path.relpath(eff["attempt_path"], REPO_ROOT).replace("\\", "/")
        t["raw_rel"] = os.path.relpath(rpath, REPO_ROOT).replace("\\", "/")
        t["provider_rel"] = os.path.relpath(ppath, REPO_ROOT).replace("\\", "/")
        t["raw_txt"] = raw_txt
        t["raw_obj"] = raw_obj
        t["provider"] = prov
        t["rendered_payload"] = rendered_payload
        t["rendered_schema"] = args1

        cur_sg = t["act_result"]["cm_context"].get("source_gate", {})
        for k in cur_sg:
            if k not in prev_sg:
                gate_creation_turn[k] = t["turn"]
        prev_sg = cur_sg

    assert not all_raw_had_supports

    # Run all isolated historical host, Layer A/B 11-support, and 5-mechanism checks strictly from frozen archives.
    if OUT_DIR not in sys.path:
        sys.path.insert(0, OUT_DIR)
    import historical_bundle as hb
    import audit_mechanisms as am

    prov_sg = check_frozen_source_gate_provenance()
    _, am_turns = am.load_turn_records()
    with hb.isolated_historical_env() as info:
        runtime_cache = {}
        parity_results = am.probe_all_turn_manifest_parity(info, runtime_cache, am_turns)
        mech_results = am.run_all_mechanisms(info, runtime_cache, raw_bytes, am_turns, source_hash)
        loaded_modules = hb.verify_loaded_modules(info)
        code_binding_ref = dict(info["refs"]["code_binding"])

    supports_by_audit_id = {r["need_id"]: r for r in mech_results["supports_11"]["positive"]}

    final_sg = turns[-1]["act_result"]["cm_context"]["source_gate"]
    approved = sorted(
        [(k, v) for k, v in final_sg.items() if v["status"] == "approved"],
        key=lambda kv: (kv[1]["proposition"]["span_bytes"][0], kv[1]["proposition"]["span_bytes"][1]),
    )
    assert len(approved) == 21
    screened_count = sum(1 for v in final_sg.values() if v["status"] == "screened")
    assert screened_count == 33

    # Reconstruct full ordered query_paragraphs from all manifests + source_gate
    para_spans = {}
    for t in turns:
        for ph, pv in t["manifest"].get("dispatch_m6", {}).get("a_paragraphs", {}).items():
            para_spans[pv["paragraph_handle"]] = pv["paragraph_span_bytes"]
    # Also check survey_browser in T01..T29 for any remaining paragraph handles
    for t in turns:
        for h in t["manifest"].get("handles", {}).values():
            if h.get("kind") == "survey_region" and h.get("paragraph_handle"):
                ph = h["paragraph_handle"]
                sb = h["span_bytes"]
                if ph not in para_spans:
                    para_spans[ph] = list(sb)
                else:
                    para_spans[ph] = [min(para_spans[ph][0], sb[0]), max(para_spans[ph][1], sb[1])]
    ordered_paragraphs = [
        {"handle": ph, "span_bytes": span}
        for ph, span in sorted(para_spans.items(), key=lambda kv: kv[1][0])
    ]

    findings = []
    category_counts = {c: 0 for c in ("A", "B", "C", "D", "E", "F")}

    for gref, row in approved:
        meta = AUDIT_CLASSIFICATION[gref]
        tnum = gate_creation_turn[gref]
        t = turns[tnum - 1]
        man = t["manifest"]
        rp = t["rendered_payload"]
        m6 = rp["m6"]
        aliases = man.get("wire_aliases", {})
        handles = man.get("handles", {})
        choices_map = m6.get("survey_tool_choices", {})
        tools = expand_tool_specs(rp)
        tools_resolved = [resolve_choices(tool, choices_map) for tool in tools]

        # Extract rendered excerpts
        rendered_excerpts = [
            {
                "wire_ref": ex["ref"],
                "canonical_ref": aliases.get(ex["ref"], ex["ref"]),
                "span_bytes": ex["span_bytes"],
                "text": ex["text"],
            }
            for ex in rp.get("excerpts", [])
        ]

        # Extract selectable proposition_refs & a_supports span_refs from BOTH rendered_payload and rendered_schema
        batch_tool = next(x for x in tools_resolved if x["name"] == "assess_source_needs")
        item_props = batch_tool["parameters"]["properties"]["items"]["items"]["properties"]
        prompt_support_refs = list(item_props["a_supports"]["items"]["properties"]["span_ref"]["enum"])
        prompt_prop_refs = list(item_props["proposition_ref"]["enum"])

        dec_batch = next(
            b for b in t["rendered_schema"]["anyOf"] if b["properties"]["action"]["const"] == "assess_source_needs"
        )
        schema_support_refs = sorted(
            {
                ref
                for br in dec_batch["properties"]["args"]["properties"]["items"]["items"]["anyOf"]
                if "a_supports" in br["properties"]
                for ref in br["properties"]["a_supports"]["items"]["properties"]["span_ref"]["enum"]
            }
        )
        assert set(prompt_support_refs) == set(schema_support_refs)

        # Resolve reading/reopen/context tools offered in rendered_payload
        reading_tools = {}
        for tool in tools_resolved:
            tname = tool["name"]
            if tname in ("read_survey_region", "reopen_source_region"):
                rnode = tool["parameters"]["properties"]["region_ref"]
                vals = rnode.get("resolved_enum") or rnode.get("enum") or []
                reading_tools[tname] = [
                    {
                        "wire_ref": v,
                        "canonical_ref": aliases.get(v, v),
                        "paragraph_handle": (handles.get(aliases.get(v, v)) or {}).get("paragraph_handle"),
                        "span_bytes": (handles.get(aliases.get(v, v)) or {}).get("span_bytes"),
                    }
                    for v in vals
                ]
            elif tname == "show_source_need_details":
                snode = tool["parameters"]["properties"]["source_need_ref"]
                vals = snode.get("resolved_enum") or snode.get("enum") or []
                reading_tools[tname] = [
                    {
                        "wire_ref": v,
                        "canonical_gate_ref": aliases.get(v, v),
                    }
                    for v in vals
                ]
        # Check need_more_context availability in rendered schema
        has_need_more_context = any(
            br["properties"]["decision"]["enum"] == ["need_more_context"]
            for br in dec_batch["properties"]["args"]["properties"]["items"]["items"]["anyOf"]
        )

        # Match the exact raw item from raw model reply
        req_args = row["requested_args"]
        raw_items = [
            it
            for it in t["raw_obj"]["args"]["items"]
            if it.get("proposition_ref") == req_args.get("proposition_ref")
            and it.get("paragraph_ref") == req_args.get("paragraph_ref")
        ]
        assert len(raw_items) == 1
        raw_item = raw_items[0]

        # Attach strict isolated historical Layer A + Layer B check if expected_support_refs non-empty
        host_accepts_expected_supports = None
        if meta["expected_support_refs"]:
            sr_rec = supports_by_audit_id[meta["audit_id"]]
            assert sr_rec["layer_a_status"] == "approved" and sr_rec["layer_b_status"] == "approved"
            assert sr_rec["layer_a_spans"] == sr_rec["expected_spans"] == sr_rec["layer_b_spans"]
            host_accepts_expected_supports = {
                "isolated_frozen_runtime": True,
                "historical_source_gate_sha256": prov_sg["historical_overlay_source_gate_sha256"],
                "layer_a_evaluate_bound": {
                    "status": sr_rec["layer_a_status"],
                    "resolved_support_spans": sr_rec["layer_a_spans"],
                    "source_need_ref": sr_rec["source_need_ref"],
                },
                "layer_b_engine_dispatch_persistence": {
                    "status": sr_rec["layer_b_status"],
                    "resolved_support_spans": sr_rec["layer_b_spans"],
                    "embedding_query_budget": sr_rec["layer_b_embedding_query_budget"],
                    "action_status": sr_rec["layer_b_action_status"],
                },
                "resolved_support_texts": [slice_text(raw_bytes, sp) for sp in sr_rec["layer_b_spans"]],
            }

        cat = meta["category"]
        category_counts[cat] += 1
        dims = INDEPENDENT_AUDIT_DIMENSIONS[gref]

        para_span = row["paragraph"]["paragraph_span_bytes"]
        prop_span = row["proposition"]["span_bytes"]
        auth_intro_span = meta["authority_intro_span"]
        closing_span = meta["closing_or_citation_span"]

        finding = {
            "audit_id": meta["audit_id"],
            "category": cat,
            "subcategory": meta["subcategory"],
            "identifiers": {
                "source_need_ref": gref,
                "stable_source_id": row["stable_source_id"],
                "source_need_id_checkpoint358": wave_need_by_gate[gref],
                "replay_need_id": replay_sa_needs[gref].get("need_id"),
                "replay_status": replay_sa_needs[gref].get("status"),
                "turn": tnum,
                "request_id": t["request_id"],
                "action_id": t["action_id"],
                "ledger_seq_range": [t["seq_admit"], t["seq_act_result"]],
            },
            "artifacts": {
                "events_sqlite3": "pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204/restored/work/native/session/events.sqlite3",
                "effect_attempt": t["attempt_rel"],
                "manifest": t["manifest_rel"],
                "raw_reply": t["raw_rel"],
                "provider_result": t["provider_rel"],
                "wave_plan": "pipeline_v2/reviews/cm4_v5_catalog_recovery_20261204/restored/work/waves/f8348e7e908d7c3a0acdaf31ba09a9b98c9988e2e176525cbbafda65cf3bfa8a/plan.json",
                "rendered_prompt_sha256": man["cm_prompt_spec"]["rendered_prompt_sha256"],
                "schema_sha256": man["schema_sha256"],
            },
            "source_a": {
                "case_id": "053591.txt",
                "source_hash": source_hash,
                "total_bytes": len(raw_bytes),
                "paragraph_num": meta["paragraph_num"],
                "paragraph_handle": row["paragraph_handle"],
                "paragraph_span_bytes": para_span,
                "paragraph_text": slice_text(raw_bytes, para_span),
                "main_proposition_span_bytes": prop_span,
                "main_proposition_text": slice_text(raw_bytes, prop_span),
                "authority_intro_span_bytes": auth_intro_span,
                "authority_intro_text": slice_text(raw_bytes, auth_intro_span) if auth_intro_span else None,
                "closing_or_citation_span_bytes": closing_span,
                "closing_or_citation_text": slice_text(raw_bytes, closing_span) if closing_span else None,
            },
            "actual_rendered_input": {
                "input_tokens": man["cm_prompt_spec"]["input_tokens"],
                "survey_read": m6.get("survey_read"),
                "excerpts_delivered": rendered_excerpts,
                "a_paragraphs": m6.get("a_paragraphs"),
                "selectable_proposition_refs": prompt_prop_refs,
                "selectable_a_supports_span_refs": prompt_support_refs,
                "need_more_context_offered": has_need_more_context,
                "reading_and_detail_tools_offered": reading_tools,
            },
            "model_output_and_host_storage": {
                "raw_model_reply_full": t["raw_txt"],
                "raw_model_item": raw_item,
                "restored_requested_args": req_args,
                "host_stored_record": {
                    "status": row["status"],
                    "decision": row["decision"],
                    "attribution": row["attribution"],
                    "reason_code": row["reason_code"],
                    "context_complete": row["context_complete"],
                    "paragraph_complete": row["paragraph_complete"],
                    "sufficient_for_search": row["sufficient_for_search"],
                    "a_supports": row["a_supports"],
                    "retrieval_query": row["retrieval_query"],
                    "visible_span_bytes": row["visible_span_bytes"],
                },
            },
            "audit_assessment": {
                "authority_status": meta["authority_status"],
                "expected_support_spans": meta["expected_support_spans"],
                "expected_support_refs_in_turn": meta["expected_support_refs"],
                "host_accepts_expected_supports_verified": host_accepts_expected_supports,
                "reading_path_needed": meta["reading_path_needed"],
                "reading_path_used_by_model": meta.get("reading_path_used", False),
                "notes": meta["notes"],
            },
            "audit_dimensions": {
                "judgment_basis": "Nhận định của người audit (phân tích ngữ nghĩa/pháp lý thủ công; không phải assertion tự động).",
                **dims,
            },
        }
        findings.append(finding)

    # Compact per-mechanism summary for findings.json (full test traces also captured in validation.json)
    m3 = mech_results["mech3_read_more_paths"]
    output = {
        "audit_version": "cm4-source-authority-audit-v2",
        "audit_date": "2026-12-05",
        "case_id": "053591.txt",
        "source_hash": source_hash,
        "source_bytes": len(raw_bytes),
        "checkpoint": {
            "run_id": gen358["binding"]["run_id"],
            "bundle_sha256": gen358["binding"]["bundle_sha256"],
            "ordinal": gen358["ordinal"],
            "source_head_sha256": source_contract["source_head_sha256"],
            "event_count": len(events),
            "controller_requests": len(turns),
            "approved_needs": len(approved),
            "screened_choices": screened_count,
            "any_a_supports_in_29_raw_replies": all_raw_had_supports,
            "historical_source_gate_sha256": prov_sg["historical_overlay_source_gate_sha256"],
            "workspace_source_gate_sha256": prov_sg["workspace_source_gate_sha256"],
            "historical_source_gate_matches_workspace": prov_sg["historical_source_gate_matches_workspace"],
        },
        "historical_runtime_verification": {
            "isolated_bundle_provenance": {
                "overlay_tar": "cache/cm4-prepared/aaaa19f21739d97f77e3511c-0e894fff2ea9/bundle/overlay.tar",
                "base_bundle_tar": "cache/cm4-modal-bundle-20261129-131326/bundle.tar",
                "bundle_manifest": "cache/cm4-prepared/aaaa19f21739d97f77e3511c-0e894fff2ea9/bundle/manifest.json",
                "zero_workspace_pipeline_v2_imports": True,
                "loaded_pipeline_v2_modules_count": len(loaded_modules),
                "code_binding_entries_verified": len(code_binding_ref),
                "all_29_turn_manifests_bit_exact_match": len(parity_results) == 29 and all(r["all_exact_match"] for r in parity_results),
                "sparse_bm25_corpus_matrices_omitted": True,
                "omission_note": "Offline audit stubs hybrid_search/lexical matrices not used in survey; all 44 code_binding modules, QueryTree, tokenizer, configs, and 053591 files match bundle/manifest.json SHA-256.",
            },
            "supports_11_layer_split": {
                "layer_a_direct_evaluate_bound_passed": len(mech_results["supports_11"]["positive"]),
                "layer_a_negative_rejections_passed": len(mech_results["supports_11"]["negative"]),
                "layer_b_engine_dispatch_persistence_passed": len(mech_results["supports_11"]["positive"]),
                "scope_note": "11 phép thử supports kiểm chứng khả năng xử lý và lưu trữ của host lịch sử cho span hợp lệ đã có trong turn; KHÔNG phải hành vi model thực tế (trong trace gốc, any_a_supports_in_29_raw_replies=false).",
            },
        },
        "mechanisms_verified": {
            "mech1_lead_in_regex": {
                "historical_location": "pipeline_v2/experiments/context_manager_v2/source_boundaries.py:56-74 (overlay.tar)",
                "all_leads_found_in_053591": mech_results["mech1_lead_in"]["all_leads_in_053591"],
                "checks": mech_results["mech1_lead_in"]["checks"],
            },
            "mech2_survey_context_spans_leak": {
                "historical_location": "pipeline_v2/experiments/context_manager_v2/engine.py:2899-2912, 3145-3148, 2612-2614 (overlay.tar)",
                "state_stuck_through_T29": mech_results["mech2_survey_context_leak"]["state_stuck_through_T29"],
                "leaked_query_span_turns_count": mech_results["mech2_survey_context_leak"]["leaked_turns_count"],
                "leaked_query_span_turns": mech_results["mech2_survey_context_leak"]["leaked_turns"],
            },
            "mech3_read_more_paths": {
                "historical_location": "pipeline_v2/experiments/context_manager_v2/engine.py:3031-3059, 3145-3148; source_gate.py:360-366, 462-472 (overlay.tar)",
                "read_survey_region_replaces_window": {
                    "pre_T02_r9": m3["pre_T02_read_survey_region"]["trace"][0]["next_turn_paragraphs"],
                    "pre_T03_r10": m3["pre_T03_read_survey_region"]["trace"][0]["next_turn_paragraphs"],
                    "pre_T05_r14": m3["pre_T05_read_survey_region"]["trace"][0]["next_turn_paragraphs"],
                },
                "reopen_source_region_queues_only": {
                    "pre_T02_r9": m3["pre_T02_reopen_source_region"],
                    "pre_T05_r14": m3["pre_T05_reopen_source_region"],
                },
                "need_more_context_feasibility": {
                    "pre_T02": {k: v for k, v in m3["pre_T02_need_more_context_2steps"].items() if k != "trace"},
                    "pre_T03": {k: v for k, v in m3["pre_T03_need_more_context_2steps"].items() if k != "trace"},
                    "pre_T05": {k: v for k, v in m3["pre_T05_need_more_context_1step"].items() if k != "trace"},
                },
            },
            "mech4_sufficient_for_search_and_completeness": {
                "historical_location": "pipeline_v2/experiments/context_manager_v2/source_gate.py:371-375, 528-552 (overlay.tar)",
                "variants": mech_results["mech4_completeness"],
            },
            "mech5_citation_cues_vs_self_citation": {
                "historical_location": "pipeline_v2/experiments/context_manager_v2/citation_lookup.py:9-99; source_gate.py:484-495 (bundle.tar)",
                "source_053591_checks": mech_results["mech5_citation_cues"]["source_053591_checks"],
                "self_citation_coupling": mech_results["mech5_citation_cues"]["self_citation_coupling"],
            },
        },
        "category_definitions": {
            "A": "Authority/speaker intro đã có trong câu chính, không thiếu support span từ bên ngoài câu (lưu ý: loại A vẫn có thể sai attribution, trộn nhiều authority hoặc tách trích dẫn).",
            "B": "Authority/speaker frame đã được giao và có thể chọn trong turn nhưng model không giữ lại.",
            "C": "Authority chưa được giao trong actual input; ghi rõ có đường đọc thêm khả dụng thực tế hay không và model có dùng không.",
            "D": "Model chọn support nhưng host không lưu đúng.",
            "E": "Giữ đủ text nhưng nhầm quan hệ authority ngoài/trong quotation.",
            "F": "Thiếu artifact nên chưa kết luận được.",
        },
        "summary_counts": {
            **category_counts,
            "total": len(findings),
            "subcategory_breakdown": {
                "A_total": category_counts["A"],
                "B_cited_outer_authority_omitted": sum(
                    1 for f in findings if f["category"] == "B" and f["audit_assessment"]["expected_support_refs_in_turn"] != ["p000018@5559:5859.s1"]
                ),
                "B_speaker_frame_only_omitted_no_named_case": sum(
                    1 for f in findings if f["category"] == "B" and f["audit_assessment"]["expected_support_refs_in_turn"] == ["p000018@5559:5859.s1"]
                ),
                "C_total": category_counts["C"],
            },
        },
        "independent_dimension_summary": compute_independent_dimension_summary(findings),
        "calibrated_scope_notes": {
            "category_D_0": "Chỉ khẳng định trong trace gốc 117 events chưa quan sát trường hợp model gửi a_supports rồi host làm mất (any_a_supports_in_29_raw_replies=false). 11 phép thử bổ sung kiểm tra khả năng xử lý/lưu của host, không phải hành vi model thực tế.",
            "category_E_0": "Đọc là 'chưa xác nhận trường hợp E' trong 21 needs này (chưa thể phân định do a_supports rỗng và retrieval_query bị rút thành 1 ký tự), KHÔNG phải chứng minh không có lỗi nhầm tầng ở review hay nơi khác.",
            "category_F_0": "Chỉ khẳng định đủ artifact cho phạm vi đã kiểm của case 053591 (358/117 events, 29 requests/manifests/replies, code bundle ea28fe3a43c24dc8d0895d52); không đồng nghĩa mọi câu hỏi ngữ nghĩa/đích truy hồi đều đã ngã ngũ.",
            "causal_restraint": "Không khẳng định thiếu authority là nguyên nhân duy nhất hoặc trực tiếp gây lỗi ở bước review về sau nếu chưa có đối chứng thực nghiệm A/B.",
        },
        "findings": findings,
    }

    os.makedirs(OUT_DIR, exist_ok=True)
    out_path = os.path.join(OUT_DIR, "findings.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)
    print("Wrote:", out_path)
    print("Category counts:", json.dumps(output["summary_counts"], indent=2))


if __name__ == "__main__":
    main()
