# Independent Q4.4 review

Result: **PASS for the offline observational prototype**, not acceptance for a guard or automatic intervention. Reviewer: tester_advanced, independent of implementer. The reviewer wrote no files. Main records this report from the returned evidence.

The tester inspected the detector, adapter, CLI/scorer, metric boundaries, frozen thresholds and Main's independent tests, then ran:

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q44_progress/test_independent.py
```

All **19/19 tests PASS**. Coverage includes all 270 session prefixes, poisoned future fields, changed future suffix, canonical alias binding, finite stable-authority target rotation, new target/grant and explicit revoke/regrant, first-context reacquisition, missing/partial proof, scope isolation, cross-scope session chronology, progress protection and deterministic/nonmutating replay. The CLI checks all 270 global prefixes independently.

Additional read-only checks:

- All locked Q4.2 input checksums matched. The detector never receives future completion labels or known tail annotations; labels occur only in scoring after predictions.
- Pure replay of all 270 observations matches every PREDICTIONS row.
- Segment warning positions and inclusive cost sums were independently recomputed from Q4.2 rows.
- Detector first warns at request 41 in 024310 BASELINE (delay 3), misses both CONTEXT tails. Action-only first warnings inside the three tails are 39, 11 and 28. Both methods have zero warning rows on seven completed sessions.
- Correctness bugs found during development were fixed: active revoke/regrant, cross-candidate ordinal order, scope-switch streak reset and independent baseline threshold handling. Thresholds stayed 3/3, but these changes followed initial replay; no claim of a completely prescoring-frozen algorithm is justified.
- CPU/wall boundaries are separate from adapter, memory sampling and file I/O. Working set is whole-process RAM, not detector allocation. Historical pilot resource values are not invented.

Checked final algorithm/benchmark digests:

```text
detector.py          f0caba4d0de8aa6052967dc6fa3522247fe2b10c6964bb6a8114400ead4118c5
__main__.py          13af780cfdf6613e8aab63a1fdb62029ed3e234cd63ed452813f4aa573cf7a95
test_independent.py  b332b72ced0170d6ef6e9c7fe79cfe4719a0b1e1ee31505c04c73548bb456da7
CONFIG.json          cb37342792a0abb9d08d3b8f6bc06d922f2d5511368302df128140bfb30a9777
PREDICTIONS.jsonl    b62236c6fbf8c351b54990f8bb38d243835e16b77acc709f4394aa10a03d1179
BENCHMARK.json       087e47a1844cc21743497e8ed8eb69e942e5985efa6cc266b29896be61a3e449
```

Acceptance limits remain material: cycling offered cite authority resets the detector, causing two known misses; only the first reacquisition per context is protected; later necessary comparisons can still warn; partial proof cannot establish semantic uselessness; seen-context memory grows without eviction. Unread host options do not prove that a different source is needed. No specificity claim follows from seven completed sessions with zero alerts, and no savings or safe request deletion is established. Integration requires a separate decision and stronger held-out evidence.

No new Q4.3/R3.4 result was read. No runtime/controller/provider/inference/prepare/resume operation was invoked. There is no remaining confirmed P1 blocker within the declared offline prototype scope.

## Supplementary review

Tester read summarize.py, REPORT and both supplementary tables. All 270 metric-row median/p95/max values, six early alerts and completed-session denominator 170 matched. Batch CPU 296,875,000 ns / 27,000 updates = 10,995.37 ns/update is correctly separated from historical and quantized per-step CPU. Post-prediction summaries do not feed detector decisions. No new blocker.

```text
summarize.py          c3b9160b50cdd894c0b127805e4d96239e0668f91effaefe27efbd2c5022b44b
REPORT.md             eeb88f5aefaf8a6e2731910527cbaf45ec5e8e7bea9533b25e7c12e4edd5a07b
RESOURCE_SUMMARY.json  d943989ddb2f5508bec3d72fb55a3ad3b83e9c35c90006890462d79b902b13b5
ALERT_REVIEW.json      8bfe27808597f351f44242052b4ecd489adad2596160df74ef1ed939880655e7
```
