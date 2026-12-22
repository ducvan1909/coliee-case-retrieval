# R3.6a â€” Native prefix reconstruction and state isolation

Status is recorded in ACCEPTANCE.json. This is an offline diagnostic harness for three approved historical search queries, six logical variants and 58 candidate-case visits. It is not a campaign, operational readiness certificate or authorization to send requests. R3.6b remains blocked until Codex and AG both verify all mandatory conditions on the same full R3.6a commit.

## Inputs and scope

Base `e690cb89f6e4713c6b2e4c69011854371eb02e8f`; plan from main `e0b473a1908541a5b71aa2e955b386725aa32cd8`. AGENTS.md, CM4_CURRENT.md, CM4_Q43C_R351_OFFLINE.md and CM4_R36AB_OFFLINE.md were read from main. Runner reference remains a4544ef. Only experiments/cm4_r36_replay and reviews/cm4_r36a_replay are changed. Review, Targeted Read, Cycle Detector, Case Profile and Advisory are not integrated.

| Query case | SQ | Prefix/admission | Native revision | BASELINE/CONTEXT candidate cases |
| --- | ---: | --- | --- | --- |
| 016438.txt | 5 | 723/724 | a250c887cd636630c6b33bcf67c2e17d1c06d528 | 10/10 |
| 053591.txt | 3 | 385/386 | 638ebda3692a0a97057db63a38004526883d7a71 | 10/10 |
| 053591.txt | 8 | 957/958 | 638ebda3692a0a97057db63a38004526883d7a71 | 9/9 |

Each side has ten ordered hit refs; SQ8 has nine unique candidate cases, yielding 60 hit refs and 58 visits. Full run/query case/search query/need IDs and request IDs are preserved in MATRIX/ENGINE_MATRIX; SQ ordinal is only navigation. No selection uses gold.

The adapter manifest at E:/Git/coliee-case-retrieval/cache/ag_r32a1_20261219/adapter_manifest.json has SHA-256 b4ff09521af9dc5c17a29f3abd3620b1eb7459cb4a8e75f5cff41583e5fb592e. All five original JSONL ledger hashes match capture_inventory. The approved prefix hashes are:

```text
016438 SQ5 9c2bfca1a66c655be33b528136effe17738dcec0df484dc9fcf0b8af912c1ab6
053591 SQ3 32d2cd7cad0cc0b2d228d70d3b3cc3fb8cccfdcceecdb827b8adea796b8fcdf5
053591 SQ8 e7cd20a8193e5cb42309fbadbe8d589cdbd966c03371bffbd8a3bcbd014e523a
```

Original bytes, including line endings, are hashed before admission. SQLite is compared by object using its outer seq column; it is never reserialized to manufacture an original-byte digest. PLAN is checked against original lineage, and executing checkout/asset code pins are checked independently. Source inputs are read-only. Large ledgers, source text, fixture databases and credentials are not committed.

## Evidence layers and their limits

MATRIX.json is the initial source/RunState checkpoint; ACCEPTANCE.json composes the additional Engine and isolation evidence. Initial UNKNOWN flags must not be mistaken for the final aggregate, and a final aggregate must not erase historical errors.

1. **Original prefix/SQLite/lineage.** Three approved byte prefixes, sequential events through admission, original PLAN and full scope bindings are verified. The admission's current need may belong to a previous search; selected search need comes from its source-linked action proof. Later action/observation evidence is used only to verify the locked step under test, never inserted into the reconstructed prefix.
2. **Legacy compatibility.** Existing compat.boundary and state.fork_states explicitly restrict input to before the first search/Review. These later search queries violate that old contract. The matrix records the legacy first-search incompatibility; no old allowlist, implementation or state is changed to force it through. This is separate from the new scoped prefix/native checks. The literal reference FAIL is not a failure of original byte reconstruction. The deepcopy helper is explicitly SIMULATED_DEEPCOPY_ONLY, not proof of native state.fork_states execution.
3. **Versioned native state.** A fresh `-I -B` process imports each scope's pinned runtime from ex638/exa25, with assets from as638/asa25. Native RunState applies the full historical prefix. Engine is constructed through the reference native_factory; its full initial state binding and event stream match independent RunState replay. This is actual Engine reconstruction, not a DTO or simulated memory host.
4. **Observation.** Both variants are synthesized through the unchanged locked B2 pool contract from packet, arm and validated scoring receipt. A legitimate alias receipt for 016438 SQ5 CONTEXT is verified through the existing receipt/signature/alias contract, not rejected or bypassed. Ordered hit refs are compared to B2 and native candidate order is checked. Observation is applied by native.publish through the real source permit and native action-result commit path; no retrieval is performed.
5. **Source Gate/read/cite boundary.** Native checks reject missing gate, expired gate, wrong source hash and wrong action. At this results boundary only open_candidate_passages and show_context_page are offered, with no candidate conclusion/identity action; no candidate cite authority is invented. Preview without admission preserves delivery. A single isolated fixture admission records only its actual admitted excerpts and remains unsent. Complete native prefix equality preserves existing catalog/delivered/receipts; it is not an excerpt-count proof. This certifies only the tested pre-searchâ†’results boundary, not all later Review citation decisions.
6. **Inherited state/recovery.** Exact prefix replay retains source gate, cache and native recovery fields, pending state and prior verdicts. All six initial states are clean. Prior candidate conclusions remain hash-identical after publication. In particular SQ8 retains its own historical SQ3 verdicts (including 038147); the new SQ3 trial is never forwarded to SQ8. Old 033345 conclusions remain scoped to their historical need. Prior verdicts are not used as new-scope verdicts.
7. **Isolation.** Initial native state/context bindings agree between variants. The reverse-order probe is designed to use six fresh independent roots and compares initial state, initial context, post-publication context and candidate order against forward results. It checks previously closed native DB/prefix hashes before/after each sibling run. On successful completion, a separate diagnostic table is written to one closed fixture DB; the other five DBs, all prefixes and original parent ledgers must remain unchanged. Only a complete PASS artifact establishes physical write-isolation proof with the stated comparisons, not a synthetic grant mutation or every-field post-state equivalence.

All network connections are denied by an audit hook before native imports. HTTP is mocked to fail on invocation; reconstruction/publication/preview/admission are expected to make zero HTTP calls. No real controller is opened. Local fixture Engine.prepare is an isolated native admission test, not campaign prepare or permission to infer. Each fixture ends with one unsent in-flight admission. Normal fixtures are temporary; interrupted roots may be retained for read-only diagnostic validation. No fixture request is sent.

## Accounting and existing budgets

| Prefix, counted once per history | Requests | Retries | Charged input | Charged output |
| --- | ---: | ---: | ---: | ---: |
| 016438 SQ5 | 182 | 3 | 785741 | 20975 |
| 053591 SQ3 | 96 | 0 | 459592 | 13058 |
| 053591 SQ8 | 239 | 0 | 1001718 | 24154 |

SQ3 is an original-byte prefix of SQ8 on the same ledger. ACCOUNTING.json proves the checkpoints on the same byte stream and counts only SQ8 for that query case, once across variants. Deduplicated history is **421 physical requests, 3 retries, 1,787,459 input / 45,129 output / 85,632 cached tokens, USD .15991838424 known receipt cost**. This is not the nine-group total, nor 517 requests from adding all three prefixes, nor twice that across variants. Historical tools/provider usage outside these receipt fields are not assigned a new price.

Native usage reports three malformed-response retries in 016438 SQ5. The AG phase-1 report's zero-retry statement conflicts with native state. The malformed physical attempts have received_response=true and are complete, while genuinely unknown outcomes remain unresolved. Retry costs/usage are preserved; max_retries=0 in the current budget does not erase inherited retries. This discrepancy is explicitly handed to AG.

Native cumulative max_requests/max_actions/max_input_tokens/max_total_tokens are present and null, meaning existing unlimited cumulative quotas. Payload cap8500, per-request output1024 and retry cap0 are unchanged. Missing keys would be UNKNOWN, not unlimited. Charged native usage is distinguished from reported totals. There is no new USD ceiling and no estimate of future inference cost. Provider latency remains unknown for historical requests even where an aggregate sum is zero.

Six forward fixtures made six unsent local admissions with input counts1680/1660/1688/1640/1662/1656; no new provider request or charge occurred. Reverse/isolation admissions are separately local fixtures. No early stop or unknown evidence is called savings.

## Negative tests, corrections and resource checkpoints

Independent fixtures cover wrong boundary/hash/serialization, missing/duplicate/reordered/boolean seq, stale need, wrong query case/request/search query, missing selected action/identity, mixed SQ3/SQ8, unknown usage, spent/overrun request budget, unresolved action/request, malformed completed response, output-source overlap, incomplete acceptance proof and missing AG/same-commit gate. Strict preflight adds wrong PLAN/runtime/source pin, missing pins, wrong admission, mixed observation/variant, modified observation bytes and missing packet/receipt/selected-need proof. Preflight is called before the native subprocess in the public orchestrator; it is a validation layer, not native reconstruction by itself.

During development, SQLite seq wrapping, missing usageâ†’zero, request-budget subtraction, malformed physical outcome handling and selected-action binding defects were found and corrected. Per-request max_payload/output caps are not cumulative limits; max_input/max_total use charged usage. The first exploratory Engine probe had an incorrect need taken from admission current context, so it reported FAIL despite a successful native construction/publication. ENGINE_PROBE preserves this as exploratory evidence and is not a target-scope acceptance row.

The first reverse group was interrupted after one verified branch and lost its temporary roots. Its physical isolation proof could not be reused; ISOLATION_INTERRUPTED preserves that incomplete checkpoint. A subsequent group stopped at the 240-second local child timeout on SQ8 BASELINE. Missing comparison values there mean UNKNOWN, not a measured state divergence; ISOLATION_TIMEOUT_240 preserves the failure. A single final fixture-only allowance of600seconds was approved by Main, without changing any runtime/provider budget or retry policy. No repeated automatic retry is implemented. The final isolation status is whatever ISOLATION_MATRIX/ACCEPTANCE actually establish.

Forward native CPU total419.765625s and summed wall491.428356s exclude parent synthesis/validation. RESOURCE_SAMPLE contains OS working-set/CPU samples of live fixture processes, not an all-run memory maximum or isolated incremental allocation. Other telemetry is retained in Engine/isolation rows and the core matrix; missing metrics remain null/UNKNOWN. Fixture verification can load large historical indexes/state and use gigabytes of RAM. Interrupted/timeout work is retained in the report rather than called efficiency gain.

## Reproduction and conditional handoff

See AG_HANDOFF.md and module README for commands. Source/RunState CLI, native Engine probes, reverse/mutation isolation, accounting and acceptance are separate executable modules so a failed layer does not conceal independently verified evidence. Default probe runs fresh six sessions. Fixture-checkpoint resume is diagnostic convenience only; AG acceptance must rerun the final committed harness on fresh roots.

The optional strict preflight was added after initial forward/reverse probe code had been imported; worker Engine semantics and source/runtime remained unchanged. Final AG rerun must use the final orchestrator with its strict checks. The native worker's recorded digest and artifact checksums identify the executed version. No source or historical runtime was patched.

R3.6a must be committed/pushed as its own checkpoint. AG phase-1 source verification exists, but explicitly awaits the new Codex commit for native tests. It is not a same-commit phase-2 acceptance report. Codex will not create R3.6b until all mandatory Codex layers and independent AG layers pass on the same full commit with corresponding inputs. No additional authorization is needed once that condition is actually met; absence of AG evidence is not approval.

No campaign, operational manifest/pins, seal, inference, resume, new retrieval/rerank or deploy is produced. The old runner remains the comparison path. Review remains original; Case Profile and Advisory stay OFF. R3.6c is outside authorization.

## Final checkpoint verification

The 600-second reverse group committed all six native fixture admissions before the host interruption, but only five full worker stdout results survived. Recovery reads all six retained SQLite databases in read-only mode under each pinned runtime and independently compares prefix objects, exact three-event suffix, initial state/context, published context, active search query/need, candidate order and prepared request ID against forward results and the five saved reverse checkpoints. It does not recreate lost native Engine negative-test results or elapsed/CPU metrics. The six forward Engine executions remain the separate native authority proof.

Recovery labels committed-state evidence explicitly. SQLite byte continuity across the host interruption is UNKNOWN because no pre-interruption final DB byte digest survived for every root; this does not substitute for state equality. The subsequent diagnostic-table mutation compares all six current fixture databases, every prefix and both original parent ledgers before/after. The final complete isolation artifact determines whether these recovered-state and physical isolation checks pass. Recovery is a continuation of retained evidence, without rerunning the six native Engine preparations.

Main reran 33 independent fixture tests, 14 strict preflight tests and 9 focused recovery tests successfully (56 total). The final recovery validator also accepted all six saved committed-state records without rerunning Engine. Independent tester reviews final recovery logic separately; its precise outcome and code fingerprints are recorded in INDEPENDENT_REVIEW.md and the output lock. Final AG verification must run fresh final-commit fixtures. CM4_CURRENT.md is unchanged because the explicit write scope permits only the two R3.6a directories; current task status and the conditional gate are recorded here and in AG_HANDOFF.md.

Final acceptance: **CODEX_CHECKS_PASS_AWAITING_AG**. All mandatory scoped Codex layers pass for the three prefixes/six variants. Recovered isolation completed in 216.7747234 seconds of recovery-parent wall time; original lost-worker CPU/time remain UNKNOWN. Source recheck confirms all 14 recorded inputs unchanged. The remaining transition blocker is the absent independent AG native report on the new full R3.6a commit.
