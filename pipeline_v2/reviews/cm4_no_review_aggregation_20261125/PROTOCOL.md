# Offline aggregation diagnostic — 25/11/2026

Authorized scope: compare global max reranker score with reciprocal-rank
aggregation on the completed reason-only/dual run for `021095.txt`; inspect a
few top non-gold results against original A/B text. No inference/deployment,
new retrieval, changed reranker instruction, source edits or runtime changes.

Input run: `cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125`.
Input prediction freeze:
`pipeline_v2/reviews/cm4_no_review_20261125/eval-20261125-182822088-freeze.json`.
Verify every frozen JSON artifact before analysis. Original run and historical
reports remain unchanged; write all new outputs under this review folder.

## Fixed comparison

- Modes: `single` and `dual`, using their existing scored passage results.
- Candidate support: **all scored passages** in each mode, no per-permit top-5
  truncation. Case score within a need is max passage reranker score.
- Baseline `global_max`: max case score across all needs.
- Candidate `need_rrf`: sum `1/(60 + rank)` across mechanically distinct need
  groups. Higher score wins. Missing case contributes zero, not a negative
  relevance label.
- Mechanical grouping only: identical locked source query + source hash, or
  overlap explicitly recorded in existing accepted group membership. Union
  repeated permits inside a group and take one max score per case; rank that
  group's cases once. Do not group different needs merely because their model
  reasons match. No gold-driven or semantic grouping.
- Per-group equal raw case scores receive the same competition rank; no
  arbitrary case-ID bonus in RRF. Final ties use ascending case ID for a fixed
  deterministic output. Report boundary tie size and possible min/max TP
  within the tie as evaluation diagnostics; never pick tied gold first.
- Fixed global K: **5, 10, 20**. Do not select K from this case's five gold
  labels. Report precision, recall, F1, found/missed gold and every gold rank.
- Gold is read only in an explicit scoring stage after configuration and
  rankings are sealed. **This case's gold is already exposed in the chat**:
  stage separation enables reproducibility, not a claim of blind evaluation.

## False-positive inspection

Choose the highest ranked non-gold case for each mode/method, deduplicate case
IDs for reading, and inspect the strongest recorded contribution. Preserve A
primary/source query, model reason, B winning passage and nearby text/header
with full source hash and exact UTF-8 byte spans. Distinguish outside-gold
status from a verified semantic negative; similarity, repeated quotation and
missing identity bridge are observations, not proof that B cannot be cited
elsewhere in A. Do not use audit conclusions to rerank this same experiment.

## Interpretation and limits

RRF across different needs is an experimental aggregation heuristic, not
calibrated citation probability. Repeated legal topics can dominate even after
exact dedup, while a real authority mentioned in one need may lose to generic
cases. No new method/constant/threshold is added after viewing these results.
The comparison is a one-case discovery diagnostic; selection for broader use
requires fixed rules evaluated on other eligible cases under the repository's
exposure/split policy. Count zero new provider calls and report offline cost
separately from historical inference cost.
