# Q4.4b — Review Cycle Detection

Implemented an offline observation-only prototype. On the known diagnostic timeline, Q4.4b warns after requests **39 / 16 / 31**, detecting all three annotated tails, with delays **1 / 5 / 3**. Its 17 warning rows are all **SUSPECTED_CYCLE**, with zero proof-backed historical stasis claims. There are no Q4.4b alerts before those tails or on the seven completed sessions (170 requests). This is not evidence that reads can safely be blocked or that any cost can be saved.

## Scope, immutable inputs and pre-scoring freeze

Base: `a407fd91ea81ec4fa8443c384e0c5946436db359`, branch `codex/r32b-runtime-compat`. Instructions were read from main at `0b75d9ec56c1c03095bc5d20cb738d5cacd2e4bd`: AGENTS, CM4_CURRENT, CM4_Q43_Q44_R34_OFFLINE and CM4_Q43B_Q44B_R35_OFFLINE. Only the two Q4.4b directories are changed. Q4.2/Q4.4 implementations, reports, locks and predictions remain unchanged.

Both input packages were checked before and after review: Q4.2 has 13 checksum entries and output-lock SHA-256 `da7832dcd8ba171a99d25a3c0a25e6abf7b7419fd17b44edad31b478c66fc002`; Q4.4 has 17 entries and lock `5206b4c2720771e2c31e46193847d933013915c48d812b4f1f52beb2d67193a2`. The CLI also validates the old observer code through the anchored Q4.4 lock and verifies Q4.2 hashes before/after replay. All 270 attempts and their original usage remain intact.

Twenty synthetic independent tests and preliminary tester_advanced review passed before the first Q4.4b historical prediction. Two historical tests were deliberately disabled until freeze. CODE_FREEZE.json was created at **2026-12-22T02:10:56.731504Z**, SHA-256 `3acad38888b855b246d8716cdeb166e197ab175661d0a192be93d7b8b3b6e50a`. It records all new module Python files, including adapter, algorithm and CLI/scorer wrapper, plus CONFIG. The CLI refuses scoring if these hashes differ, and checks them again afterward.

Configuration: periods 1–3, two complete repeated blocks. Maximum matching history is six observations per scope. CONFIG SHA-256 is `1e05c02c875d5442a4c38e4346648011f64d885196f0ca3a4536436c55b16194`; detector SHA-256 is `7508c09f2f18fcb42dc091c724d71d077fbe8a4f337808862cdc669911886e0f`. No detector, adapter, CLI or configuration changes were made after historical scoring. A proof-window defect was corrected during synthetic testing, before freeze: current-step proof must not retroactively upgrade earlier UNKNOWN observations. Post-scoring additions are reporting, resource measurement, independent review and output checksums only; CHANGE_LOG records this separation.

The three tails and previous results were known. This is not blind, held-out or general-quality evaluation. No new Q4.3b/R3.5 result was used. Case IDs, gold and tail positions do not select detector rules; known annotations enter only the unchanged Q4.4 scorer after predictions.

## State and evidence model

The public API is `Observation`, `adapt(row)` and `Detector(max_period=3, repetitions=2).update(observation)`. The observer is pure with respect to source files and model behavior: it emits records and updates its own in-memory state only. It never sends, denies or changes a model action.

An alert is available after attempt t's outcome and before t+1. Payload evidence/menu describe the state before action t; canonical progress describes the outcome after action t. The adapter explicitly selects current fields and never reads next_action, terminal cause, remaining steps, final session result or a future verdict. All input JSON is loaded for local benchmarking, but later rows are not used in earlier decisions. All 270 global prefixes and future-mutation tests verify that boundary.

State is isolated by session, need, candidate case and source subjects. Source subject here means source case ID/hash, not an inferred quoted speaker or cited authority. Changing scope/subject breaks a consecutive cycle; sources and candidate identity are never merged merely because text matches. Session ordinals must increase even across scopes. Visible spans are unioned by source case/hash, ignoring wire aliases and menu display roles. Bound targets use case, source hash when uniquely available, and byte span. Unbound or ambiguous targets retain an UNKNOWN marker rather than an invented source identity.

The observer keeps distinct channels:

| Channel | Meaning and behavior |
| --- | --- |
| New source-content bytes | Q4.2 exact-source coverage novelty against validated prior/history delivery; resets the matching window. |
| New display-key coverage | New coverage under Q4.2 display/permission keys; separately recorded and protected even if globally old content. |
| Reappeared evidence | An already observed canonical visible context returns after absence; recorded separately, not automatically useless. |
| Current/returned cite menu | Effective offered cite schema is tracked; a returned enum set is not treated as a new durable grant or automatic progress. |
| Verified durable grant/regrant | Only an explicit verified event with a new event ID resets the window; a duplicate event is not counted repeatedly. Historical adapter supplies UNKNOWN. |
| Source subject/scope | Case/hash or session/need/candidate changes isolate/reset the matching sequence. |
| Canonical conclusion/progress | A committed canonical progress delta resets matching; provisional decisions and action success are not final conclusions. |
| Necessary reacquisition | An explicitly established necessary reacquisition resets matching. Current historical data cannot universally establish necessity, so it is not fabricated. |

Among eligible read observations, the detector looks for two equal consecutive blocks of canonical target/visible state, trying periods 1, 2 and 3. Rotating previously seen menu authority therefore does not conceal repeated target/evidence states. A new content/display event, canonical progress, verified grant, necessary reacquisition, non-read/navigation action or absence of exact proof resets the current matching window. One step alone is insufficient.

`SUSPECTED_CYCLE` means recurrent measured state, not proven uselessness or unchanged rights. `PROVEN_MEASURED_STASIS` additionally requires complete-channel and unchanged-rights proof for **every observation of the entire matched cycle**, with no missing proof. This class is exercised by explicit synthetic fixtures only. It still does not prove semantic usefulness or lack thereof. The real-history adapter never manufactures those proof flags from menus, old delivery or an event name.

## Durable authority: what was and was not verified

Read-only source inspection distinguishes retained evidence selection from durable authority. In the reference source, evidence_packet.replace validates roles against current/catalog/received/allowed evidence; refresh resolves pending reads from delivered coverage. passage_review builds allowed refs using current/catalog and state.delivered. These relationships do not make an enum change a durable regrant event.

Tester inspected one native BASELINE journal through SQLite `mode=ro`, with its file hash unchanged before/after. Its ordinary request/action event inventory does not prove absence of nested grant/revocation authority, and a single journal does not establish the contract of every pinned runtime snapshot. Consequently **historical durable grant status remains UNKNOWN**. No claim is made that a comprehensive revision-specific durable-grant verifier was implemented. This prototype can flag a suspected cycle without claiming rights did not change, and it never uses seen history to grant permission.

## Three-way benchmark

All three methods replay the same 270 attempts/10 sessions. The old Q4.4 detector and action-only baseline are imported unchanged, and their entire predictions match the locked Q4.4 predictions exactly. The action-only threshold remains three equal consecutive action names. Warning position is after the named request; delay is the first in-segment warning minus annotated segment start.

| Known segment | Action-only first / delay | Q4.4 first / delay | Q4.4b first / delay | Q4.4b period |
| --- | --- | --- | --- | ---: |
| 024310 BASELINE 38–50 | 39 / 1 | 41 / 3 | 39 / 1 | 1 |
| 024310 CONTEXT 11–17 | 11 / 0 | missed | 16 / 5 | 3 |
| 016438 CONTEXT 28–33 | 28 / 0 | missed | 31 / 3 | 2 |

| Measurement | Action-only | Q4.4 | Q4.4b |
| --- | ---: | ---: | ---: |
| Known segments alerted / 3 | 3 | 1 | 3 |
| Missed known segments | 0 | 2 | 0 |
| All warning rows / 270 | 31 | 10 | 17 |
| Warning rows within known tails / 26 | 25 | 10 | 17 |
| Rows before annotated segments | 6 | 0 | 0 |
| Rows on completed sessions / 170 | 0 | 0 | 0 |
| Historical proof-backed stasis claims | N/A | N/A | 0 |

The 17 Q4.4b rows are 12 + 2 + 3 repeated alerts in three tails, not 17 independent loops. All are suspicious. Its two-cycle requirement delays the three-target tail until request 16 and the two-target tail until 31. These known diagnostic results do not estimate general sensitivity/specificity or final retrieval/citation quality.

The completed-session denominator includes 053591 BASELINE24/CONTEXT27, 016438 BASELINE27, 038947 BASELINE23/CONTEXT21 and 028250 BASELINE24/CONTEXT24: seven sessions, 170 requests. Zero alerts here does not make every completed-session read semantic negative gold or establish that the observer cannot warn incorrectly elsewhere.

### Coverage counterexamples and early alerts

024310 CONTEXT request 10 has 147 new display-key bytes; 016438 CONTEXT request 27 has 106. Both have zero globally new source bytes after historical delivery is included. Q4.4b records NEW_DISPLAY_COVERAGE and does not warn at either step; Q4.4 also protects them, whereas action-only warns.

All six early action-only alerts are reviewed in ALERT_REVIEW.json with full query case/need/search query/candidate case/variant/session/attempt/native-request keys. BASELINE 024310 requests23–25 are associated with candidate case073785, target/context changes, 146 display-key bytes at24 and reappearance/authority changes. CONTEXT024310 requests9/10 change target/context and offered authority; request10 changes147 display-key bytes. CONTEXT016438 request27 changes106 display-key bytes. These are observable changes and potential comparison work, not automatically six proven false positives. Q4.4b has no additional historical warning to adjudicate outside the known tails.

Fixtures explicitly protect a verified new/regranted event and a necessary reacquisition after evidence leaves context. A generic recurring comparison can still be meaningful; if its necessity has no proof, a suspicious alert remains possible. A longer/nonperiodic cycle, source-subject alternation that clears scope, or unknown/unbound binding may be missed. This is a tradeoff for observable diagnostics, not authority to stop reads.

## Observed costs, not savings

The replay retains original new usage: 1,086,810 input, 18,224 output, 121,600 cached tokens and USD .103300830 across 270 successful pilot attempts; no new provider requests occur. Historical prefixes/retries remain separate in Q4.2. The observer does not replay inference, erase errors or reset accounting.

Costs below sum existing receipts from the first alert **within the named segment** to its known end. Inclusive counts the already-completed warning request; exclusive starts with the following request. End bounds are post-prediction scorer data. Null/N/A means no alert, not zero savings.

| Segment | Action-only inclusive / exclusive USD | Q4.4 inclusive / exclusive USD | Q4.4b inclusive / exclusive USD |
| --- | --- | --- | --- |
| 024310 BASELINE | .002580300 / .002362935 | .002145570 / .001928205 | .002580300 / .002362935 |
| 024310 CONTEXT | .001604640 / .001225920 | N/A | .000405360 / .000204000 |
| 016438 CONTEXT | .001421955 / .000956850 | N/A | .000570225 / .000386625 |

The three original tails contain 26 requests and USD .006086340 observed charge. Q4.4b's 17 warning rows correspond to USD .003555885 inclusive and .002953560 exclusive within those remaining tails. None is established avoidable cost. No action was changed, no quality-preserving counterfactual was executed, and no deadline is attributed to a loop.

## Local CPU, RAM and latency

METRICS.jsonl stores the first frozen historical run's 270 Q4.4b measurements. COMPARISON_METRICS.jsonl adds a post-scoring measurement of 270 updates per method (810 rows) with identical outputs checked against PREDICTIONS. RESOURCE_SUMMARY contains counts, min/median/p95/max, adapter timing and a separate preadapted CPU batch. No reporting output feeds a decision.

| Post-scoring measurement | Action-only | Q4.4 | Q4.4b |
| --- | ---: | ---: | ---: |
| Update median wall | 2.5 us | 15.8 us | 25.3 us |
| Update p95 wall | 2.9 us | 22.8 us | 37.7 us |
| Update maximum wall | 6.5 us | 149.1 us | 55.0 us |
| Adapter median wall | 102.75 us | 106.7 us | 119.85 us |
| Batch CPU / 27,000 updates | 15.625 ms | 218.75 ms | 375.0 ms |
| Approx. batch CPU per update | .58 us | 8.10 us | 13.89 us |

Per-step CPU is mostly zero, with coarse Windows GetProcessTimes accounting (including a 15.625ms quantum in one Q4.4 sample). These values are not proof of zero CPU work and should not be interpreted as precise CPU attribution to microsecond calls. Batch estimates include detector construction each of 100 replays, exclude input/adapter/output, and are descriptive, not high-precision comparative claims.

Whole-process working-set ranges were 43,511,808–44,482,560 bytes during Q4.4b, 45,518,848–46,452,736 during Q4.4, and 47,239,168–47,292,416 during baseline in the sequential reporting process. Inputs, accumulated reporting objects and preceding measurements remain in memory, so these ranges **cannot rank isolated detector RAM**. The cycle/proof matching window is bounded to six observations per scope; subject states and seen menu/context/grant sets have no total-memory eviction policy. Source loading, OS memory sampling, validation, prefix testing and file output are outside update timing. All measurements vary by host/cache/scheduling; historical pilot CPU/RAM/wall remains UNKNOWN.

## Reproduction and independent validation

From the runtime worktree with the existing local virtual environment:

```powershell
# Delivered CONFIG and CODE_FREEZE are already present; do not overwrite the freeze.
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q44b_cycles
$env:Q44B_HISTORICAL='1'
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q44b_cycles/test_independent.py
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q44b_cycles/summarize.py
```

For an initial independent development copy, `--freeze` creates CODE_FREEZE without reading historical rows. The scoring command requires a matching freeze. To preserve delivered checksums and resource samples, rerun into a writable Q4.4b output copy containing CONFIG and CODE_FREEZE using `--output <directory>`; `--input <locked-q42-directory>` is supported. Old Q4.4 comparison files are resolved from this checkout. Timings and metric hashes vary on rerun; deterministic predictions should not.

Main and tester ran all **22/22 final tests PASS**, including 20 synthetic fixtures and two post-freeze historical tests. They cover periods2/3, aliases with the same source span, union segmentation, verified grant/regrant and duplicate event, evidence loss/necessary reacquisition, subjects/scopes, missing/partial/whole-window proof, no future fields, chronology, deterministic/nonmutating replay, all270 prefixes and changed future suffix. The CLI also checks every global prefix, both old prediction streams exactly, and unchanged frozen hashes. Independent cost recomputation matched all methods. INDEPENDENT_REVIEW and TEST_RESULTS preserve acceptance evidence.

## Recommended integration level and limits

Accept as an offline diagnostic/shadow-observer candidate, not an enforcement guard. A later native adapter would need revision-specific durable grant/revocation event proof, source/binding validity and complete-channel attestations at the committed action boundary. Absence of an enum or a top-level journal event must not substitute for such proof. Native receipts, offered rights and delivery remain distinct.

Any later integration must preserve causal cutoff, canonical identity and provenance; never issue a grant from history, suppress a legal read or commit a candidate conclusion from a cycle signal. Explicitly test real revocation/regrant, meaningful repeated comparisons, context eviction and incomplete authority history on held-out data. Establish bounded total state and restart semantics separately. Case IDs and the three known diagnostic boundaries must not become tuning conditions.

No runtime integration, menu/guard/permission modification, controller, inference, campaign prepare/seal, resume, retrieval, rerank or deploy was performed. Case Profile and Advisory remain OFF. No new sibling-task results were read. Work stops after Q4.4b.
