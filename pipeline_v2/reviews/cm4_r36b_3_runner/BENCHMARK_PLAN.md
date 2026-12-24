# Deferred AG benchmark CLI

NOT RUN by Codex. Do not run before full B2 correctness (both schedules, native parity and recovery) is accepted. Check independent P1.1/resource ownership before starting. One heavy owner at a time. B3 remains operational_ready=false.

From the exact final B3 source SHA, use the existing generic per-group helper without editing historical B2 files:

```text
<project-python> -B pipeline_v2/reviews/cm4_r36b_2_runner/benchmark_lifecycle.py --backend <cold-or-warm> --schedule <contiguous-or-alternating> --output <new-group-output> --freeze pipeline_v2/reviews/cm4_r36b_3_runner/CODE_FREEZE.json --fast-samples 3 --session-fast-samples 4
```

Run four fresh roots/groups: cold contiguous, warm contiguous, cold alternating and warm alternating, same E-volume private OS-temp base and same 18 execute plus three full status workload. Add --restart-phase to both contiguous groups; six restart calls per group remain separate from the baseline. Do not restart an existing root or merge a failed trial into a new successful one. The original one-shot B2 wrapper has a fixed old inventory guard and is not the driver for this source revision.

Preserve first use, misses, errors/retries and UNKNOWN. Compare matched session/step/action, actual wire/payload/evidence/receipt/native state and accounting. Report code/freeze SHA, CPU/wall/RAM, startup, hit/miss, median, p95 only when sample count permits, retained memory and total monitoring cost. Do not pool samples from earlier revisions. Keep the immutable historical 421 requests including three retries counted once.

Existing read-only collect_native_session.py and compare_parity.py accept --freeze <B3 CODE_FREEZE.json>. Use fresh witness outputs, six sessions, four steps for contiguous with restart and three steps for alternating. Native fault verification remains required, using native_fault_matrix.py with an explicit new output and B3 freeze. These deferred commands are not a claim that B3 native parity/fault checks have run.

Proof route observations are exported in cache_components as memory_proof_route.v2 or memory_proof_route.legacy_v1 counters. Their wall/CPU values are zero markers, not additional durations; actual before/after durations remain memory_seal.before/after. Report fallback rate. Do not infer supported-native-graph speed from tiny synthetic unit graphs. No component or end-to-end performance improvement is proven in this development handoff.
