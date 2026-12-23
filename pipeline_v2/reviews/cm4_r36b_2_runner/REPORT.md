# R3.6b.2 — work in progress

Status: FINAL NATIVE BENCHMARK RUNNING. No final acceptance, speedup or operational readiness is claimed. This report will be replaced with the measured final result before handoff.

The implementation preserves the approved historical runtimes, catalog, guard adapters and B1 action policy. The fixed policy SHA-256 is `9a9ab550b9af3703e51338b55ade9e7164d136eadaf043283710239bb1d5117f`. Final benchmark code is pinned in BENCH_CODE_FREEZE.json (40 entries; worker `c0bbddbd261a956d90d1023021cee49581adaeb620cec76c894bf49c66593382`). Production source stays frozen while native groups run.

Component profiling preceded optimization. It identified substantial native asset validation and Engine construction costs; fitting and RunState reduction were much smaller in the measured source fixtures. Nested timings are not additive. See profiling_baseline/PROFILE_ANALYSIS.json and PARENT_PROFILE.json. The selected native profiling paths and exact instrumented source are archived; unsupported breakdowns remain UNKNOWN.

The intermediate source smoke used an older worker revision and passed four known mock requests, restart and fast/full status parity. Its warm controller times were 209.08, 243.99 and 366.21 seconds: those results do not demonstrate a speed improvement. Later streaming and backing-inventory changes require the new final benchmark and are not validated by an isolated fingerprint microbenchmark.

Independent prebenchmark review reports 120 unique tests PASS. The review-only native reducer probes add 32 cases across both historical runtimes; IPC probes add eight cases with no Engine or model execution. Final actual six-session cold/warm/restart, recovery and 58-row reconciliation remain pending. A bounded step count does not establish session COMPLETE or semantic quality.

All activity is offline fixture/mock with network denied, Case Profile OFF, Advisory OFF and operational_ready=false. No R3.6c or live operation is authorized by this report. Commit and push remain pending completion of evidence.
