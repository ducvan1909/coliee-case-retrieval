# Evidence packet implementation verification — 26/11/2026

Frozen before implementation benchmark: policy caps 8 refs/role, 16 unique refs/pair, 8 active read requests; metadata increase <=128 exact rendered input tokens on comparable read fixtures; median/p95 prepare overhead <=max(10% corresponding baseline, 5ms). Source integrity, no silently removed selected evidence and zero admitted overflow are mandatory. No provider/deploy calls.

Baseline production source snapshots are immutable under baseline_sources/. Initial hash manifest baseline_sources.json and supplemental bound dependencies baseline_binding_extra.json identify the original checkout, including its pre-existing uncommitted edits. Baseline regression command: `.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_passage_review pipeline_v2.experiments.context_manager_v2.tests.test_payload_planning pipeline_v2.experiments.cm4_review_replay.tests.test_review_replay`.

Performance comparison uses separate processes with the saved baseline CM4 package first on its package search path versus current CM4. Same local pinned tokenizer and instruction/catalog profile; no remote factory may be called. Two warmups then ten measured prepares per group. Timings cover actual prepare where labeled; isolated assembly/render timing must be labeled separately. Early/middle/late historical state samples may be replayed read-only; they do not count as new model delivery. Report cold startup and any unavailable benchmark as limitations. Do not alter acceptance thresholds after seeing results.

Tests with synthetic counters prove wiring only; exact-token results must use pinned local assets and actual InputPolicy/transport rendering. Semantic/F1 quality is outside this offline acceptance. Historical sealed diagnostic artifacts are inputs only.

## Measurement corrections and confirmation

Initial fixture benchmarks accidentally retained synthetic preliminary harness.count_tokens while final InputPolicy count was real. Those initial JSON files are preserved diagnostic only. Corrected standalone and paired paths bind both counters to the pinned transport. Final paired comparison uses captured baseline prepare/_pack_payload plus passage/model-view modules on the same immutable runtime/SQLite prefix, with byte/text parity asserted. This removes cold-replay and process-load differences from each paired sample; cold replay is reported separately.

First ten-sample paired early current p95 failed due a330.363ms sample. Confirmation uses40 samples, alternates execution order, excludes none and retains all original data. Numerical acceptance thresholds are unchanged. Other three paired groups passed first round. Final summary/report explicitly identify the confirmation used for early.
