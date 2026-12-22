# R3.6b.1 — Complete Runner Lifecycle Offline

Offline lifecycle implementation and bounded native validation PASS, with explicit limits. The eight fixture CLI commands persist state across processes. All18 primary execute calls succeeded on the final frozen worker; the read-only SQL audit passed six sessions and58 candidate-session rows. **The six historical workflows are not terminal:6 CONCLUDED (scripted unresolved),52 PENDING,0 valid skips,0 blocked rows,0 COMPLETE.**

Base `d329af7c91b71fcbec852eb47ca71a9938a5b97d`, approved main `beb0949c59cf0615b0ea8da6c4aab4179c7c158c`. Executed worker `bc4acc1a04f6f649416c56ff06febc7deb0c224889591ab3ad91b357b00bbaa0`; code/config bytes match CODE_FREEZE.json and the containing commit. Execution was bound by content digest before the evidence commit, not represented as a run started on a later Git SHA.

| Query case | SQ / prefix | Variant | Requests | CONCLUDED | PENDING | Terminal |
|---|---|---|---:|---:|---:|---|
| 016438.txt | SQ5 / 723 | BASELINE | 3 | 1 | 9 | False |
| 016438.txt | SQ5 / 723 | CONTEXT | 3 | 1 | 9 | False |
| 053591.txt | SQ3 / 385 | BASELINE | 3 | 1 | 9 | False |
| 053591.txt | SQ3 / 385 | CONTEXT | 3 | 1 | 9 | False |
| 053591.txt | SQ8 / 957 | BASELINE | 3 | 1 | 8 | False |
| 053591.txt | SQ8 / 957 | CONTEXT | 3 | 1 | 8 | False |

The three-round allowance validates open/conclude/next-candidate transitions; reaching it does not imply a runtime blocker or COMPLETE. The original interrupted30-round driver checkpoint is preserved; CONTINUED_MATRIX.json is authoritative. It continued only after confirming six COMMITTED attempts, no pending request and no surviving driver. No state reset or resend occurred. See native_lifecycle/README.md.

Evidence: SESSION_MATRIX.csv; INDEPENDENT_NATIVE_AUDIT.json/.csv (58 rows); native_lifecycle/CONTINUED_MATRIX.json and per-command outputs; CODE_FREEZE.json; FINAL_REVISION_SIX_PATHS.json; TEST_MATRIX.md; ACCOUNTING_RECOVERY_CONTRACT.md. Prefix raw bytes/SHA, original JSONL objects, historical finals, current native head, receipt/action contents and full-scope candidate proof were checked independently of success flags.

Tests:89 unique PASS (61 current runner,11 policy/snapshot,17 old runner/guard regressions). tester_advanced independently reran the72 current tests, reviewed final production/audit code and checked all18 native outputs plus fault SQLite. Ten public-CLI synthetic safety checks include Windows cleanup of nine small roots. Supplementary cite acceptance/rejection and legal partially_resolved terminal PASS on both a250c88 and638ebda, explicitly separate from historical58.

Fault group:four known-response boundaries PASS, HTTP1->1,2->2,3->3,4->4 on recovery; postcommit native counts unchanged. Final timeout yields4 COMMITTED +1 UNKNOWN, retains1492/1024 reservation, and stays at5 HTTP/attempts after two blocked resumes and rejected execute. Fresh root `r36b1-fault-a947d5` is quarantined. Early pre-send failpoints are tested by unit/synthetic fixtures; no claim of eight actual native fault runs. Independent review is recorded in INDEPENDENT_FINAL_REVIEW.md.

Historical accounting remains421 requests including3 retries,1,787,459 input /45,129 output tokens once across nested/shared prefixes. Primary new mock usage:54,728 input /180 output,18 COMMITTED,0 unknown,0 retry. Fault group is separate:four known receipts14,696 input /40 output plus one UNKNOWN reservation1492/1024. Do not sum inherited history across groups. Receipt prices are UNKNOWN (primary18, fault5), not live zero-cost evidence. No savings claim.

RESOURCE_SUMMARY.json retains21 worker metric samples: startup median103.10s (range70.71–143.15s); total worker CPU median87.84s; total worker wall median139.50s; peak working set max3.68GiB per worker. Startup is included in wall, not additive. Completed command durations remain in matrices; orchestration interruption gaps and unmeasured hard-exit CPU/RSS are not invented. Separate warm small-package verify mean69.27ms is in RESOURCE_OVERHEAD.json; Python allocation is not RSS. No live throughput/latency or billing inference follows.

Remaining limits before operation: six historical workflows not terminal, no semantic quality assessment, synthetic early-fault coverage, fixture-only network-denied transport, serialized coordination rather than operational concurrency certification, and precondition errors that may emit stderr without JSON. operational_ready=false. AG receives the containing full commit for a separate independent verification. Review remains original; Case Profile/Advisory OFF; no Q4.3c/Q4.4b integration, real prepare/seal/inference/retrieval/rerank/deploy or R3.6c.

## Lifecycle and trust boundaries

The eight new public commands operate only on fresh directly-owned OS-temp r36b1-* packages. prepare writes six scope-bound immutable inputs and one shared registry. The marker contains the actual OS principal and physical root. Code pins cover the runner, detached policy, approved descriptor catalog and nine read-only adapter dependencies. Native modules/assets are verified against the original PLAN and the executing runtime HEAD is checked at each invocation. Roots, links, owner, modified input/code/seal and missing registry are rejected before dispatch.

Preflight builds the real native Engine and publishes locked B2 observations without a model request. Its six native database digests are checked before fixture seal. Mutable native progress is not incorrectly compared to the initial digest after execute. Each execute permits at most one mock request. A separate SQLite lease serializes package commands without locking the budget registry while the worker uses it; process death releases the lease. Status reconstructs native state read-only. The shared registry remains the sole authoritative attempt/reservation ledger.

A bug found during independent review placed STOP in the package root while the registry checked registry/STOP. It was corrected and tested before freeze. Status now preserves policy-blocker proof only while candidate, native head, worker and policy revision still match; stale cache cannot turn an UNKNOWN/FAIL into BLOCKED. CLI hard exits are retained as UNKNOWN with unverified execution digest instead of being misreported as a code-revision mismatch. All these changes precede the six native paths.

## Review and reconciliation semantics

Action generation is detached from orchestration. The historical fixture policy uses only offered schema and visible payload. It selects pending candidate cards, moves to unseen pages, uses legal evidence reads and selects unresolved only where native permits it. It does not create read/cite authority, choose a positive semantic verdict to finish, or change any historical conclusion. Exhausted legal scripted reads produce a specific policy blocker before reservation/admission, leaving native state pending rather than inventing an API outcome.

The58 rows use full session key plus candidate case. CONCLUDED requires a new accepted native final on that query/need. PENDING means no such final; BLOCKED requires a reason and head-bound evidence. No valid skip is inferred from missing evidence. Native workflow completion is separate from semantic certainty: accepted unresolved decisions can legally yield partially_resolved terminal, only when every required candidate has a final and conclude_search_query succeeds. The round bound is a local validation allowance; reaching it never creates COMPLETE.

Supplementary synthetic fixtures demonstrate positive cite, rejected unbound positive cite and legal partially_resolved terminal through the original native guard/HTTP path on both runtimes. Their synthetic sources and counter setup are explicitly separate from historical58 and do not establish COLIEE quality. Pinned runtime source files and original guards remain unchanged.

## State, budgets and recovery

Every variant uses a separate native ledger. SQ8 always starts from its own957-event original prefix, including historical SQ3 verdicts; it never imports the new SQ3 trial. Original verdicts remain attached to the old need/search query. Session binding includes original runtime, prefix, PLAN, source, observation, budget and variant, not query_case_id alone. Coincident native request IDs across logical sessions remain separate registry attempts.

Historical reporting counts421 requests including3retries,1787459input/45129outputtokens once across the nested/shared prefixes. Native states retain their own history. This amount is not a new allocation. Existing cumulative quotas remain unlimited; per-request payload8500/output1024/retry0 are preserved. Reservation, known receipt usage and unknown exposure survive restart. Raw invalid receipt usage remains separate and optional cost must be finite/nonnegative to be counted as known.

Resume only reconciles known proof. Durable SENDING response proof may be recovered without another send, then validated into RECEIVED and committed. Missing response stays UNKNOWN. RECEIVED and already-native-committed responses are checked against frozen manifest, original prefix/head, recognized suffix, saved guard/SDK response and session binding. A committed-but-not-marked-terminal window is reconciled without HTTP. INTENT/SENDING with missing proof and UNKNOWN are never retried or refunded. Lifecycle checkpoints store exact prior event count/head instead of copying the full historical ledger per request; the prior registry head must match. Legacy control checkpoints keep their original format.

## Measurements and verification scope

CPU/startup/worker wall/peak working set and public-command wall are retained in raw results. The primary group and fault group overlap in time, so observed wall/startup include concurrency and filesystem-cache effects. The small synthetic RESOURCE_OVERHEAD benchmark is a separate warm small-input sample; Python allocation peak is not process RSS and is not a production throughput comparison. Historical provider latency and absent mock cost/cache telemetry remain UNKNOWN rather than zero.

Public CLI synthetic safety checks, independent policy/native-snapshot tests and unchanged runner/guard regressions are stored separately from actual historical native execution. INDEPENDENT_SAFETY.json includes wrong owner/input/code/seal, lost registry, STOP, operational-root rejection, network deny, two-process exclusion/crash release and Windows cleanup. Supplementary artifacts retain their own executed code digest. Final native and fault matrices determine acceptance; no result is inferred solely from action count or exit status.

Only the allowed production directory and the new review package change. CM4_CURRENT.md is left for Main to update separately because the user's write scope excludes it. Old R3.6b reports, both old UNKNOWN roots and historical runtime/guard code remain untouched. No operational certification, real transport, semantic evaluation or R3.6c follows this handoff.

Five negative audit checks also PASS (AUDIT_NEGATIVE_TESTS.json): wrong group, changed code pins, missing row, stale row head and incorrect conclusion label are rejected without changing native evidence. These are separate from the89 production/regression tests.
