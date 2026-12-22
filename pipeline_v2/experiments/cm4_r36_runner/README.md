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

Reports must stay in OS temp or `pipeline_v2/reviews/cm4_r36b_runner/`. `--smoke-only` runs just the first approved session as a diagnostic and explicitly cannot establish six-session PASS.

For an already checked, retained native fixture, the crash probe performs one real mock HTTP attempt at each durable-receipt/native-commit failpoint, then reconciles without sending again:

```powershell
.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_runner.crash_probe --request <retained-temp-session/request.json> --registry <retained-temp-registry> --session-id <approved-session-id> --output pipeline_v2/reviews/cm4_r36b_runner/CRASH_MATRIX.json
```

The crash probe stops on the first mismatch, preserves the registry and fixture, and checks that reconciliation adds no duplicate native result/action or HTTP mock call. It is an offline recovery test, not an operational resume command.

CLI failures, UNKNOWN outcomes, incomplete six-session runs and cleanup failures return a nonzero exit code. A successful `--smoke-only` diagnostic can return zero while `six_fixture_workers_pass` remains false.


Clean host-interruption continuation (offline fixtures only):

```powershell
& $py -B -m pipeline_v2.experiments.cm4_r36_runner.continue_fixture --output <retained-reverse-fixture-report-directory>
```

This narrowly accepts an incomplete reverse-order group whose completed sessions have exact prefix/native-head/attempt/receipt/reservation proofs and whose remaining session directories have no native state. The same registry and frozen worker are retained; completed sessions are never rerun. Any STOP, UNKNOWN, missing attempt, differing worker, or unrecorded native state blocks continuation. This is not an operational resume command. Validation CPU/wall measurements are separate from the continued worker time; interrupted executions of earlier diagnostic helper versions may lack validation timing and must report UNKNOWN.

Additional fast negative tests: `python -B -O -m unittest pipeline_v2.experiments.cm4_r36_runner.test_continue -v` verifies gates remain active with Python assertions disabled.
