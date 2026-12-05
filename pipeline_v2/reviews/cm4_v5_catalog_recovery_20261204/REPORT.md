# Fresh v5 catalog failure and paid continuation — 04/12/2026

## Diagnosis

AG's stage1 completed; stage2 stopped on a host `KeyError('reason')` immediately after survey closure and helper materialization. This is not an observed final selection failure: no candidate decisions or final ledger event existed. The aborted-run F1=0 must not be presented as semantic accuracy.

`Engine._branch` shared its nested `properties` dict with the tool descriptor. Group schema rewriting removed `reason` from each view; the second removal raised. The repair gives the decoder its own deep copy, preserving strict schema checks. Tests reproduce the real closure transition with multiple approved needs, rather than only synthetic descriptors.

## Paid source and continuation

Pinned source call `fc-01M8ZBKVGS3J3EAJTBDF2VSASW`, run `cpu-fresh-053591-query-token448-20261204-01`, generation358 SHA `f0eda8ce8d6591063c1474fa86238f9462cbce957a8e0d4b0b6805d67a9ae461`.

- Read-only export:358 sealed generations,1475 verified blobs,54,460,716 bytes. The restored m3 runtime is absent/empty, consistent with no candidate consumption; no artifacts were invented.
- Ledger:117 events,29 complete controller receipts/actions, no in-flight/pending/active/final state. There are **21 approved needs**, not5; the smaller figure was a visible-page count.
- Helpers:31 embedding requests/2278 tokens and21 reranker requests/422195 known input tokens,10436608 reserved pair tokens. All21 paid cache entries pass canonical source/permit/binding lookups under the current policy.
- Known cost before continuation:615775 input/4962 output tokens. The new report carries this cumulative baseline once and reports new deltas separately. No allowance reset:1080 controller,15 embedding,3 reranker requests remain, under the original cumulative caps1109/46/24.
- Source contract fingerprint `26904fcbaadb610d978bf7d9bb39a8ca113a90f77306d68814d6d8bafe1b9a3d` pins the complete source inventory, receipts, usage, decisions and waves.

Recovery imports successful events unchanged after a new child header, preserves helper/effect journals and sealed wave results, and explicitly accepts only verified old cache bindings. It excludes the old terminal failure result. A once fence tied to the failed run retains the old owner/grant, rejects duplicate admission and unknown submissions, and only releases the matching owner after a clean durable terminal result. Authenticated worker restart uses the original baseline.

The source-bound-v4/policyv2, dual query,448-token embedding cap,8500/1024 controller caps, model, corpus, pool50/top10 passages remain the paid run's contract. P10 (remove resume survey) remains a separate unimplemented plan.

## Stage1 result boundary

Diagnostic A/B/C/D branch-union gold coverage was4/3/4/3 of4; fused/scored pools3/4 for each; shortlist2/0/1/0. This does not show a downstream quality improvement, and context supplementation prevents attributing the difference to an isolated change. Stage1 is not repeated by recovery.

## Local acceptance and AG execution

See `validation.json` and `READY.json` for final test receipts and exact package pins. Codex has only performed local tests and read-only remote inspection/export. Actual Linux/Modal continuation and model quality remain to be tested by AG/user.

Local acceptance:98 focused schema/contract tests passed;24 service/restart tests passed;19 runtime/deploy/source-closure tests passed;6 fresh-worker/query-wave regressions passed. An independent reviewer reproduced22 relevant passes and checked21/21 actual cache lookups. Groups overlap and are not added into a single unique-test total.

All three actual-prefix worker scenarios are verified: prepare keeps117events/29receipts/21cache; a scripted search consumes a paid cache item without new helper work and counts cost once; interruption after baseline followed by restart keeps the original prefix with zero delta. These passes come from a two-pass batch plus the corrected cache test rerun, not a clean three-test batch. Earlier fixture-only failures (relocated import origin and missing synthetic telemetry) are retained in `worker-validation.json`; no production workaround was added for them. The scripted request is test telemetry, not paid inference.

Sealed package `cache/cm4-prepared/d2bc269ca3ae54b02ae05988-4558da6cae52`, bundle `fbb61e1d321a87311abc3c03`, upload23,353,794bytes, archive upload0. Final seal verifies all active source/config pins, current import closure, original sealed packages and saved execution receipts.

Final status: **PASS_LOCAL_READY_FOR_AG**. READY pins177 source/script files and protects51 files from the original two packages, including saved execution receipts. Entrypoint `--dry-run` passed and emitted exactly inspect/preflight/deploy_cpu/upload/submit/collect; it made no remote calls. Remote preflight remains an AG execution gate, not a claim that the remote state is unchanged since read-only inspection.

From `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_v5_catalog_recovery_20261204.run_ag
```

The command verifies the sealed package, inspects/preflights the exact predecessor and target, deploys CPU code, uploads the overlay/launch, submits this one continuation and collects its saved call. It then fetches terminal review and runs offline gold evaluation. It does not redo stage1 or start a new survey. On rerun a saved call is collected; an admission without a saved call ID is blocked. Add `--dry-run` to print commands only.

If any gate fails, preserve both generations, grants, owner and local receipts; do not clear locks or resend the old fresh run.
