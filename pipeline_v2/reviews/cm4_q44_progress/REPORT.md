# Q4.4 — Review Progress Detection Prototype

**Offline observer implemented; not ready for production enforcement.** Replay covers all 270 attempts in 10 sessions from the locked Q4.2 audit. With the declared threshold of three, the detector warns after request 41 in the known 024310 BASELINE tail. It misses both CONTEXT tails because their cycling offered cite authority keeps resetting the streak. This is a measured limitation, not an omitted benchmark result. No model action, menu, permission, verdict, runtime, guard, worker or campaign was changed.

## Authorization, inputs and configuration

Implementation continues from `508b26d` on `codex/r32b-runtime-compat`. Instructions were read from `main` at `837980a344c0cda711ebad05d0c17ec3ea5dfac1`: AGENTS, CM4_CURRENT, CM4_POST_PILOT_AUDITS and CM4_Q43_Q44_R34_OFFLINE. Only `pipeline_v2/experiments/cm4_q44_progress/` and this review directory are changed. No merge or new operational campaign was created.

The Q4.2 OUTPUT_LOCK SHA-256 is `da7832dcd8ba171a99d25a3c0a25e6abf7b7419fd17b44edad31b478c66fc002`. All 13 checksum entries and the lock's file digests were checked before replay. TIMELINE has SHA-256 `747bce88fddb28205b66ebd3a524c645534021baeb8d12207ce8f64f0adc9e67`; INTERVALS has `0ff37f05f1b11f8db41b75dac929c73234454a472acc4d8f958a56fa35ae6c23`. The CLI reads this derived audit package; it does not open or initialize the real pilot controller or modify `E:/r3b/p`.

The three Q4.2 tails and the results summarized on main were already known. This is a diagnostic benchmark, not a blind or held-out evaluation. No new Q4.3/R3.4 result was consulted. Concrete case IDs and tail boundaries occur only in post-prediction scoring/reporting, never in detector conditions.

`CONFIG.json` fixes detector and action-only baseline thresholds at 3/3, SHA-256 `cb37342792a0abb9d08d3b8f6bc06d922f2d5511368302df128140bfb30a9777`. These thresholds were saved before the first scoring pass and were not tuned. Correctness fixes followed initial replay: active regrant recognition, first-context reacquisition, unknown-display inventory, session ordering, scope-switch streak reset and independent baseline configuration. Thus the complete final algorithm was **not** frozen before all scoring. Configuration provenance must not be interpreted as prospective validation of the final code. No change was made merely to force the two misses into detections.

## Executable detector and temporal boundary

The public API is `Observation`, `adapt(row)`, `Detector(threshold).update(observation)` and `ActionBaseline(threshold).update(observation)` in `detector.py`. The adapter explicitly selects fields from the current Q4.2 row. It never reads `next_action`, session completion, final verdict, remaining requests, terminal cause or benchmark labels. IDs identify state and provenance; they do not select rules.

An output is available **after attempt t's action outcome, before admission of t+1**. Literal evidence, offered reading choices and cite schema in row t describe the payload before action t. Canonical and grant deltas describe state after action t. The prototype does not attribute payload-t bytes to the effect of action t, and it cannot observe the next fitted payload early. The scorer reads completion labels only after the prediction stream has been produced. Input validation and JSON loading read all input bytes in advance, but no future row participates in an individual decision; this is tested on every prefix.

State is isolated by session, need and candidate case. Session ordinals must increase even when candidate case changes. Switching need/candidate scope clears the departing consecutive streak while preserving historical observations. Each step records the canonical target, source/permission-display coverage, active offered cite authority, observable grant changes, context signatures, unknown-display signatures, canonical progress and reason codes.

The detector resets a read streak for new source/permission-display coverage, a newly observed target/context combination, new or returned active authority, explicit canonical progress, first reacquisition of a previously seen context after absence, or newly observed unproven display metadata. Navigation and other non-read actions reset it. With no exact proof it suppresses a warning. A single navigation or zero-new-byte observation never establishes a loop. After three eligible read observations without those measured changes, it records `REPEATED_READ_WITHOUT_MEASURED_PROGRESS`.

Known finite target rotation can be recognized when source, authority and state stay stable: an unseen target is protected once, but returning indefinitely to already seen target/context combinations does not itself reset the streak. First reacquisition per context is protected. A genuine later comparison of the same context can still warn; there is no semantic necessity oracle. Partial proof retains `UNKNOWN_SEMANTIC_UTILITY` even if the exact-byte subset is repetitive. Q4.2 coverage remains a conservative lower bound; missing proof is not proof that evidence is absent.

The action-only baseline counts consecutive identical action names within each session, independently of target, evidence, rights, navigation scope and semantic purpose. Its threshold is also three.

## Benchmark and misses

Warnings are emitted after the listed request. Delay is first warning within the known segment minus segment start. An alert before a segment is reported separately. Multiple warning rows in one continuous tail are not independent loop events.

| Known Q4.2 segment | Detector: first in segment / delay | Action-only: first in segment / delay | Earlier action-only alerts |
| --- | --- | --- | --- |
| 024310 BASELINE 38–50 | 41 / 3 | 39 / 1 | 23, 24, 25 |
| 024310 CONTEXT 11–17 | missed / N/A | 11 / 0 | 9, 10 |
| 016438 CONTEXT 28–33 | missed / N/A | 28 / 0 | 27 |

The detector's first session warning is 41 for 024310 BASELINE and none for either CONTEXT session. The baseline first warns at session requests 23, 9 and 27 respectively. Segment detection is 1/3 for this detector and 3/3 for action-only on these known, non-independent diagnostic tails; this does not establish superiority of either policy. Detector warning rows cover 10/26 known-tail attempts, while action-only covers 25/26. These counts are not requests that can safely be removed.

In both CONTEXT tails, alternating canonical targets change which query evidence is offered as citable in the current payload. `NEW_CITE_AUTHORITY` therefore resets every step. The current adapter cannot distinguish ephemeral offered-menu authority cycling from an operationally meaningful new grant. Preserving new-authority safety sacrifices recall here. Ignoring all authority changes to improve these two results would risk blocking a valid read and is not justified by this benchmark. Stable-authority rotation is covered by fixture; authority-cycling detection on these real traces is a recorded miss.

For 024310 CONTEXT request 10 and 016438 CONTEXT request 27, Q4.2 records 147 and 106 newly represented bytes under source/permission-display keys, respectively, but zero globally new content after historical delivery is included. The detector protects both; action-only warns on both. These are visibility/authority changes, not proof of newly discovered source information or semantic necessity.

### Completed sessions and surplus-alert review

Both methods produce **zero warning rows across all seven completed sessions, 170 requests**:

| Query case | Variant | Requests | Detector / baseline warning rows |
| --- | --- | ---: | ---: |
| 053591 | BASELINE | 24 | 0 / 0 |
| 053591 | CONTEXT | 27 | 0 / 0 |
| 016438 | BASELINE | 27 | 0 / 0 |
| 038947 | BASELINE | 23 | 0 / 0 |
| 038947 | CONTEXT | 21 | 0 / 0 |
| 028250 | BASELINE | 24 | 0 / 0 |
| 028250 | CONTEXT | 24 | 0 / 0 |

Completion is not gold labeling every internal read as necessary; this result does not estimate specificity on unseen sessions. There are no completed-session alerts to classify as false alarms. `ALERT_REVIEW.json` separately reviews every one of the six baseline warning rows before the known unfinished-session segments, with composite identities:

- BASELINE 024310 request 23 changes target/context combination; request 24 changes offered cite authority and 146 display-key bytes; request 25 reacquires context and changes offered authority. All concern candidate case 073785. Global content novelty is zero, and semantic necessity remains UNKNOWN.
- CONTEXT 024310 requests 9 and 10 change target/context and offered authority; request 10 also changes 147 display-key bytes. Newly observed unproven display metadata is retained as uncertainty.
- CONTEXT 016438 request 27 changes context/authority and 106 display-key bytes.

These six are early alerts insensitive to measured context/authority changes, not automatically six proven false positives. The detector does not warn on them. BENCHMARK contains all ten sessions, first-warning positions, pre-segment alerts and misses; ALERT_REVIEW preserves individual evidence before any false-positive interpretation.

## Cost accounting

The input's 270 new attempts retain 1,086,810 input, 18,224 output and 121,600 cached tokens, USD .103300830 observed charge; the observer adds zero model/provider requests. Historical prefix usage remains separate in the unchanged Q4.2 package. All replayed attempts and historical error/retry accounting remain intact; replay does not reset or execute them.

Costs below are sums of actual existing receipts from the first warning **inside that segment** through its known end. Inclusive counts the warning request; exclusive starts with the following request, because the warning is emitted after the current request has already incurred its cost. End bounds are scorer-only information, not detector input.

| Segment | Detector inclusive / exclusive USD | Baseline inclusive / exclusive USD |
| --- | --- | --- |
| 024310 BASELINE | .002145570 / .001928205 | .002580300 / .002362935 |
| 024310 CONTEXT | N/A: no alert | .001604640 / .001225920 |
| 016438 CONTEXT | N/A: no alert | .001421955 / .000956850 |

No-alert cost fields are null, not zero savings. The denominator is the remaining observed requests of the named segment, not the whole campaign or a counterfactual continuation. The three original tails have 26 requests and USD .006086340 observed charge. No fraction of that amount is established savings. Replacement reads, future outcomes and net costs are UNKNOWN; this observer takes no action to alter them. Deadlines are not attributed to loops.

## CPU, RAM and latency

`METRICS.jsonl` contains 270 step measurements, separate from deterministic predictions. The CLI measures adapter wall time, detector update wall/CPU, baseline update wall and process working set sampled after each step. Validation/file hashing/parsing time is separate (127.0321 ms in this run). File output, subsequent prefix-invariance checks and OS memory sampling are outside detector update timing.

| Measurement, n=270 | Median | p95 nearest rank | Maximum |
| --- | ---: | ---: | ---: |
| Detector update wall | 16.7 microseconds | 24.4 microseconds | 139.7 microseconds |
| Adapter wall | 107.85 microseconds | 174.4 microseconds | 293.6 microseconds |
| Action-only update wall | 1.1 microseconds | 1.7 microseconds | 2.8 microseconds |
| Whole-process working set | 41,994,240 bytes | 42,733,568 bytes | 42,782,720 bytes |

Every per-step Windows process-CPU delta quantized to zero. This is not evidence of zero CPU work. `summarize.py` therefore includes a separate preadapted CPU batch: 100 replays / 27,000 updates, 296,875,000 ns process CPU, about 10,995 ns amortized per update. It includes detector construction per replay, excludes adapter/input/output and is not historical per-request CPU. The host reports GetProcessTimes with nominal 1e-7-second resolution; very short intervals still do not resolve useful CPU deltas.

Working set includes the Python process, all preloaded timeline rows and accumulated outputs; it is not the detector's isolated allocation. Seen contexts/authority grow with history and have no eviction policy. No historical pilot CPU/RAM/wall measurements are invented. RESOURCE_SUMMARY describes sample counts and scopes. These are descriptive local measurements from one host/run; timing, memory and metric-file hashes vary on rerun.

## Reproduction and independent checks

From the runtime worktree, using the existing local virtual environment:

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q44_progress
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q44_progress/test_independent.py
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q44_progress/summarize.py
```

The first command validates locked Q4.2 inputs and regenerates predictions, metrics, benchmark and validation into the Q4.4 review directory. CONFIG must already exist there. `--input <locked-q42-directory>` and `--output <q44-directory-with-CONFIG>` are supported. It refuses output inside the input tree. Use an isolated writable copy of the Q4.4 output directory to preserve the delivered checksums when rerunning measurements. The tests and scorer contain known diagnostic labels; the detector module does not.

Main and tester_advanced independently ran all **19 tests PASS**, including all 270 session prefixes, future-field poison, modified future suffix, alias canonical binding, stable-authority finite target rotation, new target, new grant and revoke/regrant, first lost-context reacquisition, partial/missing proof, canonical/coverage progress, session/need/candidate isolation, chronological ordering and deterministic/nonmutating replay. The CLI additionally checks every global prefix. Tester pure replay matched every PREDICTIONS row and independently recomputed segment costs. INDEPENDENT_REVIEW records exact checked digests and scope. Main's resource and early-alert summaries are post-prediction analyses and never feed detector decisions.

## Proposed integration, not implemented

A later observational integration can tap the immutable admitted-payload and committed action-result boundary, construct the same allowlisted observation, then append a versioned diagnostic after action t without altering t+1 admission. Persist full session/need/candidate/search-query and attempt/native IDs, source hashes/offsets, active rights with grant event identity, effective cite constraints and known/UNKNOWN status. Record detector version/config, warning reasons, state reset events and whether the visible evidence came from before or after the action. No inferred semantic verdict should be committed by the observer.

The first priority is a richer distinction between a durable read/cite grant event and a changing menu projection. It must retain legitimate revoke/regrant protection while exposing repeated already-known menu cycles. This requires new independently defined fixtures and a fresh held-out diagnostic set before choosing another rule; the two observed misses must not become hidden tuning targets. Repeated necessary comparisons, authority changes, missing proof and context eviction need explicit counterexamples. A bounded-state policy also needs separate replay/resume and provenance tests.

Warnings expose `eligible_unread_options` and the current action's expressed missing reason. An alternate-read-option label means only that host metadata offers unread content; it does not prove another source is needed or sufficient. The 024310 BASELINE concern about Teitelbaum is expressed identity uncertainty, while the packet also offers other reading choices. Identity attribution and source-choice need are not mutually exclusive, and no correctness conclusion follows from these labels. When metadata is insufficient, the diagnosis remains UNKNOWN. No number/keyword is used to decide candidate identity.

This prototype is suitable for further measurement, not for suppressing reads, automatically concluding a candidate case, pausing requests or changing guard policy. Integration, new thresholds or a further pilot require a separate decision. No inference, provider, prepare, operational seal, resume, retrieval, rerank or deploy was performed. Case Profile and Advisory remain OFF. Work stops after Q4.4.
