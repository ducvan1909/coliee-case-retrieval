# R3.2b.3b pilot — offline evaluation

Checked 21 December 2026 after all 270 new attempts stopped. This evaluation sends no inference, resumes no session and changes no campaign artifact. Scope is five query case groups, first approved search query only, BASELINE/CONTEXT.

Corrected `LOCKED_OUTPUTS.json` and its SHA-256 were written **before** loading official gold labels. Extraction uses final `cm_context.candidate_conclusions[search_query_id]`, with candidate case IDs and source binding checked directly. It preserves original verdict records, evidence refs, reasons and request IDs. The old `E:/r3b/p4_locked_final.json` contains erroneous alias mapping and is excluded from scoring. In particular 028250 CONTEXT selects **003821.txt and 004608.txt**, not 048607.txt.

## Observed quality

| Query case | BASELINE complete | CONTEXT complete | BASELINE TP/FP/FN | CONTEXT TP/FP/FN |
|---|---|---|---|---|
| 024310.txt | No | No | 0/0/2 | 0/0/2 |
| 053591.txt | Yes | Yes | 0/0/4 | 0/0/4 |
| 016438.txt | Yes | No | 0/0/4 | 0/0/4 |
| 038947.txt | Yes | Yes | 0/0/1 | 0/0/1 |
| 028250.txt | Yes | Yes | 0/0/1 | 0/2/1 |
| Total | 4/5 | 3/5 | 0/0/12 | 0/2/12 |

Observed case-gold coverage and F1 are 0 for both variants. The denominator uses full official labels for these five query cases (12 gold IDs), while this pilot reviews only the first search query; per-search-query gold is unavailable. These figures are not final full-case system recall. BASELINE precision is undefined (no predictions); CONTEXT precision is 0. These scores describe retained outputs, including three unfinished sessions. They are not whole-dataset F1 or evidence of savings from early stopping. Cost per TP and TP-retention rate (zero baseline TP denominator) are undefined. TP retained and FN recovered counts are both zero.

Of twelve official gold IDs, BASELINE has two in its shortlist (both 024310); CONTEXT has three (those two plus 028250/063754). All three available gold decisions are `not_select`; the remaining gold IDs are absent from these shortlists. `EVALUATION.json` separates shortlist misses, concluded Review misses and unreviewed gold, and lists same-candidate verdict changes with full reasons/evidence. Shortlist misses do not isolate retrieval from reranking/shortlist selection. CONTEXT adds 063754 to the 028250 shortlist but Review does not select it. The two selected candidate cases remain official FP: the earlier R31 independent semantic audit explains that 003821/004608 are not duplicates of gold 063754; official ID scoring is retained without normalization or relabeling.

## Delivery and efficiency

Main's `REGISTRY_AUDIT.json` records 270 SUCCESS attempts, zero retry, zero unknown cost and all 810 expected guard proof files present. New receipt totals: 1,086,810 input tokens; 18,224 output tokens; 121,600 cached tokens; USD 0.10330083; HTTP elapsed 1,081,399.0278 ms. Proof presence and transport success do not certify citation semantics or evidence sufficiency. Historical usage is preserved separately by five unique prefix IDs in the locked outputs; it must not be added once per variant. Historical prefix cost is not established by new receipt totals.

024310 BASELINE stopped at 50 requests; 024310 CONTEXT stopped at 17 for repeated reads; 016438 CONTEXT stopped at 33 after worker deadline and repeated reading. These sessions remain ACTIVE in original state and are incomplete. No retries or fresh runs are authorized by this report.

## Reproduction and limitations

Run from repository root using `.venv/Scripts/python.exe -X utf8 -B pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/evaluate.py --pilot E:/r3b/p --labels data/task1_train_files_2026/clean_task1_train_labels_2026.json --output pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221`.

The script checks 10 sessions, 49/45 shortlist pairs, matching runtime/prefix per pair, canonical source binding, complete shortlist coverage for complete sessions, gold arithmetic and source hashes again after scoring. Rerunning validates the previously locked conclusions rather than overwriting them. SQLite is opened with `mode=ro`. This is a stopped-source audit, not a live transactional snapshot utility.

CPU/RAM/wall and repeated-read values in the previous extraction are provisional and have not been independently reconstructed here. Full citation/evidence coverage and semantic adjudication of every changed verdict remain unmeasured. No runtime superiority claim is supported. Do not expand to the other 46 groups.

Semantic caveat source: [R31 independent audit](../cm4_r31_ag_independent_audit_20261219/REPORT_AG_INDEPENDENT_AUDIT.md), section discussing 028250/003821/004608. This report does not independently re-adjudicate that semantic claim.

`SOURCE_VALIDATION.json` adds original MANIFEST/SEALED/PREFLIGHT and source byte hashes without altering the first output lock. Every canonical query/candidate source hash was compared to the actual local source bytes, and checked again after scoring.

## New receipt efficiency per session

| Query case | Variant | Requests | Input | Output | Cached | USD | HTTP seconds |
|---|---|---:|---:|---:|---:|---:|---:|
| 024310.txt | BASELINE | 50 | 251470 | 2664 | 72000 | 0.019084890 | 186.386 |
| 024310.txt | CONTEXT | 17 | 71324 | 500 | 19200 | 0.005080980 | 52.922 |
| 053591.txt | BASELINE | 24 | 79250 | 1679 | 0 | 0.008562990 | 89.100 |
| 053591.txt | CONTEXT | 27 | 98794 | 2032 | 6400 | 0.010230030 | 99.741 |
| 016438.txt | BASELINE | 27 | 96438 | 2099 | 0 | 0.010507290 | 122.071 |
| 016438.txt | CONTEXT | 33 | 144149 | 1696 | 24000 | 0.012146535 | 150.408 |
| 038947.txt | BASELINE | 23 | 76151 | 1923 | 0 | 0.008711205 | 80.247 |
| 038947.txt | CONTEXT | 21 | 71630 | 1731 | 0 | 0.008072610 | 89.803 |
| 028250.txt | BASELINE | 24 | 96019 | 1958 | 0 | 0.010255905 | 104.728 |
| 028250.txt | CONTEXT | 24 | 101585 | 1942 | 0 | 0.010648395 | 105.995 |
