# R3.6b â€” Scoped multi-prefix experimental runner

**PASS_BOUNDED_OFFLINE_R36B**. Final independent review passes this fixture-only checkpoint. See VALIDATION_MATRIX.json, SESSION_MATRIX.csv and TEST_RESULTS.json. No operational readiness is granted.

Base: d46ad3d227a23abd6561cd5b3b7eefcac8c0ed31. Approval/acceptance plan: main f00f0560fbb0fb9c476d4e34b4df89e40a930438. Read main AGENTS.md, CM4_CURRENT.md and CM4_R36AB_OFFLINE.md. All ten checksums in the external AG R3.6a package match; PHASE2_VERIFICATION verifies this exact base and all three scopes. R3.6a is reused without rerunning or editing its locked artifacts.

Three historical scopes, six logical sessions: 016438 SQ5 prefix723; 053591 SQ3 prefix385; 053591 SQ8 prefix957. Full query case/search query/need/runtime/prefix/PLAN/observation/variant binding is required. The 29 BASELINE and 29 CONTEXT candidate-session visits are scope counts, not semantic Review verdicts or quality results.

Only experiments/cm4_r36_runner and reviews/cm4_r36b_runner may change. Review remains original, Case Profile and Advisory OFF, with no Q4.3c/Q4.4b integration. No operational campaign prepare, seal, inference, resume, new retrieval/rerank, deploy or R3.6c is authorized.

## Architecture and binding

The new module is an OS-temp fixture-only experimental coordinator. The old cm4_r32_multiworker runner and all native runtime/guard modules remain unchanged. approved.json is checked against an embedded byte digest and contains exactly three approved scopes paired by variant. A session key includes the full run/query case/search query/need, variant, runtime commit, original prefix digest/sequence, original PLAN/source/code binding, locked B2 observation, inherited usage and budget. Validation rejects missing, extra, duplicate or altered descriptors. Shared native request IDs across variants are separate attempts; grouping by query_case_id alone is never used.

Each source-backed fixture uses the accepted R3.6a source/preflight constructor, then imports its pinned runtime in an isolated -I process. Full original prefix events, PLAN and source pins, observation identity and ordering, original usage and budget are checked again at this new runner boundary. This is new runner integration testing, not a rerun or rewrite of R3.6a acceptance. SQ8 receives its own957-event historical prefix and cannot import a new SQ3 suffix. Original033345 and038147 conclusions stay in their historical scope. Current actions bind the new query/need through native query state and the prepared dispatch manifest.

One SQLite registry coordinates all six sessions. INTENT and input/output reservation commit before native admission; SENDING commits before the owned HTTP leaf. A known response is validated atomically into RECEIVED; only the native action path followed by durable registry commit produces COMMITTED. A valid provider/model receipt and a successful native action are separate facts. Session COMPLETE requires native query-conclusion proof, matching head, no pending state and no next search admission. Bounded source fixtures normally remain ACTIVE, which is not presented as completion of58 candidate decisions.

## Native Review, fitting, delivery and cite proof

The pinned original native_factory, native publication, input policy, budget installation and delivery/OpenRouter guards are reused without edits. Native reads and fitting produce the actual admitted payload. Preview must not deliver evidence; delivery additions must be canonical admitted excerpts. The owned HTTP mock traverses the original serializer, HTTP boundary, raw response receipt, native reply and action commit. Schema-negative checks reject an ungranted cite ref where citation roles are offered. These are functional permission/attribution checks, not proof that a citation is semantically correct.

The original OpenRouterGuard owns one attempt. Each new attempt therefore receives a fresh durable transport and fresh guard/journal, with model/API/tokenizer/prompt and frozen-request equality checked against the Engine's unchanged input policy. The pristine native write entry point is restored only after both native and registry commits, then that HTTP session is explicitly closed. No guard proof or receipt array is cleared to permit another send. Any error exits the request loop. Recovery creates its own fresh frame and validates stored guard proof; it never creates a POST lease.

Scripted readiness assertions and unresolved citation labels exercise the protocol. They are synthetic fixture responses, not CPU judgments about case law, model predictions or gold. Readiness/citation rejection is retained as a native action outcome. The positive harness requires action_result success/duplicate in addition to receipt commit; a known native rejection produces runner FAIL while preserving known COMMITTED receipt/accounting.

## Accounting and recovery contract

Each native state retains its own full inherited usage. The approved original-byte nesting proof is reused for historical reporting:016438SQ5 plus maximal053591SQ8, once across variants, equals421requests including3retries,1787459input and45129outputtokens. SQ3 is not added again. No historical amount becomes a new allocation. Existing cumulative quotas remain unlimited; payload8500/output1024/retry0 are preserved. The runner introduces no USD ceiling or upstream retry.

Reservations persist before dispatch and are never recreated/refunded after restart. INTENT/SENDING recovery becomes UNKNOWN and blocks all dispatch. Missing registry/identity or changed session mapping fails closed without creating a new database. STOP is checked before reservation, sending and the HTTP leaf. Wrong-session/stale/over-reservation receipts remain unvalidated UNKNOWN with raw incurrence retained separately. Known validated usage survives a subsequent uncertain native commit; raw invalid usage is not added as valid per-session cost.

A known RECEIVED response may reconcile only with its own session/native request/payload binding, original frozen request, exact prior prefix and recognized native admission/result/action suffix. Recovery-specific recovered_without_post metadata is verified separately while preserving the original incurred receipt. After-native-commit recovery verifies the committed native result/action instead of appending it again. Actual crash tests must confirm unchanged HTTP count and exact event deltas; registry flags alone are insufficient evidence.

## Windows lifecycle and errors

Every new SQLite connection is explicitly closed in finally/contextmanager code; SQLite transaction context alone is not treated as close. Native worker sessions close explicitly, source/runtime components remain under the original factory ExitStack, and cleanup runs only after child exit. Roots are short fresh OS-temp directories. Successful cleanup is measured on Windows; exceptions, timeouts, UNKNOWN and intentional crash evidence retain their root and registry. The frozen R3.6a cleanup artifact is not edited.

Development exposed three distinct integration issues: snapshot views held across native admission; trying to reuse a one-attempt guard for multiple requests; and confusing committed model receipt with successful native action. The last issue was found by reading native SQLite action_result records: ready=False responses were rejected even though their model receipts committed. These explorations are excluded from positive acceptance. Their HTTP counts, known mock response usage and CPU/wall metrics are retained, including unresolved reservations. No stopped or failed work is counted as savings.

## Verification scope and remaining operational limits

Fast tests cover full binding, same query case with distinct search queries, duplicate/concurrent attempts, stale/unknown/wrong receipts, budget reservations, missing registry, STOP, restart, native action rejection and explicit cleanup. The all-six normal/reverse coordinator comparison checks normalized sessions, heads, attempts, reservations and accounting. Old runner/guard regression is executed separately. Source-backed native evidence and actual crash results are listed in the final validation matrix; synthetic fault counts are never described as native coverage.

One complete six-native reverse run, an overlapping fresh forward scope and two native crash boundaries were verified. All-six native execution in both orders and all58 semantic candidate decisions are not established. This combines new coordinator order testing with accepted R3.6a prefix isolation. Native work is bounded fixture work, not an operational request budget.

CPU, working-set peak, startup and registry-only timing samples are retained with measurement scope. The registry microbenchmark is a single local sample, possibly concurrent with native fixtures; its Python allocation peak is not process RSS. These figures do not establish production throughput, incremental provider cost, quality or savings.

Before any real operation, a separate approved integration must bind a real campaign and global physical registry identity, accept the final runner code and source pins, verify guard/recovery behavior under operational failures and define supervision. This CLI intentionally has no operational provider/campaign lifecycle. No operational readiness, R3.6c, prepare, seal, inference, new retrieval/rerank, resume or deploy is granted.

CM4_CURRENT.md is unchanged because the user permits writes only in the two new R3.6b directories. This report and AG_HANDOFF.md carry the local checkpoint status for Main to update separately.

## Interruption and final-code continuation

A workspace credit interruption stopped orchestration after three completed native sessions (18COMMITTED attempts). The next fixture had only immutable input files and no native database or admitted attempt. Those three completed results are retained. A new fixture-only helper verifies their worker digest, exact descriptors, prefix digests, native ledger heads and registry attempt proof before executing only the absent native sessions. It rejects STOP, UNKNOWN, unrecorded native state and lost/changed registry. New explicit checks are tested with Python -O, so optimized mode cannot remove the gates. The running continuation initially loaded the earlier assert implementation under normal -B (assertions enabled); final pure validation rechecks its proof. Initial continuation-validation timing was not captured by that invocation and remains UNKNOWN; final instrumentation is available for future local reproductions. Group active-wall aggregation excludes the user/credit pause and must not be described as end-to-end elapsed time including that interruption.

## Measured native checkpoint

Six source-backed variants passed, with36 mock HTTP requests,36 successful native action results and zero provider/retrieval requests. Independent SQLite witness verifies each original prefix object, scoped request/result/action chain, usage, distinct database file and unchanged historical conclusions. Final-helper attempt mapping also passes. Allsix begin with the approved budget/history; all remain ACTIVE under this bounded protocol exercise. Candidate inventory58 is not58 completed decisions.

| Query case / search query | Variant | Mock requests | Source action/conclusion coverage | Worker wall s | Worker CPU s | Peak working set GiB |
|---|---|---:|---|---:|---:|---:|
| 053591.txt / SQ8 | CONTEXT | 6 | Read/navigation; cite/conclusion not offered in exercised steps | 310.386 | 268.141 | 4.678 |
| 053591.txt / SQ8 | BASELINE | 6 | Read/navigation; cite/conclusion not offered in exercised steps | 311.009 | 267.078 | 4.674 |
| 053591.txt / SQ3 | CONTEXT | 6 | Read/navigation; cite/conclusion not offered in exercised steps | 142.683 | 99.266 | 1.838 |
| 053591.txt / SQ3 | BASELINE | 6 | Read/navigation; cite/conclusion not offered in exercised steps | 142.548 | 104.859 | 1.836 |
| 016438.txt / SQ5 | CONTEXT | 6 | Read, identity preparation and unresolved candidate conclusion | 198.61 | 160.531 | 2.799 |
| 016438.txt / SQ5 | BASELINE | 6 | Read, identity preparation and unresolved candidate conclusion | 198.392 | 161.188 | 2.798 |

The36-request cohort preserves inherited deduplicated421requests/3retries/1787459input/45129output. New mock totals are {'input_tokens': {'known_subtotal': 149022, 'unknown_receipts': 0}, 'output_tokens': {'known_subtotal': 360, 'unknown_receipts': 0}, 'cost_usd': {'known_subtotal': 0, 'unknown_receipts': 36}}. Newcost scalars may remain UNKNOWN because cost_usd is absent from the wrapper, while zero synthetic API cost remains in raw metadata; this is not a provider price estimate. Historical receipt cost/cached tokens remain in the accepted R3.6a inputs, not a new allocation.

The maximum observed process peak is 4.678GiB. Worker CPU/wall excludes or separately records parent synthesis, input checks and interrupted checkpoint validation; active-group wall excludes the credit pause. Registry-only microbenchmark startup 0.0343s is a separate small sample, not an incremental overhead comparison against the old native runner. No production throughput or memory-concurrency claim is made.

Successful native root cleanup on Windows PASS: allsix databases and their fixture directory were removed after read-only witness and final attempt validation, without PermissionError. Error/UNKNOWN fixture roots remain retained. See WINDOWS_CLEANUP.json.

## Recovery-only code correction

The complete normal-path matrix and fresh overlap ran worker4f1e9f3f81279c29a5968bef2f08fe553c1398114d2b0c4a31afbf6284ac818d. Actual after_receipt crash exposed SDK receipt projection omissions. Final worker481f0555273e19d121c6e7588574b570805f7641fb87e30a1207b445c0259991 changes only the received-recovery body. POSITIVE_PATH_EQUIVALENCE.json proves identical remaining AST; RECOVERY_PATCH.diff records the precise correction. The six positive paths are retained rather than rerun.

Pinned SDK recover_reply reconstructs telemetry but omits originalstatus/error_code/retry_index/transport_fingerprint/output_token_cap. The new helper permits only these known omissions after proving successful originalstatus, no error/retry, outputcap against admission and saved API body, transport fingerprint against savedattempt/currentAPI, exact typed action/usage and every common telemetry field. It does not discard arbitrary differences or mutate the incurred original receipt. Twelve focused tests cover positive immutability and invalid omission/addition/cap/fingerprint/retry/status/error/commontelemetry/reply/marker.

Actual known-response reconciliation was retested on the existing RECEIVED attempt, with no new HTTP. Both crash boundaries nowPASS: after_receipt has HTTP7→7 with one native result/action commit; after_native_commit has HTTP8→8 and no extra native events. The earlier failed reconciliation and its CPU/time are retained in NATIVE_CRASH_BEFORE_RECOVERY_FIX.json. There is no automatic resend or budget reset.

## Final negative results and handoff

Order overlap PASS compares fresh016BASELINE first against the same scope last in the reverse registry, including initial context and normalized actions/tokens/delivery/menu/cite checks. Timestamps, paths, transport timing and raw event hashes are excluded explicitly.

Native unready rejection PASS: HTTP8→10, followed by no further dispatch after native evidence-ready rejection; both known responses remain COMMITTED and usage is retained. Actual HTTP timeout PASS: HTTP10→11 and stays11 after both subsequent dispatch paths reject. One UNKNOWN reservation retains6081input/1024output exposure. Forward-root known mock usage is42422input/100output with one unknown receipt; it is never reported as zero usage or savings. The forward error root remains preserved.

Final tests:91PASS (74new,17unchanged old-runner regressions), plus24 synthetic registry fault scenarios and the separate actual native proofs. Independent review reports no remaining confirmedP1 within this bounded scope. All14 input hashes and the locked R3.6a outputs remain unchanged. Only the two new R3.6b directories are delivered. Commit/push and containing full SHA are handed off separately; stop after R3.6b.
