# M2b.1 — lossless candidate case text deduplication

**LOCAL ACCEPTED WITH PRE-EXISTING REGRESSION ASSET ERRORS · 15 December 2026, 19:30 ICT.** Isolated branch `codex/review-efficiency-m2b1`, exact base `e6a5a15c8e056c8bda724ec6a8943580103db607`. Implements only sections 3–5 of the user-authorized plan read on main at `06d42a2`. Main, M1, M2a, operational compact-survey and their existing artifacts are unchanged. Stop after M2b.1.

## Final behavior

`model_view.py` introduces optional shared literal blocks only for the active candidate case in assessment/identity review, after aliases and the existing renderer have been applied. Grouping requires the same case, source hash and source version; offsets are half-open UTF-8 byte ranges. Conflicting overlap, unverifiable spans, missing hashes, repeated refs and identifier collisions retain the legacy representation. Disjoint intervals stay separate; neither gaps nor bytes beyond the original union are supplied.

Each excerpt keeps its original ref, span, role, source label, structure, attribution and other displayed metadata. Only its `text` is replaced by a `text_block` pointer. Blocks have explicit source/hash/version/span and literal text; added guidance explains byte slicing and prohibits using block keys as action refs. Canonical records, action enums, aliases, query case excerpts and durable protocol schemas are unchanged.

`expand_candidate_text` reconstructs each original excerpt from the blocks actually on the final wire. It checks source binding, exact original span/text/UTF-8 length, version, used blocks and complete block-byte coverage. `action_contract.visible_refs` uses this same checker, so M2a preparation and commit recomputation share the validation. Malformed mapping grants no delivery. Manifest, revision, request, receipt and canonical excerpt checks remain in force.

`Engine._fit_review_payload` fits the legacy representation first. Only after it fits does it try a grouped representation through the same exact renderer/counter; selection requires strictly fewer input tokens and exact equality between the reconstructed final payload and the legacy final payload. Renderer incompatibility, failed reconstruction, overflow and nonpositive savings retain the already fitted legacy result. Saved space does not expand the byte window, refs, pending keys or menu. M2a's maximum two fit calls per window remains; each successful mapping proposal adds one tokenizer/render call per fit. No extra admission/provider call is created.

Production diff against M2a: `model_view.py` +139 lines, `action_contract.py` +4, `engine.py` +15. Additional files are the new test module, this report, reproducible offline measurement scripts/results and branch-local CM4_CURRENT. Legacy payloads/receipts continue through the existing path.

## Historical representation replay

**REPLAYED, fixed historical windows; not a new campaign or inference.** [Script](replay.py) reads the existing E1 attempts/manifests for `024310.txt` and `053591.txt` without modifying them. It checks exact payload roundtrip and ordered visible refs for every attempt, then changes only the JSON payload in the original messages. Original instructions, schema, output allowance, action and evidence selection remain. All 704 original payload strings already equal the canonical compact serializer byte for byte, independently verified; no serialization-only savings are included. Both pinned tokenizer and chat-template SHA-256 are verified before counting; see [raw result](REPLAY.json).

| Scope | Attempts | Local input tokens before → after |
| --- | ---: | ---: |
| All physical attempts, including failures/retries | 704 | 3,124,668 → 3,101,238 |
| Assessment/identity review | 406 | 2,625,041 → 2,601,611 |
| Safe mapping opportunities, including no-gain fallback | 311 | 2,084,135 → 2,060,705 |
| Mappings selected by the strict token gate | 231 | 1,544,832 → 1,521,402 |

Net reduction is **23,430 tokens: 0.75% of all attempts; 0.89% of review**. Eighty mapping proposals are rejected because they do not reduce tokens. Of the remaining 393 unchanged attempts, 298 are outside review and 95 produce no safe overlap mapping. This is smaller than the earlier S2 prototype estimate; it preserves original refs/spans and counts the actual source table and slicing guidance.

Introduced descriptors/guidance, excluding literal block text, have a standalone JSON count of 53,923 tokens across all 311 proposals and 40,115 across the 231 selected mappings. These counts are explicitly **nonadditive** because tokenizer boundaries/context differ; all metadata is already included in the net whole-message comparison. Mapping/validation/tokenization replay took 25.078125 CPU seconds / 27.418609 wall seconds on this machine, including historical I/O; it is not an estimate of incremental runtime overhead. Independent replay confirmed exactly the same totals and row digest `15137bfd5712f008ab5f173273d7cbaf9b80b1c59ce5b80a603d138ef7263724`.

These are local tokenizer counts, separate from provider-reported input. Historical 3 unknown billing attempts remain unknown; the local full-attempt total includes their inputs. No output, provider cost, cached-token ratio, semantic verdict or request count is altered or claimed to improve. Realized requests saved = 0.

Named regressions preserve every original displayed byte/ref/attribution:

| Query case / candidate case | Review attempts | Selected mappings | Tokens before → after |
| --- | ---: | ---: | ---: |
| `053591.txt` / `030760.txt`, nested source | 4 | 0 | 28,184 → 28,184 |
| `053591.txt` / `086229.txt`, shared quotation | 4 | 4 | 22,911 → 22,555 |
| `053591.txt` / `045501.txt`, repeated release | 13 | 0 | 82,356 → 82,356 |
| `024310.txt` / `064454.txt`, historical omission | 6 | 0 | 30,358 → 30,358 |

The inherited actual-final-wire 64-scope test remains **44 current + 3 historical/current union complete; 17 incomplete still blocked**. Historical actions/verdicts are retained, not rewritten. Exact preservation does not repair missing earlier context or prove a legally correct citation decision. No gold labels are added to model input.

## Offline tests and independent review

- Final production full regression: **123 tests in 38.099 seconds, 3 pre-existing missing-fixture errors, 5 skips; no new failures/errors**. The whole suite is not labeled PASS.
- Final new module after the last selected-receipt/retry additions: **9/9 PASS**, independently rerun in 3.370 seconds. M2a lifecycle **27/27 PASS**, including the 64 historical scopes.
- The 3 errors remain missing historical `case.json` for `Q22_032817`, `Q49_087624`, `Q47_018712` in `test_real_source_examples_preserve_union_hashes_and_original_provenance`; the M2a report already reproduced them on M1. The 5 skips remain old tokenizer-path/pilot/corpus assets. No fabricated replacement fixtures or edits to sealed data.
- New tests cover identical/contained/chained/disjoint intervals, multibyte UTF-8, distinct roles and attribution, source/hash/version separation, conflicting overlap, missing hash, repeated ref, collisions, forged ref, bad offsets, truncated/padded/modified block and renderer/no-token-gain fallback. Rebound manifest/payload hashes still cannot make corrupted block text pass recomputation.
- Actual Engine fixture paths select the grouped form for normal and forced frozen fallback: preview, single admission, receipt, reopen before commit, commit and reopen after commit. Baseline and grouped form have exactly equal expanded payload/schema, final context and request/action/retry counters for the same action. A crash before receipt retains in-flight state and creates no delivery. Selected bound-proof fixtures reject error/unknown/no-response/failed-schema/stale request/revision and preserve the failed receipt across a separately bound retry. Retry proof checks are fixtures, not provider retry execution.
- Independent checks additionally exercised real `InputPolicy` `compact_catalog_v2` rendering on 311 historical proposals with consistent frozen payloads, and 10,000 seeded randomized interval cases (8,440 mapping opportunities), all exact roundtrip/ordered-visible-ref checks passing. Two mixed list/tuple sorting bugs found during review were fixed before final acceptance.

These checks establish representation/lifecycle invariants, not live model behavior or COLIEE precision/recall/F1.

## Actual prepare costs and preservation of M1/M2a

[Script](prepare_benchmark.py) freezes **M2a `_fit_review_payload` from `e6a5a15`**, retaining the same current Engine.prepare and surrounding unchanged lifecycle helpers. The same fixture compiler adds candidate overlap in both arms. This avoids mistakenly using the old M1-prepare benchmark as the M2b.1 baseline. [36 raw samples](PREPARE_BENCHMARK.json), 3 repeats, medians below for admitted prepare:

| Fixture | Fits | Tokenizer calls | JSON serializations | Input tokens | CPU ms | Wall ms |
| --- | --- | --- | --- | --- | --- | --- |
| Small partial | 1 → 1 | 1 → 1 | 59 → 59 | 1734 → 1734 | 78.125 → 78.125 | 77.570 → 89.997 |
| Full requested scope + overlap | 2 → 2 | 2 → 4 | 94 → 96 | 3290 → 2979 | 125.000 → 156.250 | 120.394 → 167.888 |
| Same + 535 synthetic history entries | 2 → 2 | 2 → 4 | 94 → 96 | 3290 → 2979 | 140.625 → 140.625 | 137.645 → 161.860 |

All 36 samples retain **0 historical payload deepcopies**, 0 preview budget checks, 2 admission budget checks, preview request usage delta 0 and admitted delta 1. Mapping adds bounded current-payload copying/validation and tokenization, not a CPU optimization. The separate small literal fixture measured 1093 → 859 JSON tokens with all 3 refs reconstructed; its sub-tick CPU reading of 0 ms is not meaningful.

Limits: tiny durable fixture with supplemental in-memory synthetic history, JSON payload+schema tokenizer proxy rather than the production chat template, baseline before treatment, preview before admission, instrumentation/tracemalloc/cache effects and Windows CPU timer granularity. Added overlap is a controlled fixture, not newly obtained historical evidence. No claim of production-sized CPU/latency improvement is made.

## Reproduction and AG handoff

From this isolated checkout, use the repository venv:

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $python -B -m unittest -v pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_dedup
& $python -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_dedup pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet pipeline_v2.experiments.context_manager_v2.tests.test_evidence_continuity pipeline_v2.experiments.context_manager_v2.tests.test_passage_review pipeline_v2.experiments.context_manager_v2.tests.test_merged_hardening pipeline_v2.experiments.context_manager_v2.tests.test_recovery_contract_regressions pipeline_v2.experiments.context_manager_v2.tests.test_review_budget_view
& $python -B pipeline_v2/reviews/cm4_review_efficiency_m2b1/replay.py
& $python -B pipeline_v2/reviews/cm4_review_efficiency_m2b1/prepare_benchmark.py
git -c core.whitespace=cr-at-eol diff --check e6a5a15
```

Historical replay additionally needs the existing main-local `cm4_single_review_audit_20261215/SCRIPTS/audit_common.py`, pinned tokenizer/template and the two original E1 run directories recorded in that audit. It fails rather than synthesizing absent assets. The CR-at-EOL setting preserves the pre-existing byte-exact CRLF engine source under `pipeline_v2/** -text`.

No new operational CLI/flag is needed; model representation selection occurs inside review fitting. AG retains campaign selection/preparation, pinning, seal, migration/resume, inference, deploy and monitoring under the [runbook](../../docs/CM4_AG_RUNBOOK.md). A later authorized run can be inspected using `python -B -m pipeline_v2.run status --run <AG_RUN_NAME>`; choose and verify that run separately. Do not resume an old pinned campaign using edited pins or this checkout implicitly.

No real campaign selected/prepared/sealed/migrated/resumed, no inference/deploy/Qdrant writes. New provider/helper requests, retries, error/unknown attempts, charged input/output tokens, cost and remote latency: **0**. Synthetic test/benchmark usage is explicitly separate; historical failed/retry/unknown costs remain in their original artifacts. No M2b.2, M2c, M3, batching/profile, query case context reduction, model/chunk/reranker/cap/budget or verdict-policy change.

Commit/push: recorded by the final delivery in this branch; no main merge or force push.
