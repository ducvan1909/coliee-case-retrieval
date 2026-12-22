# Independent Q4.4b review

Result: **PASS for offline diagnostic/shadow observation only**, not request blocking or enforcement. Reviewer: tester_advanced, independent of implementer, with no artifact writes. Main records the returned review here.

Before freeze, the reviewer inspected code/CLI and ran 20 synthetic tests; two historical tests were deliberately disabled. Main created CODE_FREEZE at 2026-12-22T02:10:56.731504Z, then authorized the first historical scoring run. No frozen algorithm/config changes followed scoring. A last-observation-only proof-upgrade defect was found and corrected before freeze; final classification checks all members of the matched cycle window.

Final executed command:

```powershell
$env:Q44B_HISTORICAL='1'
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q44b_cycles/test_independent.py
```

All **22/22 tests PASS**, covering 2/3-target cycles, alias/span/source binding, union segmentation, new/regranted verified events and duplicate events, necessary reacquisition, subject/scope changes, missing/partial/whole-window proof, chronology, future-field poison, every270prefix, future-suffix mutation and deterministic replay.

Additional read-only checks: all270 pure replay outputs equal saved predictions; both old input packages pass checksums before/after; frozen code/config digests remain unchanged; old Q4.4/baseline predictions match exactly; inclusive observed segment costs recomputed independently for all three methods. First Q4.4b alerts39/16/31 have delays1/5/3. All17 historical warning rows are SUSPECTED_CYCLE, with zero PROVEN claims. No early Q4.4b alerts or alerts in170requests of seven completed sessions.

A journal was opened with SQLite mode=ro and remained hash-identical. Reference evidence packet roles and offered enums are retained selections, not proof of durable grant/regrant. Ordinary event inventory does not establish absence of nested authority events or every runtime revision's semantics. Historical durable authority correctly remains UNKNOWN; GRANT_REVIEW records the scope and a source-hash-matching read-only file check.

Checked frozen/benchmark hashes:

```text
detector.py        7508c09f2f18fcb42dc091c724d71d077fbe8a4f337808862cdc669911886e0f
CODE_FREEZE.json   3acad38888b855b246d8716cdeb166e197ab175661d0a192be93d7b8b3b6e50a
CONFIG.json        1e05c02c875d5442a4c38e4346648011f64d885196f0ca3a4536436c55b16194
PREDICTIONS.jsonl  6dd8e10d205cf963b8b0fae5c44ed0f49f6d00947e2094ec47beccf6ab3c9f94
BENCHMARK.json     cf4327dcd4a7da451846c299bcf23907ddc57f81a4d2f0cede05dcb9590f480d
```

Supplementary reporting review PASS: all810 comparison metric-row summaries and batch CPU arithmetic recomputed independently; six early baseline alerts and denominator170 match. REPORT separates suspected cycles, proof-backed claims, first-run metrics, post-score measurement and observed charges. CPU quantization and sequential whole-process RAM cannot be used to claim precise per-step CPU or isolated detector memory. Reporting outputs never feed decisions.

```text
summarize.py               fec364fdeaf62380246c11e7f104ea7d8f6162a0ae6f064a387d683624b67fc8
REPORT.md                  c33a5a56d031e810a7ff24b45769648a0450262e89db55c913c3a33727c9d6e7
RESOURCE_SUMMARY.json      5d6b52b731a332df38a4ddc93b4370a814a7c84599d1febc78575ef7edb92cf6
COMPARISON_METRICS.jsonl   1f2cb79515ca2c91c9111768daa40e4ca2022b35b86b6f1d6a722764740a0e4e
ALERT_REVIEW.json          1964d90283ad6f5261c6bdfd2a6a128e08d8d697236762315079e7f42cefa319
```

No remaining confirmed P1 blocker in this scope. Semantic uselessness, unchanged historical permissions, safe request deletion and savings remain unproven. Necessary reacquisition proof is supplied explicitly by a trusted fixture/host; it is not inferred universally from the historical menu. Longer cycles, unbound refs, subject-switch resets and total-state growth remain limits. No new sibling results, controller, runtime inference or provider was accessed.
