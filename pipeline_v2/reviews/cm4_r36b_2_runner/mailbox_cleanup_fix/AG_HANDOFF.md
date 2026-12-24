# AG recovery handoff - B2 mailbox cleanup

Read CODE_FREEZE.json, TEST_REVIEW.json, FORENSIC.json and CHECKSUMS.sha256 from this checkpoint. Use the full source SHA in VERSION.json. No Codex recovery/apply or long benchmark was run on the historical root. The previous supervisor and one-shot suite have stopped with BLOCKED_EVIDENCE_RETAINED; their unstarted phases are not running or owned by a replacement Codex queue. AG must still check current process/lease ownership before acting.

## Inspect, then explicit apply

Use project .venv/Scripts/python.exe and the standalone module from the corrected B2 revision. Set TEMP/TMP only in the invoking process to the original direct parent E:/r36t-52b13f10 and restore the caller values afterward. Do not change a live worker environment or any seal/pin.

```text
<project-python> -B -m pipeline_v2.experiments.cm4_r36_runner.mailbox_recovery --root <historical-fixture-root> --historical-freeze <original-B2_DISPATCH_CORRECTION_CODE_FREEZE.json> --expected-freeze-sha256 <original-freeze-SHA256> --command-id baseline-1e3d5c83712e-3 --session 1e3d5c83712ee397cd30655e142e2049a6c748b862a77aec699f59e1b2af7c8f --generation 19d208fe095c40a790cb1cebc6ce5ccb
```

The intended root is E:/r36t-52b13f10/r36b1-68961a75. Use the historical freeze, not this correction's current code freeze. Both SHA and all original code pins are checked against full 169a04d/77e2639 lineage objects. An active coordinator/worker/operation/dispatch lease blocks recovery; stale OWNER metadata or PID absence does not authorize bypass. If retirement is necessary, AG uses the already-authorized public worker-stop path from the exact original 169a04d checkout; do not kill arbitrary PIDs, recreate registry or write mailbox files by hand.

Only after inspect reports RECOVERY_READY, repeat the exact command with --apply. Optional --result-output must be a fresh direct OS-temp file named mailbox-recovery-<8-to-64-lowercase-hex>.json, for example <historical-temp-base>/mailbox-recovery-<unique-hex>.json. The CLI refuses overwrite and historical/pilot/root descendants. Archive that new sidecar into a new AG evidence package afterward. Without --apply, the historical root remains logically read-only; requesting a sidecar writes only that new external file.

Expected outcome: RECOVERED_ACK_CLEANUP_ONLY, committed=true, new_http_mock_calls=0. Repeat inspect should report ALREADY_CLEAN; repeated apply is idempotent. Registry/native/receipt/reply/input bytes and reservation/accounting stay unchanged. Only the exact matching ACK (if missing) and pending cleanup may change. A different pending, wrong hash, missing proof, active lease or persistent permission failure blocks; preserve evidence and do not send another command.

## Continuing validation

This is recovery of a known result, not state migration or permission to execute with changed code on an old seal. continuation_across_revision is NOT_SUPPORTED. Do not rewrite the original manifest, old CLI013 output or BENCHMARK_MATRIX. Keep the eight PASS samples and ninth original error separate from the recovered result. Do not edit adapter paths or replay the committed target as a fresh request.

AG may validate the corrected code on fresh isolated roots under its existing offline authorization. Use the existing per-group benchmark_lifecycle.py CLI with the correction CODE_FREEZE.json, explicit new output and one owner per measurement. The old run_final_suite.py expects the earlier fixed 40-pin inventory and is not a continuation tool for this revision; do not bypass its gate or relaunch it on old output. Complete both schedules and native parity/recovery before accepting B2 or benchmarking B3. New revision measurements remain distinct from the retained earlier groups. No long validation is auto-started by this handoff.

B3 synchronization must include the final B2 source correction. B3 stays development/light-test only until the complete B2 gate passes. Keep Review original, Case Profile OFF, Advisory OFF, operational_ready=false. No inference, provider, campaign operation or R3.6c.

Original historical freeze SHA-256 for the intended root: 9f22e100e31f45c60e3a62581d6c0afc6da55f97cf4046e1416de84ea82a8479. Use this with the preserved B2_DISPATCH_CORRECTION_CODE_FREEZE.json, not the new42-pin freeze.

Reproducible lightweight mailbox processes: `<project-python> -B pipeline_v2/reviews/cm4_r36b_2_runner/mailbox_cleanup_fix/IPC_PROCESS_PROBE.py` from repo root. The committed V3 helper is distinct from the independently attested V1/V2 inline scripts. Its raw result and source SHA are in IPC_PROCESS_PROBE_RESULT.json; it uses six owned mock children, five short temp roots, actual leases/polling/crash points and zero Engine/native requests.
