# M1 — narrow request budget view

Local acceptance checked 15/12/2026, 12:52 ICT. Branch `codex/review-efficiency-m1`, isolated from compact-survey base `34dd508f153c151bedb45d2ccb39dc96bc509b4e`. M1 only; M2/M3 require a separate assignment. No operational campaign was prepared, changed, resumed or run.

`StateView.request_budget_limits(request_id)` checks the current generation and validity on every call, returns detached existing admission counters, and traverses no payload. `_usage_reason` uses this per-request projection for StateView and retains the original path for other state types. Lazy lookup preserves receipt iteration, missing-request/field exceptions, local/provider short circuits and error precedence. No generation cache or incremental index was added. `__getattr__`, ledger/checkpoint versions, pricing, retries, transport and semantic contracts are unchanged.

## Validation

Executed from the isolated checkout with `E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe`; imports resolve to that checkout:

```powershell
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_review_budget_view pipeline_v2.experiments.context_manager_v2.tests.test_runtime_snapshot pipeline_v2.experiments.context_manager_v2.tests.test_merged_hardening
```

32/32 PASS (Main final run: 2.142 s; implementer: 3.449 s). Independent reviewer reran the final 32-test suite (2.110 s; includes 7 new M1 tests), and compared 10,000 seeded cases against the frozen base function, with no return/exception differences. Main reviewed final diff. Machine validation of all 96 benchmark samples/288 stage records passed: full payload copy counts are zero on every new stage and large-history CPU/wall gains hold in each repeat. A focused real RunState failed-attempt/retry-success history test also checks replay usage (2 requests/1 retry/20 charged input/4 charged output), request caps, and overage in the historical failed receipt. Tests cover invalid provider receipt precedence, local/provider unknown counters/latency, in-flight/action state, equal/over caps, missing request/fields, malformed values, detached mutation, stale bound accessor, invalidation and payload-copy sentinel. Real Engine fixture tests admit/reply/execute, reopen the isolated ledger and admit the next request; request IDs, payload/schema fingerprints, usage, admissions and context match the legacy path. Each reopened ledger retains its prefix hash. Cross-fixture comparisons exclude only nondeterministic local transport/tool durations; exact usage is checked within each reopen. This is fixture resume, not migration of a live campaign.

0 provider calls, 0 helper calls, 0 new provider tokens, no provider retry/error/unknown attempts, no inference cost. Fixture telemetry is synthetic and is not provider usage or gold evidence.

## Benchmark method and limits

`benchmark.py`, `BEFORE.json` and `AFTER.json` are the reproducible script and all 48 samples per version. Base function is compiled directly from `git show 34dd508:.../controller_budget.py`; new function uses the isolated checkout. Histories contain 1/50/250/535 requests and matching complete receipts in real RunState, with small (1 excerpt) and large (128 excerpts) nested payloads. Three repeats per size and temperature on this machine, identical fixtures/instrumentation. Final saved before/after benchmarks ran sequentially. Earlier exploratory measurements were superseded.

These are actual installed controller budget wrappers around tiny synthetic host callbacks: **prepare_admission_boundary performs two budget checks around a no-op write, without persisting a new admission; reply_boundary performs one budget check after a no-op reply.** Full Engine prepare/reply behavior is tested above, but these measurements do not represent full Engine latency. `usage_check` calls `_usage_reason` once. Cold means a fresh in-memory fixture, excluding setup; warm means one unmeasured prepare/reply/usage cycle before timing. Neither is an OS cold-cache or RuntimeSnapshot replay measurement. CPU uses process_time (Windows resolution may produce zero for short stages); wall uses perf_counter. Peak memory is extra Python allocation tracked by tracemalloc during each stage, not process RSS. Instrumentation overhead is included equally. JSON also reports median residual outside stage timers; no trace gap is classified as CPU.

For 535 large requests, each repeat reduced usage-check wall and CPU time; full historical payload copies went from 1 to 0 per check, 2 to 0 per prepare boundary. Receipt copies and an O(N) history scan remain. These numbers cannot establish a live wall-time percentage, token saving, COLIEE quality, or semantic equivalence of model judgments.

## Median measurements

Three samples per row; before → after. Memory in decimal MB. Full-history copy counts are for the requests collection, not unrelated receipt/usage copies. Outside-stage wall/CPU medians are stored separately in both JSON files.

| Requests | Payload | Temp | Boundary | Wall s | CPU s | Peak Python MB | Full payload copies |
|---:|---|---|---|---:|---:|---:|---:|
| 1 | small | cold | prepare_admission_boundary | 0.000782 → 0.000541 | 0.000000 → 0.000000 | 0.004220 → 0.003180 | 2 → 0 |
| 1 | small | cold | reply_boundary | 0.000348 → 0.000340 | 0.000000 → 0.000000 | 0.002472 → 0.002192 | 1 → 0 |
| 1 | small | cold | usage_check | 0.000343 → 0.000276 | 0.000000 → 0.000000 | 0.002456 → 0.002176 | 1 → 0 |
| 1 | small | warm | prepare_admission_boundary | 0.000989 → 0.000351 | 0.000000 → 0.000000 | 0.002820 → 0.002388 | 2 → 0 |
| 1 | small | warm | reply_boundary | 0.000268 → 0.000162 | 0.000000 → 0.000000 | 0.002288 → 0.002008 | 1 → 0 |
| 1 | small | warm | usage_check | 0.000340 → 0.000168 | 0.000000 → 0.000000 | 0.002288 → 0.002008 | 1 → 0 |
| 1 | large | cold | prepare_admission_boundary | 0.006019 → 0.000457 | 0.015625 → 0.000000 | 0.058556 → 0.002788 | 2 → 0 |
| 1 | large | cold | reply_boundary | 0.003270 → 0.000166 | 0.000000 → 0.000000 | 0.039280 → 0.002008 | 1 → 0 |
| 1 | large | cold | usage_check | 0.003416 → 0.000162 | 0.000000 → 0.000000 | 0.039096 → 0.002008 | 1 → 0 |
| 1 | large | warm | prepare_admission_boundary | 0.004376 → 0.000363 | 0.000000 → 0.000000 | 0.052228 → 0.002364 | 2 → 0 |
| 1 | large | warm | reply_boundary | 0.002116 → 0.000159 | 0.000000 → 0.000000 | 0.039280 → 0.002008 | 1 → 0 |
| 1 | large | warm | usage_check | 0.002047 → 0.000153 | 0.000000 → 0.000000 | 0.039096 → 0.002008 | 1 → 0 |
| 50 | small | cold | prepare_admission_boundary | 0.009480 → 0.003266 | 0.000000 → 0.000000 | 0.079220 → 0.021372 | 2 → 0 |
| 50 | small | cold | reply_boundary | 0.004798 → 0.001444 | 0.015625 → 0.000000 | 0.060064 → 0.017272 | 1 → 0 |
| 50 | small | cold | usage_check | 0.004164 → 0.001419 | 0.000000 → 0.000000 | 0.059880 → 0.017392 | 1 → 0 |
| 50 | small | warm | prepare_admission_boundary | 0.009258 → 0.003075 | 0.000000 → 0.015625 | 0.060820 → 0.017628 | 2 → 0 |
| 50 | small | warm | reply_boundary | 0.005592 → 0.001448 | 0.000000 → 0.000000 | 0.060120 → 0.017272 | 1 → 0 |
| 50 | small | warm | usage_check | 0.005937 → 0.001501 | 0.000000 → 0.000000 | 0.059936 → 0.017272 | 1 → 0 |
| 50 | large | cold | prepare_admission_boundary | 0.275592 → 0.003035 | 0.281250 → 0.000000 | 2.948676 → 0.021372 | 2 → 0 |
| 50 | large | cold | reply_boundary | 0.133937 → 0.001550 | 0.125000 → 0.000000 | 2.929280 → 0.017272 | 1 → 0 |
| 50 | large | cold | usage_check | 0.141290 → 0.001787 | 0.125000 → 0.000000 | 2.929096 → 0.017392 | 1 → 0 |
| 50 | large | warm | prepare_admission_boundary | 0.249610 → 0.004711 | 0.250000 → 0.000000 | 2.940004 → 0.017628 | 2 → 0 |
| 50 | large | warm | reply_boundary | 0.135921 → 0.001713 | 0.125000 → 0.000000 | 2.929168 → 0.017272 | 1 → 0 |
| 50 | large | warm | usage_check | 0.126375 → 0.002277 | 0.109375 → 0.000000 | 2.929208 → 0.017272 | 1 → 0 |
| 250 | small | cold | prepare_admission_boundary | 0.039918 → 0.026623 | 0.031250 → 0.031250 | 0.426548 → 0.095956 | 2 → 0 |
| 250 | small | cold | reply_boundary | 0.019099 → 0.011020 | 0.015625 → 0.000000 | 0.407392 → 0.090320 | 1 → 0 |
| 250 | small | cold | usage_check | 0.016922 → 0.011948 | 0.015625 → 0.015625 | 0.407208 → 0.090376 | 1 → 0 |
| 250 | small | warm | prepare_admission_boundary | 0.046325 → 0.020080 | 0.046875 → 0.015625 | 0.408084 → 0.090932 | 2 → 0 |
| 250 | small | warm | reply_boundary | 0.019461 → 0.010621 | 0.015625 → 0.015625 | 0.407448 → 0.090320 | 1 → 0 |
| 250 | small | warm | usage_check | 0.019524 → 0.010064 | 0.015625 → 0.000000 | 0.407264 → 0.090256 | 1 → 0 |
| 250 | large | cold | prepare_admission_boundary | 1.431445 → 0.017606 | 1.375000 → 0.015625 | 14.427308 → 0.095956 | 2 → 0 |
| 250 | large | cold | reply_boundary | 0.711071 → 0.007892 | 0.687500 → 0.015625 | 14.408008 → 0.090320 | 1 → 0 |
| 250 | large | cold | usage_check | 0.713589 → 0.008104 | 0.671875 → 0.000000 | 14.407552 → 0.090376 | 1 → 0 |
| 250 | large | warm | prepare_admission_boundary | 1.522124 → 0.016644 | 1.484375 → 0.015625 | 14.417164 → 0.090932 | 2 → 0 |
| 250 | large | warm | reply_boundary | 0.749754 → 0.007431 | 0.718750 → 0.015625 | 14.407784 → 0.090320 | 1 → 0 |
| 250 | large | warm | usage_check | 0.750119 → 0.007725 | 0.718750 → 0.000000 | 14.407728 → 0.090256 | 1 → 0 |
| 535 | small | cold | prepare_admission_boundary | 0.087859 → 0.041231 | 0.093750 → 0.046875 | 0.869404 → 0.200932 | 2 → 0 |
| 535 | small | cold | reply_boundary | 0.049991 → 0.018071 | 0.046875 → 0.015625 | 0.850220 → 0.195296 | 1 → 0 |
| 535 | small | cold | usage_check | 0.051065 → 0.023100 | 0.046875 → 0.015625 | 0.850036 → 0.195352 | 1 → 0 |
| 535 | small | warm | prepare_admission_boundary | 0.099964 → 0.040747 | 0.093750 → 0.031250 | 0.850940 → 0.195908 | 2 → 0 |
| 535 | small | warm | reply_boundary | 0.046629 → 0.020708 | 0.046875 → 0.015625 | 0.850276 → 0.195296 | 1 → 0 |
| 535 | small | warm | usage_check | 0.052856 → 0.020786 | 0.046875 → 0.031250 | 0.850092 → 0.195232 | 1 → 0 |
| 535 | large | cold | prepare_admission_boundary | 3.417657 → 0.039746 | 3.343750 → 0.031250 | 30.439812 → 0.200932 | 2 → 0 |
| 535 | large | cold | reply_boundary | 1.580513 → 0.019718 | 1.500000 → 0.031250 | 30.420308 → 0.195296 | 1 → 0 |
| 535 | large | cold | usage_check | 1.794607 → 0.020996 | 1.625000 → 0.015625 | 30.420204 → 0.195352 | 1 → 0 |
| 535 | large | warm | prepare_admission_boundary | 3.054972 → 0.039601 | 2.968750 → 0.031250 | 30.429556 → 0.195908 | 2 → 0 |
| 535 | large | warm | reply_boundary | 1.607242 → 0.018579 | 1.468750 → 0.015625 | 30.420308 → 0.195296 | 1 → 0 |
| 535 | large | warm | usage_check | 1.590997 → 0.022294 | 1.468750 → 0.031250 | 30.420204 → 0.195232 | 1 → 0 |

## Historical context and handoff

Read-only audit inputs: main checkout `pipeline_v2/reviews/cm4_review_token_audit_20261215/{REQUEST_LEDGER.csv,AUTOMATION_OPPORTUNITIES.md}`, runtime audit `PROFILE_RESULTS.json`, semantic audit `GOLD_PATH_DETAILS.json`, and compact-survey worktree `cm4_phase2_audit_20261215/REPORT.md`. Local CSV reconciliation confirms 704 physical attempts / 701 logical requests: 166/166 in `compact-survey-e1-2cases-v2-20261214` for query case `024310.txt`, 538/535 in `compact-survey-e1-053591-v4-20261215` for query case `053591.txt`; known USD 0.25591593264, three unknown-usage attempts in the latter run. Reserved cost is not counted as known cost. RESULT and trace were read at their historical paths in the compact-survey worktree: 1,510 and 5,166 trace rows respectively, final predictions `[092108.txt]` and `[038147.txt, 086229.txt]`, unresolved decisions 36/90. No historical artifact was modified or replayed through a provider. Audit semantic concerns (including rank without reranked passages) remain unresolved by M1.

No CLI change or operational authorization is introduced. AG retains the runbook/monitoring workflow and must use a separately authorized new campaign/continuation with validated code provenance; do not alter old pins or resume old campaigns against this branch. For inherited read-only status usage:

```powershell
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.run status --run <authorized-run-name>
```

Reproduce benchmark from the isolated branch checkout, replacing paths with local checkout and scratch output paths (not a campaign):

```powershell
<local-venv-python> -B pipeline_v2/reviews/cm4_review_efficiency_m1/benchmark.py --checkout <isolated-checkout> --output <scratch-before.json> --mode before
<local-venv-python> -B pipeline_v2/reviews/cm4_review_efficiency_m1/benchmark.py --checkout <isolated-checkout> --output <scratch-after.json> --mode after
```

Local acceptance PASS for the narrow M1 budget optimization. No live quality/performance acceptance; stop after M1. No change to main or operational compact-survey checkout.
