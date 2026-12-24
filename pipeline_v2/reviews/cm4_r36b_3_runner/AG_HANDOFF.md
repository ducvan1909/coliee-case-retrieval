# B3 isolated development handoff

Read VERSION.json, CODE_FREEZE.json, CHECKSUMS.sha256 and TEST_REVIEW.json on the final pushed branch. Parent169a04d and final B2 backport are recorded in B2_SYNC_RECEIPT.json. Five mailbox/recovery files match B2 exactly; do not cherry-pick an earlier B2 helper without its final ACK/hash/accounting corrections.

Local implementation/testing is complete for the single B3 round. 109 combined mock/fixture tests pass; raw Main output is retained. The native worker and historical runtime/guard/model/catalog pins stay unchanged. No native benchmark or inference has run. Use CLI_SCHEMA.md for internal proof and route observation fields.

Before heavy B3 verification, AG must have complete accepted B2 results on its final correction: both schedules, semantic parity and recovery. Check process ownership and automatic queues first; no second owner or concurrent heavy P1.1 workload. BENCHMARK_PLAN.md supplies per-group CLI, new-root/output requirements, restart samples and separate route counters. Earlier B2 timings are reference conditions, not a matched B3 speed claim.

Any unsupported shape may select whole-proof legacy fallback; inspect route rates before attributing performance. A proof mismatch is a blocker, never a reason to drop fields or reseal modified state. Keep all errors, retry/UNKNOWN usage, initialization, misses, memory retention and monitoring overhead in reporting. No metadata-only asset validation or reduced oracle frequency is permitted.

Do not recover an old B2 sealed root by running B3 execute against it. The synchronized standalone mailbox_recovery command is nonadmitting and intended only for AG's explicit bound ACK/cleanup after proof; cross-revision execute continuation remains unsupported. Refer to the separate final B2 cleanup handoff. Preserve old roots, pins and historical CLI samples.

Stop after the one authorized B3 round regardless of eventual speed result. Case Profile OFF, Advisory OFF, operational_ready=false. No production changes, provider/inference, campaign operation or R3.6c is authorized.

Final separate B2 handoff commit: 563de0f42e404d0970d91ab643f23a7fefb1b15c. Its source equals the4964433 source commit synchronized here; only B2 review evidence changed afterward. No B2 reports were cherry-picked or edited in this B3 worktree.
