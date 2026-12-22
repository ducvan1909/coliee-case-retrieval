# R3.6b offline handoff

Use the full containing Git commit (`git rev-parse HEAD`) on codex/r32b-runtime-compat. Base R3.6a: d46ad3d227a23abd6561cd5b3b7eefcac8c0ed31; approval main f00f0560fbb0fb9c476d4e34b4df89e40a930438. The external AG R3.6a phase2 acceptance is recorded in R36A_ACCEPTANCE_REFERENCE.json. Do not edit or rerun locked R3.6a outputs.

Read REPORT.md, experiments/cm4_r36_runner/README.md and SCHEMA.md before using the CLI. This package provides OS-temp fixture execution only. It is not an operational campaign or deployment certificate. Review stays original, Case Profile and Advisory OFF, no Q4.3c/Q4.4b integration. Stop after R3.6b.

## Commands (local fixture/mock only)

```powershell
$py='E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$out='<new-directory-under-pipeline_v2/reviews/cm4_r36b_runner-or-OS-temp>'
& $py -B -m unittest pipeline_v2.experiments.cm4_r36_runner.test_registry -v
& $py -B pipeline_v2/reviews/cm4_r36b_runner/test_independent.py
& $py -B -m pipeline_v2.experiments.cm4_r36_runner registry-smoke
& $py -B -m pipeline_v2.experiments.cm4_r36_runner.registry_probe --output "$out/REGISTRY_FAULT_MATRIX.json"
& $py -B -m pipeline_v2.experiments.cm4_r36_runner native-fixture --reverse --steps 6 --output $out
& $py -B pipeline_v2/reviews/cm4_r36b_runner/benchmark_registry.py
```

Use fresh output directories; do not overwrite delivered evidence. Native fixture requires the accepted original JSONL/B2/PLAN sources at the assets root and both pinned runtime views ex638/as638, exa25/asa25. It performs no new retrieval or provider call. A fresh short OS-temp root is created; each successful worker closes all per-attempt HTTP sessions and every new SQLite connection is explicitly closed. Default successful group cleanup must report PASS. Failures retain evidence and reservations. --retain is diagnostic only and leaves a root for crash tests; never send/resume that state operationally.

For native crash/reconciliation testing, retain a successful fixture and use its exact request path, registry and session ID:

```powershell
& $py -B -m pipeline_v2.experiments.cm4_r36_runner.crash_probe --request '<owned-OS-temp-root>/<session-index>/request.json' --registry '<owned-OS-temp-root>/registry' --session-id '<full-approved-session-key>' --output "$out/NATIVE_CRASH_MATRIX.json"
```

The probe intentionally hard-exits after a durable received response and after native action commit. Reconciliation must not issue HTTP or duplicate native action events. An INTENT/SENDING/UNKNOWN outcome is never automatically retried or refunded; STOP or a missing registry blocks dispatch. A known receipt may only be reconciled against its own frozen request, guard journal, session binding and recognized native suffix. A second command against an UNKNOWN root is expected to fail closed.

## Accounting and scope contract

Six session keys include query case/search query/need/runtime/prefix/PLAN/source/observation/variant and inherited budget/usage. The same native request ID in two variants is a different coordinated attempt. SQ8 always uses its own original957-event history; no new SQ3 suffix is imported. Historical verdicts remain scoped to their original need.

Inherited deduplicated accounting:421requests including3retries,1787459input/45129outputtokens. SQ3 is nested within SQ8 and variants share original history. This is historical cost, not a new budget allocation. Actual native states retain their own complete inherited usage and caps (cumulative unlimited; payload8500/output1024/retry0). Reservations and receipts survive restart. Failed/unattributed raw receipt usage and UNKNOWN exposure are reported separately; no early-stop savings claim is made. Mock labels and zero synthetic cost are not semantic findings or provider prices.

Bounded native tests exercise workflow and guards on all six scopes; candidate inventory58 is not a claim that58 model decisions have completed. Session COMPLETE requires a native concluded search query with matching head and no pending/next search admission. A bounded fixture may remain ACTIVE. No real campaign prepare, seal, inference, retrieval, rerank, operational resume, deploy or R3.6c is authorized.

## Before any operational proposal

Independent AG should verify the final commit and checksums, rerun fixture negatives, inspect per-request guard/native/registry bindings and cleanup results, and retain all errors/usage. This harness intentionally does not expose a provider transport or operational campaign lifecycle. Real operational integration, quality evaluation and certification require a separate decision; this handoff grants none.

## Interrupted local fixture group

Only a retained clean mock group may use the diagnostic continuation helper:

```powershell
& $py -B -m pipeline_v2.experiments.cm4_r36_runner.continue_fixture --output '<existing-partial-RUNNER_MATRIX-directory>'
```

It requires completed entries with matching frozen worker, approved sessions, exact prefix/head/attempt proof, no unresolved attempt and no STOP. A missing unstarted worker may execute only if its native database does not exist. Unrecorded native state is a blocker, not a reason to replay or reset. This helper cannot continue an operational campaign. Safety checks remain active under Python -O. The delivered six-session fixture group may include verified entries retained across the workspace credit interruption; this is recorded in its continuation artifact.

## Delivered result and version scope

VALIDATION_MATRIX.json is PASS_BOUNDED_OFFLINE_R36B; SESSION_MATRIX.csv lists allsix scopes/variants. Tests91PASS, actual36native actionsPASS, independent SQLite witnessPASS, order-overlapPASS, both crash boundariesPASS, readiness rejectionPASS, timeoutUNKNOWN/no-resendPASS, WindowscleanupPASS. See INDEPENDENT_REVIEW.md.

The positive six-session matrix uses worker4f1e; finalworker481f differs only in the received-recovery body. POSITIVE_PATH_EQUIVALENCE.json and RECOVERY_PATCH.diff preserve that distinction; actual recovery/negative probes use the final worker. A future fresh fixture reproduction on the final containing commit computes its own current frozen worker digest. Do not require delivered old execution digests to equal a different final recovery-only revision or silently rewrite them.

The forward fixture root in NATIVE_TIMEOUT_MATRIX.json remains intentionally quarantined with one UNKNOWN6081input/1024output reservation. Do not remove/reset its registry or resend that request. The successful frozen six-session root was removed after compact witness collection and closed connections, proving Windows cleanup. No operational task follows this handoff.

## Actual native negative probes

After a successful retained fixture and known-receipt crash reconciliation, the internal worker can exercise readiness rejection and an HTTP timeout. Its JSON status is authoritative; public native-fixture/continuation commands stop on failed workers.

```powershell
$worker='pipeline_v2/experiments/cm4_r36_runner/native_worker.py'
$req='<owned-OS-temp-root>/<session-index>/request.json'
$reg='<owned-OS-temp-root>/registry'
$sid='<approved-full-session-key>'
& $py -I -B $worker --request $req --registry $reg --session-id $sid --steps 6 --mock-unready --output "$out/unready-result.json"
# Expect JSON FAIL at the native readiness rejection; known receipts remain COMMITTED.
& $py -I -B $worker --request $req --registry $reg --session-id $sid --steps 1 --fault timeout --output "$out/timeout-result.json"
# Expect JSON UNKNOWN and retained reservation. Stop here; never resend this request.
```

Use new local fixture groups for independent reproduction. Do not invoke these commands on the delivered quarantined error root, any pilot root or a real campaign. The handoff's recorded commands/artifacts are fixture evidence only.
