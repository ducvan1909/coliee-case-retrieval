# Q4.2 — Review Loop Audit (offline)

Status: analytical audit of the stopped pilot; no runtime change or operational authorization. Sources: plan on `main` at `1a9cdca`, runtime checkout `a4544ef`, evaluation artifacts at `0d1d5b4`, and read-only `E:/r3b/p`. All outputs belong to this directory. Q4.1/R3.3 results were not read. The supplied request, CM4 status, registry audit, efficiency table and locked completion labels were known before analysis; this is not a blind quality evaluation. `EVALUATION.json` and the erroneous `p4_locked_final.json` are not inputs.

The strongest observation is repeated model-selected reading without a new canonical conclusion in the tails of all three unfinished sessions. This supports investigating the interaction between available reading choices, attribution uncertainty and Review termination. It does not establish that the model forgot, that fitting removed the necessary identity evidence, or that any request can safely be deleted. Proven savings: **none**; the counterfactual is untested.

## Inputs, reconstruction and measurement

`audit.py` uses the Python standard library, raw files, Git blobs and SQLite read-only connections. It does not import or initialize the runtime/controller. `SOURCE_HASHES.json` records source bytes, and the extractor verifies they remain unchanged. Each row in `TIMELINE.jsonl` preserves query case, need, search query, variant, session, attempt, native request and call identities, journal sequence references, action/arguments and paths to prepared payload and receipt. A native request ID or wire alias alone is not a join key. `INTERVALS.jsonl` preserves host refs, UTF-8 byte offsets, source/text hashes and proof status without copying the source text.

The raw Git blob `LOCKED_OUTPUTS.json` has SHA-256 `878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004`. The exact attempt set and session totals reconcile with `REGISTRY_AUDIT.json` and `EFFICIENCY.json` at the evaluation commit.

| New pilot usage | Result |
| --- | ---: |
| Attempts / sessions | 270 / 10 |
| Successful attempts / retries | 270 / 0 |
| Input / output tokens | 1,086,810 / 18,224 |
| Cached input tokens | 121,600 |
| Observed provider charge | USD 0.103300830 |
| HTTP elapsed sum | 1,081,399.027800 ms |
| Completed sessions | 7 |

There are five shared historical prefixes, each counted once across its two variants: **224 requests, 1,373,269 input, 51,675 output tokens, three retries, and 2,588,668.297600 ms transport elapsed**. These are additional historical usage, not part of the 270 new attempts. All 224 historical receipts contain cached-token and charge metadata: **77,568 cached tokens and USD .141677044** (floating-point display rounded). Historical receipt HTTP metadata sums to **2,522,331.509400 ms**, separately from the 2,588,668.297600 ms journal transport field. Both are retained in PREFIXES.json; they must not be relabeled as the same measurement. Any unavailable measurement remains UNKNOWN; a zero placeholder for unknown provider latency is not a measured zero. Prefix plus new request counts total 494 physical requests in the stated scope, not the entire historical production lineage.

HTTP elapsed is receipt transport time. It excludes tokenizer startup, reconstruction, controller/worker overhead and other inter-request work. It is not session wall time, CPU or RAM. Missing request-level CPU/RAM/wall measurements remain UNKNOWN; no estimate is substituted. Errors/retries/unknowns are retained in their own scope rather than treated as savings.

Byte union has two meanings: source-content coverage and coverage under the same subject/authority. Historical delivery can establish prior content without proving current cite authority. Fitted payload visibility is distinct from host state and offered reading choices. An entry describing a span is not delivery of its literal bytes. Overlays, abbreviated previews or displays without a reliable host/source binding are unproven, not absent. Exact-byte totals are lower bounds for literal source coverage, and the mechanical no-new-byte flag is not a semantic progress verdict. See generated field definitions and limitations in `SUMMARY.json`.

## Ten sessions and completed comparisons

| Query case | Variant | Requests | Complete | USD | HTTP ms |
| --- | --- | ---: | --- | ---: | ---: |
| 024310 | BASELINE | 50 | no | .019084890 | 186385.700 |
| 024310 | CONTEXT | 17 | no | .005080980 | 52921.907 |
| 053591 | BASELINE | 24 | yes | .008562990 | 89100.161 |
| 053591 | CONTEXT | 27 | yes | .010230030 | 99741.297 |
| 016438 | BASELINE | 27 | yes | .010507290 | 122070.571 |
| 016438 | CONTEXT | 33 | no | .012146535 | 150407.548 |
| 038947 | BASELINE | 23 | yes | .008711205 | 80246.750 |
| 038947 | CONTEXT | 21 | yes | .008072610 | 89802.516 |
| 028250 | BASELINE | 24 | yes | .010255905 | 104727.519 |
| 028250 | CONTEXT | 24 | yes | .010648395 | 105995.059 |

The three groups completed in both variants are analyzed separately below. Deltas are CONTEXT minus BASELINE. Candidate case sets differ, so these are observed workload comparisons, not a controlled quality-preserving efficiency effect.

| Query case | Request delta | Input-token delta | USD delta | HTTP-ms delta |
| --- | ---: | ---: | ---: | ---: |
| 053591 | +3 | +19544 | +.001667040 | +10641.135 |
| 038947 | -2 | -4521 | -.000638595 | +9555.766 |
| 028250 | 0 | +5566 | +.000392490 | +1267.540 |

Together the paired-complete groups use 71 BASELINE versus 72 CONTEXT requests. In 038947 CONTEXT, nine candidate cases are opened/concluded versus ten in BASELINE; in 028250, eight versus ten. A smaller count or cost is therefore not established savings at matched quality. For 053591, both variants open/conclude ten candidate cases, but CONTEXT includes additional reading and release actions. The seven completed sessions all reach `conclude_search_query`; completion is a workflow observation, not proof of correct citation attribution or COLIEE quality.

Completed counterexamples matter. 053591 CONTEXT finishes with one query-context read, one candidate-case read and two evidence releases; 028250 CONTEXT finishes with two identity checks, one candidate-case read, one query-context read and two releases. 016438 BASELINE finishes with three query-context reads and a release. A universal ban on repeat reading, release or identity checks would obstruct actions present in successful completion paths. Their correctness still requires semantic evaluation outside this audit.

## Unfinished sessions: witnesses and boundaries

Ordinal numbers below are local to the composite session, not global request IDs. Exact IDs, actions, before/after journal references and source interval bindings are in the machine tables and `CAUSE_ASSESSMENT.json`. The first isolated mechanical no-progress flag occurs at ordinal 1 in each of the three unfinished sessions (also in the completed sessions). It can be navigation or a necessary read setup; it must not be called the onset of an avoidable loop. We instead identify conservative sustained tails after intervening display/permission coverage changes have stopped.

**024310 BASELINE — 50 requests.** The final open candidate case is `098353.txt`. Before the stable tail, request 34 releases requested evidence, 35 reads candidate passages, 36 releases evidence, and 37 reads again. Requests 38–50 repeatedly select `read_case_passages`, with the focus on Justice Teitelbaum and leave-to-cross-examine principles. Reasons continue to ask whether the candidate case cites the particular Teitelbaum decision referenced by the query case. Request 36 had already stated that the query context attributes the principles to a third decision, while requesting no final inference here about the correct candidate case. This is an attribution/identity uncertainty witness, not proof that matching text identifies the cited case.

At request 38 the fitted menu still offers `conclude_candidate`, `request_identity_check`, `return_to_candidates` and reading actions. The candidate progress packet distinguishes `decision=not_select` from `conclusion=null`, `conclusion_status=pending`. A provisional decision is not a committed verdict. The feedback explicitly says that a revisit adds no source coverage and that retained context does not identify the cited authority. The model nevertheless selects another broad candidate read. The sustained tail has no new exact source bytes in the checked coverage and no tracked canonical conclusion progress. It contains **13 requests, 66,339 input / 788 output / 57,600 cached tokens, USD .003059745, 41,961.381 HTTP ms**. Request 50 reaches the pinned request cap; it does not prove a worker timeout. No request after the cap was issued in this audit.

**024310 CONTEXT — 17 requests.** The final open candidate case is `044929.txt`. Request 6 opens it; request 7 reads query citation context. Requests 8/9/10 rotate canonical target refs, with request 10 still changing its visible interval union by 147 bytes under the display/permission key, while adding zero globally new content bytes after historical delivery is included. Thus an early repeated action name cannot safely trigger a stop. Requests 11–17 then rotate `target-247bad7e1cd09ce0`, `target-052f4bcfe8f560f0` and `target-b39a9b40b595e2ee` without further new exact bytes. Local passage-session changes continue, but no candidate conclusion or need-level resolution is created.

At request 11 the menu offers concluding, identity-checking, returning and reading. Reading options include both revisits and candidate context marked as new content. Feedback says query context is retained while candidate context is not retained; these host labels must be checked against literal payload, not treated as proof of fitting loss. The conservative tail contains **7 requests, 32,128 input / 156 output / 19,200 cached tokens, USD .001604640, 21,187.703 HTTP ms**. There are only 17 requests against a 50-request cap. The absence of further requests does not establish why execution stopped.

**016438 CONTEXT — 33 requests.** The final open candidate case is `016657.txt`. Request 24 opens it, 25 reads query context, 26 selects the other target, and 27 returns to the first target while changing its visible interval union by 106 bytes under the display/permission key, but adding zero globally new content bytes after historical delivery is included. Requests 28–33 then alternate `target-eab7433f71d6bd39` and `target-d3e8164951ca642b`. This differs from a single unchanged alias: canonical targets and source spans must be followed. The menu still exposes finalization/identity/return and reading choices. At request 28 candidate progress is pending with no committed conclusion, despite a provisional `not_select` decision.

The conservative tail has **6 requests, 33,561 input / 138 output / 24,000 cached tokens, USD .001421955, 20,449.943 HTTP ms**. Only local reading state changes; no new final candidate conclusion follows. BASELINE completes this query case in 27 requests, but this is not a matched counterfactual proving CONTEXT's six additional requests are unnecessary or sufficient to explain its incompleteness. The 33-request stop is below the request cap.

All ten session plans pin a 180-second transport timeout. In the audited controller source, a per-session root exchange deadline is 180 + 10 + 60 = **250 seconds**; a multi-session operation sums corresponding allowances. `Worker deadline exceeded` is a separate mechanism from the request cap and from receipt HTTP latency. The available pilot source does not contain an independently verified worker-exit/deadline log for the two below-cap stops. Their terminal operational cause is **UNKNOWN in this evidence set**, even though repeated reading precedes the stop. Successful registry receipts do not prove that a later worker operation finished, and a long wall delay does not prove a slow provider request.

## Cause assessment, cost and possible improvements

`CAUSE_ASSESSMENT.json` records hypotheses, supporting/counter evidence, confidence, overlapping cost exposure and quality risks. These are analytical labels, not gold. The three conservative tails total **26 requests, USD .006086340 and 83,599.026 HTTP ms**. This is observed charge associated with non-progressing tail behavior, not a demonstrated avoidable charge. A hypothetical intervention that safely removed all these requests has an unproven gross opportunity between zero and that observed charge. Replacement checks, additional context or later decisions could cost more; net savings and quality effect are UNKNOWN. Overlapping causal exposures must not be added together.

| Explanation | Assessment and smallest useful follow-up | Quality risk |
| --- | --- | --- |
| Model forgot previously read information | Not identifiable from action traces. Repetition of already delivered bytes is consistent with forgetting, uncertainty or deliberate comparison. Consider a compact source-bound memory of facts, open identity questions and prior outcomes, preserving refs/offsets and uncertainty. | A lossy or incorrect summary can replace raw evidence and reinforce an attribution error. |
| Context fitting discarded needed evidence | Delivery outside current visibility is measurable; causal loss of the particular evidence needed for a verdict is unproven. Fitted literal bytes, host retention flags and available options must remain separate. Consider retaining paired query/candidate identity anchors and a recoverable raw-evidence index. | More context may crowd out decisive evidence; a retained anchor can identify a quoted case rather than the candidate case itself. |
| Menu/state fails to communicate progress | The stable BASELINE tail repeats a broad read despite success/revisit guidance and available alternatives. CONTEXT tails rotate legal target reads while local state changes. Investigate whether a need–candidate progress summary explains what changed, what remains unknown, and what the selected read can still add. | Hiding a repeated read can block a legitimate comparison, different span, changed grant or newly available attribution. |
| Missing identity/attribution | Strongly supported as an expressed concern in 024310 BASELINE; not established as the sole cause, and not automatically transferable to the two CONTEXT tails. Consider explicit candidate identity versus quoted-authority provenance, with disagreement retained. | Equating shared wording or judge names with case identity can create false selection. |
| Insufficient read/cite permission | Broad absence of read/finalize actions is contradicted by the witness menus. Fine-grained cite authority still depends on schema/ref binding and evidence receipts, not mere action presence. A pending read or `lead_only` clue must not be promoted to cite permission. | Relaxing permission can make unsupported evidence citable; suppressing it can prevent a correct conclusion. |
| Insufficient basis to conclude | Plausible where identity remains unresolved, but repeated local reading does not establish what the model actually knows. Consider an explicit unresolved outcome tied to missing proof and an auditable continuation path. | Forcing finalization can turn uncertainty into a false negative or false positive. |
| Legitimate reread versus no progress | Some repeated action sequences change current display/permission coverage (024310 CONTEXT request 10: 147 bytes; 016438 CONTEXT request 27: 106 bytes), while those bytes were historically delivered already; completed sessions also use reads/releases. Detect content, rights and canonical conclusion changes rather than action-name repetition. | Early stop by action name or no-new-byte alone can cut off valid rights changes, comparison or a final verdict. |

Any Review-ending proposal should first be evaluated offline against the exact canonical need–candidate case progression, including legitimate revisits and authority transitions. A diagnostic can request an explicit explanation or surface the unresolved state; it must not silently commit a citation verdict. No prompt, memory, menu, guard, runtime, worker, campaign, pins, model, chunking or reranker was changed. The earlier proposal to remove 12 actions is not reopened. No new campaign, prepare, resume, inference, retrieval, rerank, provider or deploy call was made. Work stops after Q4.2.

## Reproduction and independent verification

From the runtime worktree, using the existing local virtual environment:

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q42_review_loop_audit/audit.py --pilot E:/r3b/p
```

Read-only verification (does not rewrite audit tables):

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q42_review_loop_audit/verify.py
```

The absolute Python path is the authorized local `.venv/Scripts/python.exe`; it is used because this linked runtime worktree does not own a duplicate virtual environment. The source pilot path can be replaced with a read-only byte-identical copy. Required Git evaluation objects must be available locally. Source files and raw ledgers are not committed.

Final local check: 21 December 2026, UTC. After UTF-8/LF normalization, a final extraction reproduced all six machine-table digests byte-for-byte. Main and tester both ran the read-only verifier successfully (270 attempts, 1,377 source hashes, 1,106 exact intervals). VALIDATION.json stores the result.

Independent tester findings and the final acceptance scope are in `INDEPENDENT_REVIEW.md`. `OUTPUT_LOCK.json` locks this audit independently, before consulting any Q4.1/R3.3 result. `CHECKSUMS.sha256` covers the delivered audit files, excluding itself. Reproduction regenerates machine tables; the narrative and analytical cause assessment remain human-authored and must be reviewed when input bytes change.
