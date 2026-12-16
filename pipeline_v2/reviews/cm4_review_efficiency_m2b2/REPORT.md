# M2b.2 — query case context by need

**BLOCKED_PROVENANCE · 16 December 2026, 09:40 ICT.** The user authorized M2b.2 from the review-efficiency plan on main (`06d42a2`), superseding the previous stop after M2b.1 only for this milestone. Isolated branch `codex/review-efficiency-m2b2` starts at exact M2b.1 `def38da9ae3e5ec0726c24ac782bd14f8cb54710`. Main, earlier branches, sealed snapshots and operational runs are unchanged.

**The runtime context-pruning optimization is not implemented.** The existing source contracts do not establish that any writer row belongs exclusively to another need while being unnecessary as lead-in, antecedent, attribution, nested citation, shared evidence or pending evidence for the active need. The plan explicitly requires keeping unclear context. Implementer, independent reviewer and Main reached the same conclusion from producer code and historical artifacts. This delivery contains a reproducible negative audit and regression guards, with zero runtime production changes.

## Scope and acceptance decision

The authorized M2b.2 rule in `CM4_REVIEW_EFFICIENCY_CODEX.md` section 6 is: only remove writer rows whose source relationship proves exclusive ownership by a different need; preserve the original writer snapshot and all active/shared/pending/unclear evidence. It prohibits choosing by source label, byte-neighborhood heuristic or first rows. The earlier S3/R1/R2 token estimates use a broader context-selection heuristic and do not supply that proof.

A safe positive implementation would require an existing trusted dependency relation that is sufficiently complete to rule out active need dependencies. No such relation was found. Merely adding an unused selector that returns all rows, inventing a new `exclusive_to_need` field, or treating a new hash as proof of semantic independence would not satisfy the requested optimization. No such runtime scaffolding was added. **Rows removed = 0; M2b.2 token/request savings = 0.** This is the consequence of retaining the unchanged runtime, not a tokenizer measurement demonstrating an optimization.

## Producer/consumer evidence on the exact checkout

- [shared_query_source_context.freeze](../../experiments/context_manager_v2/shared_query_source_context.py#L15) copies all received query case rows supplied by the writer. `origin_need_id`, target span and target supports bind the entire snapshot to an accepted search query. They are not per-row exclusive ownership declarations. `validate` checks snapshot fingerprint and literal source bytes; those checks do not certify independence between needs.
- [compact_survey/runtime.py](../../experiments/context_manager_v2/compact_survey/runtime.py#L424) constructs one `literal_rows` list from all admitted writer excerpts, then freezes the **same list for every search-needed decision** in that response. `source_unit_id` identifies a source unit, not its complete set of semantic dependencies. The normal `capture` producer likewise preserves actual writer visibility without recording negative dependencies.
- [source_gate support schema](../../experiments/context_manager_v2/source_gate.py#L222) allows up to four model-selected supports. [common_validation.validate_needs_list](../../experiments/context_manager_v2/compact_survey/common_validation.py#L196) validates membership, primary coverage, anchors and budgets; uniqueness for null-anchor handling is not an exhaustive lead-in/antecedent/attribution relation. Empty supports therefore do not prove the absence of other supporting context.
- [passage_review normal inclusion](../../experiments/context_manager_v2/passage_review.py#L641) and [frozen identity inclusion](../../experiments/context_manager_v2/passage_review.py#L415) both retain the writer snapshot through `shared_query_source_context.include`. Frozen packet identity checks its original `context_id`. No consumer can convert a disjoint other-need anchor or a label into the missing exclusivity proof. Replacing or shrinking that snapshot would also violate the existing binding.

A concrete counterexample is a row containing an earlier court's attribution immediately before the active quotation. That row may also contain the primary anchor of another need. Its positive membership in that other need and nonintersection with the active anchor do not make it irrelevant to the active quotation. The new fixture makes that ambiguity explicit; it is not substituted for historical data.

## Historical read-only audit

[Audit script](audit.py), [raw measured inventory](PROVENANCE_AUDIT.json). Reads only the existing two E1 runs for `024310.txt` and `053591.txt`, using the manifest attached to each physical attempt. It traverses only state already present in that review manifest, scanning both `source_gate` and `source_gate_searches`, validates every encountered frozen context, and deduplicates by `context_id`. It never uses a later decision or later request to justify an earlier removal.

| Inventory | Count |
| --- | ---: |
| Physical attempts / review attempts | 704 / 406 |
| Unique logical manifests / review manifests | 701 / 404 |
| Unique writer snapshots | 21 |
| Writer row occurrences across those snapshots | 324 |
| Distinct writer source refs | 54 |
| Exact writer batches shared by multiple origin needs | 4 |

The four exact writer batches are associated with **3, 3, 6 and 9 origin needs**. Across all 324 row occurrences, row fields are only `case_id`, `provenance`, `ref`, `source_hash`, `span_bytes`, `text`, `text_sha256`; provenance fields are only `extraction_method`, `readonly`, `source_unit_id`. They contain no closed dependency relation or per-row exclusive need proof. Snapshot inventory digest: `8af02a17219f66360cf18ca6dedb41459ead2bb34059d28f71851934acea2cf4`.

The inventory is MEASURED. The conclusion of zero justified exclusions is an independent **producer-contract review**, not a semantic classifier inferred solely from missing field names. The script records that distinction and fails on changed field inventory or incomplete attempt/manifest counts rather than silently treating missing artifacts as efficiency. Last local audit: 8.78125 CPU seconds / 8.820187 wall seconds, including file I/O and repeated snapshot validation; these are offline audit costs, with no added runtime latency.

The named historical cases remain unmodified: `053591.txt` / `030760.txt` (4 review attempts), `086229.txt` (4), `045501.txt` (13), and `024310.txt` / `064454.txt` (6). The audit retains their full IDs and source paths in the reproducible inventory/examples. No rows are removed and no gold labels are used in prompts.

The M2b.1 replay and its token reduction remain recorded in its original report; they are not new M2b.2 savings. With unchanged production code, there is no new prompt/window/schema/menu/coverage/admission change to benchmark. The inherited 64-scope lifecycle regression still preserves **44 current + 3 historical/current union complete; 17 incomplete blocked**.

## Tests and review

Only [tests/test_review_query_context.py](../../experiments/context_manager_v2/tests/test_review_query_context.py) was added to the runtime package. It guards conservative retention against apparent other-need membership, disjoint anchors, empty supports, row order, source-unit IDs and labels. It checks source snapshot immutability and retention of literal attribution/antecedent/nested/unclear material. An actual Engine fixture traverses normal review and frozen identity review, final-wire visible refs, valid receipt, unresolved conclusion commit and reopen while preserving the writer context binding.

The synthetic `pending_context` and `shared_source_refs` keys in one counterexample are illustrative inputs, not fields consumed by current pending machinery. That test asserts retention, not a new pending-selection algorithm. Actual pending lifecycle behavior remains covered by the existing M2a tests. The fixture suite does not establish a safe positive exclusion rule or citation quality.

- Main final new module: **4/4 PASS**, 1.211 seconds.
- Independent final new module: **4/4 PASS**, 1.428 seconds.
- Independent combined regression: **132 tests in 32.044 seconds, 3 pre-existing missing historical fixture errors, 6 skips, no new failures/errors**. This is not a full-suite PASS.
- The three errors are the same missing `case.json` fixtures for `Q22_032817`, `Q49_087624`, `Q47_018712`, already reproduced on M1 in the M2a report. The six skips are the five previously documented tokenizer/pilot/corpus skips plus the existing shared-context historical export test. No replacement historical assets were fabricated.

## What is needed before positive M2b.2 pruning

A future design must identify a trustworthy producer of source-bound row-to-need dependency relations, including the conditions under which that relation is complete. It must preserve the active anchor, supports, lead-in, antecedent, attribution, nested citation, shared evidence, pending reads and unknown context. Ownership alone or a model-inferred flag is insufficient; a fingerprint only protects that declaration's integrity.

The relation and its validity must be bound to source case/hash/version/spans, original writer snapshot, need identity and revision. Review must project from the immutable original rather than editing the sealed snapshot. Final payload delivery and commit must still be checked through the actual retained bytes. Missing, stale or incomplete dependency evidence must preserve the entire affected context. Required follow-up scope includes the actual relation producer and its validation, then normal/frozen projection/commit tests; none is silently added in this delivery. A heuristic context selection with compensating reads is the separate M2b.3 decision in the plan, not an implementation of strict M2b.2.

## Reproduction and operational handoff

From this isolated checkout:

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $python -B pipeline_v2/reviews/cm4_review_efficiency_m2b2/audit.py --history-root '<EXISTING_HISTORY_CHECKOUT>'
& $python -B -m unittest -v pipeline_v2.experiments.context_manager_v2.tests.test_review_query_context
& $python -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_review_query_context pipeline_v2.experiments.context_manager_v2.tests.test_shared_query_source_context pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_dedup pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet pipeline_v2.experiments.context_manager_v2.tests.test_evidence_continuity pipeline_v2.experiments.context_manager_v2.tests.test_passage_review pipeline_v2.experiments.context_manager_v2.tests.test_merged_hardening pipeline_v2.experiments.context_manager_v2.tests.test_recovery_contract_regressions pipeline_v2.experiments.context_manager_v2.tests.test_review_budget_view
git -c core.whitespace=cr-at-eol diff --check def38da
```

The default audit history checkout is `C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval`. It requires the two recorded existing E1 run directories; do not create or rerun campaigns to fill missing artifacts. Audit CLI only reads local history and prints JSON; it does not prepare or resume a campaign.

There is no runtime release, new runtime flag or campaign migration to hand to AG. [Operational ownership](../../docs/CM4_AG_RUNBOOK.md) and [monitoring](../../docs/CM4_AG_MONITORING.md) stay with AG under separately authorized scope. No query case selection, campaign preparation, pins, READY/seal, migration/resume, inference/deploy or Qdrant write occurred. New provider/helper calls, charged input/output tokens, retries, failed/unknown requests, remote latency and cost are all zero. Fixture request/token usage is simulated and separate from billed usage. Historical usage and unknown costs remain intact. No M2c/M3 or model/chunk/reranker/cap/verdict change.

Commit/push identity is given in final delivery. This branch contains only tests, offline audit artifacts and the CM4 status/report; no main merge or force push. **Stop with M2b.2 BLOCKED_PROVENANCE.**
