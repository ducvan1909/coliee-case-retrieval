# R3.6b.2 handoff â€” provisional while final evidence runs

Do not treat this provisional handoff as acceptance. Final commit, checksums, benchmark, parity and recovery results are still pending. Read REPORT.md and WORK_CHECKPOINT.json first. Scope ends at R3.6b.2; operational_ready=false throughout.

## Fixed scope

Three independent historical prefixes: 016438 SQ5 at 723, 053591 SQ3 at 385 and 053591 SQ8 at 957, each with BASELINE and CONTEXT. The approved catalog defines the full query case/search query/need/runtime/prefix/variant binding. Six sessions contain 29+29 candidate-session visits; no SQ3 suffix enters SQ8. Historical accounting remains 421 deduplicated requests including 3 retries, input 1,787,459 and output 45,129 tokens.

Historical Review runtimes, guards, source data, policy and model stay fixed. Case Profile and Advisory are OFF. No Targeted Read or Cycle Detector is integrated. This package does not authorize R3.6c, live prepare/seal/resume, inference, retrieval, rerank or deployment.

## Offline public CLI

Use the project Python and a new short direct OS-temp child named r36b1-<unique>. These commands prepare and seal an isolated mock fixture only. Never point them at a pilot, operational, STOP or UNKNOWN root.

```powershell
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner prepare --root <new-fixture-root> --assets-root <read-only-original-checkout>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner preflight --root <fixture-root>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner verify --root <fixture-root>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner seal --root <fixture-root>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner status --root <fixture-root>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner execute --root <fixture-root> --session <full-approved-session-key> --worker warm --command-id <unique-durable-id>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner status-fast --root <fixture-root> --session <full-approved-session-key>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner worker-status --root <fixture-root>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner worker-stop --root <fixture-root>
```

Cold is the default control: omit --worker or pass --worker cold. Each execute permits at most one HTTP mock request. Warm keeps exactly one session's Engine; switching sessions retires it. Command ID replay returns a previously proven result and zero new HTTP calls. It never means retry an uncertain request. Stop after any nonzero/UNKNOWN result, retain the root and inspect durable command/registry/native/receipt evidence. Do not choose another command ID or recreate a registry to bypass uncertainty.

`stop --root <fixture-root>` records canonical STOP. `resume --root <fixture-root>` is explicit no-send reconciliation, intended only for isolated recovery fixtures with known proof. Missing proof remains blocked. Worker retirement is distinct from STOP. An unresolved startup gate is fail-closed; this prototype has no PID-only automatic recovery.

Fast status verifies a ledger snapshot while quiescent; it is not a current source asset check or execute permission. Inspect head, version, freshness and assets_verified_at_utc. Missing/stale proof returns STALE/exit 2. Keep full status as the native control. Refer to experiment README.md, SCHEMA.md and IMPLEMENTATION_CONTRACT.md for exact output and metric scopes.

## Reproducing measurements

FINAL_CODE_FREEZE.json pins repaired code/config bytes. BENCH_CODE_FREEZE.json is retained for the interrupted prior candidate. A benchmark invocation creates a fresh fixture and stops on the first failure; it never retries:

```powershell
& <project-python> -B pipeline_v2/reviews/cm4_r36b_2_runner/benchmark_lifecycle.py --backend <cold-or-warm> --schedule <contiguous-or-alternating> --output <new-review-or-temp-report-directory> --freeze pipeline_v2/reviews/cm4_r36b_2_runner/FINAL_CODE_FREEZE.json --restart-phase
```

Baseline is 18 execute plus three full status calls across six sessions, with initialization and extra fast/restart samples separate. Use the same actions/workload for paired conditions. Report first-use/cache misses and failures. p95 is UNKNOWN for fewer than 20 samples. Check BENCH_ENVIRONMENT.json for run-order and host/background limitations. Historical AG timings are descriptive until machine/workload comparability is proven.

Do not restart an existing queue or overwrite its checkpoint. The benchmark queue and read-only audit queue are one-shot review helpers. Current in-flight roots/process sessions are in WORK_CHECKPOINT.json and their matrices. Source smoke is an archived intermediate revision and must remain read-only.

## Remaining operating limits

Fixture protocol/guard/state parity does not establish COLIEE semantic quality or live performance/cost. Bounded attempts do not imply six COMPLETE sessions: only native search query terminal proof can establish COMPLETE. All 58 rows must distinguish concluded, pending, validly skipped and blocked without inventing verdicts. AG's separately authorized follow-up may continue clean mock sessions to terminal or an evidenced blocker, while preserving historical usage and all errors/retries/unknowns. A separate decision is required before any live operation.


## Privacy repair checkpoint

Use FINAL_CODE_FREEZE.json for fresh fixtures. The earlier benchmark_warm_contiguous root is STOPPED and quarantined; old BENCHMARK_QUEUE/EVIDENCE_QUEUE wrappers have exited and must not be relaunched with final code. CLI_PRIVACY_FIX_REVIEW.md and FINAL_PRIVACY_UNIT_REVIEW.json supersede the earlier unit attestation for current code. The native worker remains byte-identical.

run_final_suite.py is the new one-shot wrapper, with --output <new-report-directory> --freeze <FINAL_CODE_FREEZE.json>. A suite process may inherit a private OS-temp directory outside all immutable input roots (for example a new E:/r36t-<unique>) through TEMP/TMP, leaving the parent/global OS environment unchanged. All four paired conditions must use that same temp base/volume; record it and do not compare old C latency as equivalent. Read the suite's final status and phase matrices before accepting results. A failed/UNKNOWN suite retains children/roots and never retries automatically.


A temp base inside the original checkout/cache is prohibited by the existing immutable-source guard. The earlier final_suite prepare failure has zero native requests/HTTP calls and is retained. Use only a freshly owned base outside original cache/reviews/pilot/runtime/assets roots; validate it with the original guard and inherit TEMP/TMP consistently for the entire paired suite. Never alter that guard or an old seal to make a location pass.


## Active durable trial

Retained measurement output (now BLOCKED, not active): final_suite_v5/FINAL_SUITE.json. Current controller metadata: FINAL_SUITE_LAUNCH_V5.json; process launch proof: FINAL_SUITE_V5_PROCESS_LAUNCH.json. Read live status before starting any helper. Do not launch another suite while this one is active. The standard-library supervisor is independent of a chat/tool interruption; the real test interpreter remains project .venv/Scripts/python.exe.

The host-interrupted final_suite_v2 root has nine COMMITTED requests and was reconciled without sending, with timing UNKNOWN for the interrupted command. It is retained for recovery evidence and must not be replayed as a new benchmark. Trial v3 was explicitly STOPPED at preflight/seal with zero requests; v4 stopped at a bootstrap-only check before any suite directory was created. TRIAL_INDEX.json distinguishes these conditions. Keep all previous mock usage, error/setup observations and missing timing in the final cost accounting.

To cancel active offline work, inspect the suite's exact current root and use its public fixture STOP command with that process's OS-temp base. Preserve the source, code pins and all uncertain outcomes. Do not infer termination from a stale PID or start an alternate command ID to bypass a pending command. After cancellation/reconciliation, verify owned process/lease exit before cleanup. No real run or provider operation is authorized by this handoff.

## Interim performance warning

The independently checked contiguous pair is complete: cold median parent execute 173.43 s, warm 268.93 s (55.07% slower). The 70% reduction goal is NOT_MET for this schedule; retain cold as the control/fallback. Both groups pass 18 action/payload/usage comparisons, but native semantic witnesses and the final recovery suite are pending. Do not use partial benchmark PASS as safety acceptance. CONTIGUOUS_INTERIM_REVIEW.json and CONTIGUOUS_COMPONENT_DIAGNOSTIC.json contain sample counts and metric scope. Warm validation includes expensive memory sealing and full asset verification; no guard or validation frequency was reduced. Final suite v5 is continuing the alternating schedules.

RAM metric scope: legacy peak_working_set_bytes is the process lifetime peak (18 warm baseline samples share six generations; cold uses 18 generations). Legacy retained_working_set_bytes is sampled near the end of _main before server cleanup/GC. Use idle_memory_after_main_gc.current_working_set_bytes for retained RAM after main plus GC: medians are 331,061,248 B cold and 1,545,039,872 B warm, still before cold process exit. Command CPU/wall excludes generation startup, reply persistence and controller. Validation/sealing measurements are observational and do not isolate their share of the entire slowdown.

## B2 blocker before B3

V5 stopped itself at cold alternating execute four. The public result is UNKNOWN, but bound durable reply, receipt and native SQL prove one committed mock call; ACK remains absent and PENDING remains. Read FALSE_UNKNOWN_FORENSIC_CHECKPOINT.json before any recovery decision. Do not rerun the suite, resend the command, change pins on the old root or count the failed delivery as a successful latency sample. The minimal B2 dispatch race correction is being tested separately. Full alternating, semantic parity and recovery acceptance remain incomplete. No B3 optimization or B3 acceptance is claimed. The approved follow-up is main 7464f84324622f53f08f4a68248ea32ab07a205c; AG input checksums are recorded separately.

## Corrected revision validation

The minimal B2 dispatch correction has independent local 63+8 PASS evidence in B2_DISPATCH_CORRECTION_TEST_REVIEW.json. The new code freeze is B2_DISPATCH_CORRECTION_CODE_FREEZE.json; original FINAL_CODE_FREEZE.json is preserved. Do not run corrected code against original sealed roots. The distinct corrected-revision validation output is b2_dispatch_correction_validation/FINAL_SUITE.json; inspect B2_DISPATCH_CORRECTION_VALIDATION_LAUNCH.json live status before launching anything. Its full matched workload is required because code revision changed, while all original timing remains separately reported. There is no B3 authorization gate success yet.

For a separately owned new fixture validation, use project Python with run_final_suite.py --output <new-output-directory> --freeze pipeline_v2/reviews/cm4_r36b_2_runner/B2_DISPATCH_CORRECTION_CODE_FREEZE.json, with process TEMP/TMP set to one fresh short OS-temp parent outside protected sources. Never run this command while the planned/current corrected-revision suite is active. It sends only HTTP mock requests with network denied and stops on failure. It is not a command for continuing old v5.
