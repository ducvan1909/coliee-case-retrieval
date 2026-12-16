# M2c.1 — exact review instruction deduplication

**LOCAL ACCEPTED WITH PRE-EXISTING ASSET LIMITATIONS · 16 December 2026, 09:55 ICT.** Branch `codex/review-efficiency-m2c1`, exact user-specified base `ac2bca2f685608e2e6273e93a67aa4ed6f384cfc`. Implements only M2c.1 from section 6 of the plan read on main at `06d42a2`. The new user authorization supersedes the previous stop for this milestone. M2b.2 remains BLOCKED_PROVENANCE; query case context is not pruned. No main merge, campaign preparation, inference or deployment.

## Implemented whitelist and preservation proof

Production changes are limited to `prompt_profiles.py` (+13 lines) and `input_compaction.py` (+29). They remove only three mechanically verified duplicates:

| Removed copy | Eligibility and retained authority |
| --- | --- |
| Second controller-title sentence | Only the two known `citation_v2` review templates, starting with the exact title and containing exactly two copies. The first title remains; every other byte of CORE, citation instructions and citation-scope guidance stays. |
| `last_action_feedback.guidance` | Only `candidate_review`, `identity_only` or `candidate_list`, and only when the nonempty guidance equals the **entire selected instructions string** or an **entire retained tool description**. Tool descriptions and choices stay. |
| `m6.source_survey.label` | Only those same phases, with explicit `policy=model_controlled_v1`, `phase=retrieval`, and the exact label `RETRIEVAL PHASE`. The explicit phase/policy remain. |

Arbitrary substring matching is deliberately excluded. A standalone directive appearing inside a quotation or negation is not an equivalent instruction. Final tests preserve such guidance. The initial broader substring condition was identified during Main/reviewer semantic review and tightened before commit.

The final payload projection runs in `InputPolicy.prepare` **after** phase selection, source-need guidance, recovery/batch/progress classification and supplements, immediately before the existing exact freeze/count. All original phase classifiers still read the original payload. Keeping `source_survey.policy` and phase makes the second M2b.1 policy pass idempotent. Unknown/full/custom phases retain their payload and custom instructions; citation-v1 and legacy template text stays intact. A whole-field feedback duplicate can still be removed from a recognized legacy review phase while its full content remains in the tool or instructions.

Substantive survey state remains: phase, coverage, partial scope, completion, revision, counts, pending and uncertainty. No other Phase 1 field was proven redundant enough to remove. Source labels/attribution, excerpts, hashes/offsets/provenance, refs/aliases, menus/tool descriptions, schema/enums, output contract and host validators are unchanged. No M2c.2 schema compaction, ref shortening or context-selection heuristic was introduced. Normal fit/search order, admission, receipt, ledger and budget policies are unchanged; current rendering still enforces the exact token cap. A smaller prompt may naturally fit a previously larger window under the existing search, so fixed-window results below do not assert identical window selection for every possible live state.

Consumer review covered InputPolicy phase/recovery consumers, normal/frozen passage review, compact descriptors, restore/commit and tracked-source guidance consumers. The legacy `replay_fit.verify_assessed_navigation` requires its unique assessed-feedback guidance; that path is full/legacy or has distinct text, so it is preserved. No validator is bypassed.

## Versioning and frozen request binding

Known citation-v2 registries carry `-review-title-dedup-v1`; `InputPolicy.fingerprint` additionally binds `cm4-review-instructions-v1` for the model payload projection. Fingerprints intentionally change even where a full/custom prompt's bytes remain identical. Old citation-v2 frozen registries are rejected by the normal expected-registry check. Past request specs/snapshots/pins are not edited or migrated. New request specs bind their actual reduced instructions/body/schema and are verified through the existing transport path.

Standalone pinned tokenizer counts for the affected default citation-v2 templates: candidate review **671 → 659**, identity-only **604 → 592**. Default source-survey template remains **361**, with its original SHA-256 `611e421fe4024398126221a91ccc8f85c9be2089c770b8d789bed2ede9b1e2b5`. Those are template-only counts; whole-message replay is separate below.

## Fixed-window historical replay

[Reproducible script](replay.py), [raw result](REPLAY.json). **REPLAYED** over all 704 physical attempts, including retries and unknown billing, using original instructions and matching manifest specs, literal wire bytes and canonical excerpts. The baseline loads frozen `prompt_profiles.py` from exact `ac2bca2`; its token totals include M2b.1's existing positive gate. Known complete old registry templates are mapped to their new versions, preserving appended recovery/progress text exactly. All 605 relevant prefixes match known templates; 99 full/nonreview requests stay unchanged. Canonical JSON serialization is checked byte for byte, avoiding formatting-only savings.

Both tokenizer and chat-template hashes are verified: `0997f410c57a1f4e53b09e4be8f4a172d90edd9564368fb0847030937229b9f3` and `af16f654968d47d09a6c604e00370b12dbc21f76456f59c9e98b82e84d9f6375`.

| Scope | Attempts | Local input tokens before → after |
| --- | ---: | ---: |
| Entire workload, base already includes M2b.1 | 704 | 3,101,238 → 3,091,734 |
| Affected requests | 605 | 2,650,891 → 2,641,387 |
| Candidate-list navigation | 263 | 413,572 → 411,205 |
| Candidate-review profile | 337 | 2,216,384 → 2,209,307 |
| Identity-only profile | 5 | 20,935 → 20,875 |
| Full fallback/custom | 64 | 364,292 → 364,292 |
| Permit selection | 24 | 64,130 → 64,130 |
| E1 survey | 11 | 21,925 → 21,925 |

Incremental M2c.1 reduction: **9,504 tokens, 0.306% of this baseline**. The instructions-only counterfactual reduces 4,104 tokens (342 duplicated titles); the payload-only counterfactual reduces 5,400 (600 duplicate survey labels). No historical feedback guidance qualifies. These counterfactuals use the same baseline; their deltas happen to sum to the combined result on this workload, not a general rule for combining optimizations.

M2b.1's selected mapping count remains **231 → 231**; replay explicitly recomputes both gates and verifies the final representation agrees with the fixed baseline selection. All final excerpts, visible refs, phase classification, action/schema fields and non-whitelisted payload data are equal. The original unoptimized historical workload counted 3,124,668 local input tokens; combined M2b.1 plus M2c.1 replay gives 3,091,734 (32,934 fewer, approximately 1.05%). M2b.2 contributes zero.

Named query case / candidate case requests remain with identical evidence: `024310.txt` / `064454.txt`, 30,358 → 30,232 tokens; `053591.txt` / `045501.txt`, 82,356 → 82,188; / `086229.txt`, 22,555 → 22,480; / `030760.txt`, 28,184 → 28,121. No gold enters the prompt. The 64-scope lifecycle classification still preserves **44 current + 3 historical/current union complete; 17 missing blocked**.

Independent replay matched digest `98094def0dcf39574d6913cf858412bc845dbc6c2af44b00af1e438ac12efd8b`. After narrowing the feedback predicate, the independent reviewer scanned all 704 attempts and confirmed zero matches for both old and final predicates, proving no historical output/token total changed. The raw full replay took 67.015625 CPU seconds / 68.483468 wall seconds including I/O and multiple counterfactual tokenizations, not incremental runtime overhead.

These are local tokenizer measurements, separate from provider input/charged cost. All 3 historical unknown billing attempts remain included locally and unknown for billing. Output and request count are unchanged; realized requests saved = 0. No live cache behavior, provider cost, model choices or COLIEE precision/recall/F1 was measured. The reduction is materially smaller than the broader S5 prototype estimate because only proven exact duplicates are removed.

## Tests, cost and limitations

Independent 15-module regression: **152 tests in 37.135 seconds, 3 pre-existing fixture errors, 6 skips; no new failure/error**. After the final whole-field predicate change, **16 affected tests PASS in 3.483 seconds**, with no full-suite repeat. The final cap assertion added no production code; Main subsequently ran the final new module **6/6 PASS in 2.690 seconds**. Do not label the complete regression PASS.

The 3 suite errors are the same historical `case.json` assets `Q22_032817`, `Q49_087624`, `Q47_018712`, already reproduced on M1. Six skips remain the previously documented tokenizer/pilot/corpus/shared-history exports. An additional targeted source-survey module ran **3/3 PASS**. The supplemental `test_shared_catalog_aliasing` is blocked in setUpClass by the missing old `cache/tokenizers/qwen36_27b_fp8/tokenizer.json`; its two methods do not run. Main reproduced that same setup failure on untouched `ac2bca2`. It is reported separately from the 152-test suite; no fake or mismatched tokenizer was substituted.

New tests cover exact and near duplicates, quotation/negation counterexamples, unknown labels/phases, idempotence, preservation of CORE/citation/scope clauses, and **18 real frozen-transport paths** (3 catalog profiles × 2 instruction profiles × 3 review modes). They verify original inputs/schema are detached, final spec matches actual serialized input, recovery/progress supplements survive, and `tokens - 1` rejects the request. The transport tests use a tiny deterministic tokenizer for contract checks; production-sized token measurements use the separately pinned counter above.

Actual Engine tests inject a known duplicate and label so the projection demonstrably activates, compare baseline and reduced normal/frozen-fallback outputs, then process receipt, reopen before commit and commit. Canonical rows, schema, visibility-covered keys, context and request/action/retry counters agree after the same action. Lifecycle receipts are from isolated fixtures; operational state is untouched.

[Prepare benchmark](prepare_benchmark.py), [36 raw samples](PREPARE_BENCHMARK.json), 3 repeats per scenario/mode/admission. This compares frozen **ac2bca2 InputPolicy** with final M2c.1 using the same actual Engine, M2b.1 gate and local pure freeze/token proxy. It uses the pinned production tokenizer/chat template, default legacy contract matching the Engine fixture, and the same injected duplicate guidance/label/overlap in both arms. Admitted-prepare medians:

| Fixture | Fits | Tokenizer calls | JSON calls | Tokens | CPU ms | Wall ms |
| --- | --- | --- | --- | --- | --- | --- |
| Small partial | 1 → 1 | 1 → 1 | 60 → 60 | 1419 → 1419 | 78.125 → 78.125 | 78.308 → 81.140 |
| Full scope + overlap | 2 → 2 | 4 → 4 | 100 → 100 | 2432 → 2389 | 156.250 → 171.875 | 158.148 → 166.621 |
| Same + 535 synthetic history entries | 2 → 2 | 4 → 4 | 100 → 100 | 2432 → 2389 | 203.125 → 171.875 | 190.351 → 175.975 |

All samples preserve **0 historical payload deepcopies**, 0 preview budget checks, 2 admitted budget checks, preview usage delta 0 and admission delta 1. There is no demonstrated CPU improvement. Extra current-payload copying is bounded; no extra fit/count/admission is introduced. Limits include tiny durable fixtures, supplemental synthetic in-memory history, baseline first, preview before admission, instrumentation/tracemalloc/cache/external-load effects and Windows CPU granularity. The final benchmark ran separately from the heavy replay. Its pure local freeze proxy is not a provider call or full production transport-spec verification; the separate frozen-transport tests check that contract.

Two initial offline replay checks failed before accepted measurement: the audit first compared deletion of the wrong title occurrence, then assumed an E1 survey had top-level excerpts. Both audit assertions were corrected; production was unaffected. Partial failed-audit token/CPU totals were not captured and are unknown; no provider/helper request or billed token/cost occurred in them. They are not counted as savings.

## Reproduction and AG handoff

From this isolated checkout:

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $python -B -m unittest -v pipeline_v2.experiments.context_manager_v2.tests.test_review_instructions
$modules = @(
  'pipeline_v2.experiments.context_manager_v2.tests.test_review_instructions',
  'pipeline_v2.experiments.context_manager_v2.tests.test_prompt_profiles',
  'pipeline_v2.experiments.context_manager_v2.tests.test_catalog_descriptor',
  'pipeline_v2.experiments.context_manager_v2.tests.test_model_view',
  'pipeline_v2.experiments.context_manager_v2.tests.test_current_catalog',
  'pipeline_v2.experiments.context_manager_v2.tests.test_review_query_context',
  'pipeline_v2.experiments.context_manager_v2.tests.test_shared_query_source_context',
  'pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_dedup',
  'pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle',
  'pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet',
  'pipeline_v2.experiments.context_manager_v2.tests.test_evidence_continuity',
  'pipeline_v2.experiments.context_manager_v2.tests.test_passage_review',
  'pipeline_v2.experiments.context_manager_v2.tests.test_merged_hardening',
  'pipeline_v2.experiments.context_manager_v2.tests.test_recovery_contract_regressions',
  'pipeline_v2.experiments.context_manager_v2.tests.test_review_budget_view'
)
& $python -B -m unittest @modules
& $python -B pipeline_v2/reviews/cm4_review_efficiency_m2c1/replay.py
& $python -B pipeline_v2/reviews/cm4_review_efficiency_m2c1/prepare_benchmark.py
git -c core.whitespace=cr-at-eol diff --check ac2bca2
```

Replay/benchmark additionally require the existing main-local `cm4_single_review_audit_20261215/SCRIPTS/audit_common.py`, pinned Qwen assets and original two E1 histories. Neither script prepares a campaign or invokes a provider; missing evidence fails rather than creating new runs.

No new operational CLI/profile/flag is required. AG retains campaign selection, configuration/pins, prepare/seal, migration/resume, inference/deploy and monitoring under the [runbook](../../docs/CM4_AG_RUNBOOK.md) and [monitoring procedure](../../docs/CM4_AG_MONITORING.md). Use separately authorized preparation for the changed code/registry fingerprints; do not edit old pins or silently resume a sealed run with this runtime. Read-only operational CLI example when AG has chosen a run: `python -B -m pipeline_v2.run status --run <AG_RUN_NAME>`.

New provider/helper requests, charged input/output tokens, retries, error/unknown attempts, remote latency and cost are all **0**. Fixture admissions and token usage are simulated and separate from billing; historical usage/unknowns remain intact. No campaign/query selection, prepare/READY/seal, migration/resume, inference/deploy or Qdrant write occurred. No M2c.2/M2c.3/M3, model/chunk/reranker/cap/guard/verdict or writer-context change. **Stop after M2c.1.** Commit/push identity is recorded in final delivery; no main merge or force push.
