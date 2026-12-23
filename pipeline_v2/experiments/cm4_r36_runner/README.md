# R3.6b offline experimental runner

This executable runs fixture HTTP responses through the pinned native Review implementation. It is restricted to the six source-bound logical sessions in `approved.json`. The registry is created only in OS temp. No operational campaign command is provided. Case Profile and Advisory remain OFF; Targeted Read and Cycle Detector are not integrated.

From the repository root with the project Python environment:

```powershell
.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.cm4_r36_runner.test_registry pipeline_v2.experiments.cm4_r36_runner.test_cli -v
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_runner registry-smoke
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_runner native-fixture --assets-root <original-assets-root> --output <new-report-directory> --steps 6 --retain
```

`registry-smoke` tests coordination with synthetic receipts and cannot establish native Review correctness. `native-fixture` reconstructs each original historical prefix independently using the audited R3.6a fixture helper, then starts an isolated native worker with a shared registry. The native worker intercepts actual HTTP dispatch with a fixture adapter; external network is denied. The local step bound is not a provider budget change.

The fixture covers bounded native actions, not 58 completed semantic decisions. The candidate case inventory has 58 visits. A session can remain ACTIVE when the fixture stops; no query conclusion is invented. Protocol, source binding and guards do not prove COLIEE semantic quality.

Every dispatch requires an INTENT reservation followed by SENDING. A known, correctly bound response becomes RECEIVED before native commit is reconciled; only a native head commits it. Crashes in INTENT/SENDING become UNKNOWN and block every subsequent dispatch. A durable RECEIVED response can be reconciled without another HTTP request. STOP prevents new dispatch. Registry loss, stale scope/head, duplicate native request IDs and wrong receipts fail closed. A new registry cannot replace an existing root.

The historical accounting deduplicates variants and the nested SQ3 prefix within SQ8: 421 physical requests including 3 retries, 1,787,459 input tokens and 45,129 output tokens. Each logical session also retains its own historical totals. New mock usage is separate. Invalid raw receipts and outstanding reservations remain visible and are not treated as validated attributable usage, savings or actual provider charges.

Failure evidence stays in the reported OS-temp fixture root. Use `--retain` to preserve successful fixtures too. Cleanup occurs only after workers exit and all registry connections close. Source ledgers and locked R3.6a reports are read only. Never use this CLI to prepare, seal, resume or execute a real campaign.

Reports must stay in OS temp or `pipeline_v2/reviews/cm4_r36b_1_runner/`. `--smoke-only` runs just the first approved session as a diagnostic and explicitly cannot establish six-session PASS.

For an already checked, retained native fixture, the crash probe performs one real mock HTTP attempt at each durable-receipt/native-commit failpoint, then reconciles without sending again:

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_runner.crash_probe --request <retained-temp-session/request.json> --registry <retained-temp-registry> --session-id <approved-session-id> --output pipeline_v2/reviews/cm4_r36b_1_runner/CRASH_MATRIX.json
```

The crash probe stops on the first mismatch, preserves the registry and fixture, and checks that reconciliation adds no duplicate native result/action or HTTP mock call. It is an offline recovery test, not an operational resume command.

CLI failures, UNKNOWN outcomes, incomplete six-session runs and cleanup failures return a nonzero exit code. A successful `--smoke-only` diagnostic can return zero while `six_fixture_workers_pass` remains false.


Clean host-interruption continuation (offline fixtures only):

```powershell
& $py -B -m pipeline_v2.experiments.cm4_r36_runner.continue_fixture --output <retained-reverse-fixture-report-directory>
```

This narrowly accepts an incomplete reverse-order group whose completed sessions have exact prefix/native-head/attempt/receipt/reservation proofs and whose remaining session directories have no native state. The same registry and frozen worker are retained; completed sessions are never rerun. Any STOP, UNKNOWN, missing attempt, differing worker, or unrecorded native state blocks continuation. This is not an operational resume command. Validation CPU/wall measurements are separate from the continued worker time; interrupted executions of earlier diagnostic helper versions may lack validation timing and must report UNKNOWN.

Additional fast negative tests: `python -B -O -m unittest pipeline_v2.experiments.cm4_r36_runner.test_continue -v` verifies gates remain active with Python assertions disabled.

## R3.6b.1 persistent lifecycle

The new commands are `prepare`, `preflight`, `verify`, `seal`, `status`, `execute --session <full-session-key>`, `stop`, and reconciliation-only `resume`, all with `--root <new-OS-temp/r36b1-name>`. Legacy registry-smoke/native-fixture remain controls. The new fixture package has a physical-root/Windows-SID marker, exact approved descriptors, immutable code/input hashes and one shared registry. Preflight initializes all six native ledgers without admission. Fixture seal binds manifest and preflight hashes, including six native initial database snapshots. It never grants operational readiness.

Each execute starts at most one native HTTP mock request. Policy choice is separate from coordination. A package-wide SQLite exclusive lease serializes process entry; the registry additionally enforces durable attempt ownership. STOP/UNKNOWN/terminal/missing registry block execute. Resume reconciles only durable received responses or an already committed native terminal state; it never sends. Status reads current native state through the worker status mode and reports each candidate case independently. Step limits do not produce COMPLETE. Roots containing links, operational roots, wrong owners, altered bindings and code changes after preparation/seal are rejected. Failed roots are retained; the previous R3.6b timeout root must never be used.


The bounded public-CLI probe runs each lifecycle command in a separate process and retains every fixture root and per-command JSON output. Freeze all runner code before launching it. The default checks one execute per approved session; additional rounds stop a session at an honest policy blocker or native terminal state. The round cap leaves unfinished sessions ACTIVE and never supplies a completion verdict.

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_runner.lifecycle_probe --output <new-temp-or-b1-review-directory> --rounds 1
```

Use `--reverse` to reverse the six-session execution order; each invocation requires a new output directory and a new root. `LIFECYCLE_MATRIX.json` records frozen code pins, process-level wall times, exact command output paths, historical/new accounting, native terminal proofs and all 58 candidate-session rows. `BOUNDED_LIFECYCLE_VERIFIED` means that the bounded lifecycle checks passed, not that all six sessions completed. A failed or timed-out process is never retried automatically. Its root is retained and may contain an in-flight child; inspect the recorded root/process evidence before any manual action.

Lifecycle `stop` writes the registry's canonical STOP marker. Fault probes also support `--fault after_registry_commit` for the durable-registry/terminal-state recovery window.


For one native lifecycle failpoint, prepare/preflight/seal a fresh fixture root without executing an attempt, then run:

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_runner.lifecycle_fault_probe --root <fresh-sealed-temp-root> --session <full-session-key> --fault <failpoint> --output <new-temp-or-b1-report.json>
```

The probe supports after_intent, after_admission, before_http, timeout, after_send, after_receipt, after_native_commit and after_registry_commit. It checks the durable state at the fault, reconciles through the public CLI, verifies no extra HTTP dispatch and preserves native/registry counts and reservations. Each invocation requires a fresh unstarted sealed root; UNKNOWN roots remain isolated and must not be reused.

Execute and resume print their JSON evidence before returning exit code 2 for BLOCKED, BLOCKED_UNKNOWN, FAIL or UNKNOWN. A worker hard exit without a result records an unknown executed digest, the expected digest and child exit code; it never becomes a successful revision proof. Status preserves an earlier policy blocker only for its exact candidate case at the same native head and pinned worker/policy revision. Immutable package pins include the fixed read-only adapter/guard and R3.6a fixture dependencies.


## R3.6b.2 session worker and read-only status

These additions remain fixture-only. Keep the historical native runtime, guards, action policy, model, budgets and approved descriptors unchanged. Use a fresh short OS-temp root; no operational readiness is granted.

```powershell
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner execute --root <sealed-fixture-root> --session <full-approved-session-key> --worker warm --command-id <unique-durable-command-id>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner status-fast --root <sealed-fixture-root> --session <full-approved-session-key>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner worker-status --root <sealed-fixture-root>
& <project-python> -B -m pipeline_v2.experiments.cm4_r36_runner worker-stop --root <sealed-fixture-root>
```

`--worker cold` is the default and retains the cold control. Both backends use the durable command protocol. A warm worker retains one session's Engine between explicit execute commands; each command admits at most one HTTP mock request. Switching sessions retires the old worker and reconstructs from that session's independent historical prefix. No background command sends a model request. The controller and worker hold separate OS-released leases so controller death does not release a live worker's operation ownership.

Supply a unique durable command ID and retain it with the command output. Repeating a completed command can return its verified durable result with `new_http_mock_calls=0`. It does not authorize another request. Lost acknowledgement, timeout, unresolved startup, SENDING or UNKNOWN are fail-closed. `resume` remains reconciliation-only; it may reconstruct a known committed result without sending. Never substitute a new command ID to bypass an unresolved prior command. An unproven startup gate requires investigation and remains blocked; no PID-only automatic recovery is provided.

Warm reuse validates the full durable database bytes and exact historical prefix, complete cached state and actual retained backing identities, then runs the native asset validators again. A periodic full reconstruction oracle checks the complete projected state. Cache reuse never supplies delivery or citation permission. The code/config freeze includes the new Python modules; use a new fixture after changing code.

`status-fast` is a separate read-only snapshot command. It verifies the registry-bound snapshot, manifest/seal, code binding and native SQLite bytes while quiescent, without initializing Engine. It reports `freshness_scope=LEDGER_SNAPSHOT`, `source_integrity_current=NOT_CHECKED`, per-session verification time/head/version and `execute_allowed=false`. A current ledger snapshot does not establish current source asset integrity. Missing or changed proof produces STALE and exit 2. Use `status` for the full existing native check. Neither status command authorizes execute.

`worker-stop` retires an idle worker and preserves fixture evidence; `stop` writes the canonical registry STOP marker. Errors and unsafe preconditions return structured JSON with nonzero status. Failed/UNKNOWN roots stay isolated. Production recovery, live execution and multi-worker service deployment remain outside this prototype.

See `pipeline_v2/reviews/cm4_r36b_2_runner/` for frozen code, component profiling, paired benchmark/parity evidence, recovery matrix and remaining acceptance limitations. Measurements from earlier smoke revisions must not be substituted for the final worker revision.
