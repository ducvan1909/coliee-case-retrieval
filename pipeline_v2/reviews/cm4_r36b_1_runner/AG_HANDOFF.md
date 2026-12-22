# R3.6b.1 offline handoff

Use the containing full Git commit on codex/r32b-runtime-compat. Base d329af7c91b71fcbec852eb47ca71a9938a5b97d; approved main beb0949c59cf0615b0ea8da6c4aab4179c7c158c. Read REPORT.md, CODE_FREEZE.json and the production README/SCHEMA. Offline bounded validation and independent code/evidence review PASS; ACCEPTANCE.json records exact limits. Historical six workflows remain ACTIVE (6 unresolved fixture conclusions,52 pending rows); supplementary terminal is separate.

This lifecycle is for fresh OS-temp r36b1-* fixtures only. No real campaign prepare, operational seal, inference, retrieval/rerank, deploy or R3.6c is authorized. operational_ready is always false. Review remains original; Case Profile/Advisory OFF; no Q4.3c/Q4.4b integration.

## Public commands

```powershell
$py='E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$root='<fresh-OS-temp>/r36b1-<unique-id>'
& $py -B -m pipeline_v2.experiments.cm4_r36_runner prepare --root $root --assets-root '<original-assets-root>'
& $py -B -m pipeline_v2.experiments.cm4_r36_runner preflight --root $root
& $py -B -m pipeline_v2.experiments.cm4_r36_runner verify --root $root
& $py -B -m pipeline_v2.experiments.cm4_r36_runner seal --root $root
& $py -B -m pipeline_v2.experiments.cm4_r36_runner status --root $root
& $py -B -m pipeline_v2.experiments.cm4_r36_runner execute --root $root --session '<full-approved-session-key>'
& $py -B -m pipeline_v2.experiments.cm4_r36_runner resume --root $root
& $py -B -m pipeline_v2.experiments.cm4_r36_runner stop --root $root
```

Prepare creates immutable inputs and a shared registry; preflight initializes native state without model requests. Seal is fixture-only. Execute permits at most one mock request and checks owner, physical root, sealed inputs/code, full scope and native head. Status reads actual native state. Resume reconciles existing known response/commit proof without HTTP; UNKNOWN is not resent or refunded. STOP blocks dispatch. Code/config/input changes require a fresh group, not editing pins by hand.

## Reproduce tests

```powershell
$out='<new-output-under-cm4_r36b_1_runner-or-OS-temp>'
& $py -B -m unittest pipeline_v2.experiments.cm4_r36_runner.test_lifecycle pipeline_v2.experiments.cm4_r36_runner.test_registry pipeline_v2.experiments.cm4_r36_runner.test_cli pipeline_v2.experiments.cm4_r36_runner.test_continue pipeline_v2.experiments.cm4_r36_runner.test_recovery -v
& $py -B pipeline_v2/reviews/cm4_r36b_1_runner/test_worker_policy.py
& $py -B pipeline_v2/reviews/cm4_r36b_1_runner/independent_safety.py
& $py -B -m pipeline_v2.experiments.cm4_r36_runner.lifecycle_probe --output $out --rounds 3 --reverse
```

Every public command is a separate process in the probe. The local round bound is a test allowance, not a provider budget; it never creates COMPLETE. Reconcile58 unique session/candidate keys against native finals, pending state, valid skip or specific blocker proof. Accepted unresolved does not mean semantic certainty. The two old commands remain controls with new output defaults; writes to locked R3.6b reviews are rejected. Exact old behavior remains reproducible at d329af7.

## Accounting and recovery

Keep each session's inherited native usage and original caps. Deduplicate historical SQ3 inside SQ8 and shared variants once:421requests including3retries,1787459input/45129outputtokens. Do not sum history over fixture groups. New mock usage, failures, unknown costs and reservations are separate; no savings claim follows from stopped work.

INTENT reserves before admission; SENDING precedes HTTP; RECEIVED requires validated binding and usage. Native and registry commits are separate. Recovery verifies frozen request, original prefix/head and recognized suffix; durable after-send response proof may reconcile without a wrapper receipt or another HTTP call. Missing proof stays UNKNOWN. Do not delete/reset its registry or reuse a quarantined root.

Neither old Codex6081/1024 UNKNOWN root nor AG6121/1024 UNKNOWN root is touched; exact paths are in AG_R36B_EVIDENCE_RECEIPT.json. Keep new timeout evidence quarantined too.

Supplementary synthetic fixtures test cite acceptance/rejection and legal unresolved workflow terminal on both pinned runtimes. They are separate from historical58 and are not COLIEE labels. No runtime, guard, cap, permission or old verdict is changed to reach terminal. Close all SQLite handles, gather read-only witnesses before cleanup and retain errors.

AG should verify checksum/full SHA, then independently reproduce public CLI on fresh roots and inspect native SQLite, guard/receipt journals and58 rows rather than summary flags. Future real transport integration, quality evaluation, provider prices and operational readiness require a separate decision. Stop after R3.6b.1.

## CLI failure handling

Native worker outcomes BLOCKED/UNKNOWN/FAIL and reconciliation BLOCKED_UNKNOWN emit JSON with nonzero exit status. A package/precondition exception can instead exit nonzero with stderr and no JSON (observed for execute after timeout quarantine). Treat this as a closed gate, never as permission to retry. Inspect public status and durable registry without resetting it. General structured precondition-error UX is a remaining limitation, not a reason to resend an unknown request.


Final evidence: ACCEPTANCE.json, SESSION_MATRIX.csv, INDEPENDENT_NATIVE_AUDIT.json/.csv (58 rows), native_lifecycle/CONTINUED_MATRIX.json, fault_lifecycle/FAULT_MATRIX.json and FAULT_SUMMARY.json, RESOURCE_SUMMARY.json, TEST_MATRIX.md, ACCOUNTING_RECOVERY_CONTRACT.md, INDEPENDENT_FINAL_REVIEW.md and CHECKSUMS.sha256. Verify raw code pins before dispatch. Do not rerun the one-time continuation harnesses on retained roots. Quarantined fault root: C:/Users/ducva/AppData/Local/Temp/r36b1-fault-a947d5 (UNKNOWN1492/1024).
