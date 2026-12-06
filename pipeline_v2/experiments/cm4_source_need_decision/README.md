# Source need decision policy

`source_need_decision_v1` is an explicit InputPolicy/registry option. The default
`legacy_v1` preserves existing prompt outputs and host semantics. New guidance
distinguishes source-need existence, search sufficiency and later candidate
confirmation. It adds no prompt examples, required schema fields, semantic
regex, host fallback, retrieval branch or candidate judge. Missing identifiers
are distinguished from missing, obtainable source context. `live.py` and the
native worker consume the optional session option; current configured defaults
are unchanged. A fresh sealed namespace is required to opt in.

The stage1 experiment freezes12 source packets × baseline/decision =24
generations plus one runtime inspection, with Qwen3.8 only. Both arms use the
same actual Engine native survey schema, full offered action set and
compact_catalog_v2 rendering. A fixture-only Engine subclass fixes initial
delivery to the declared byte window using native fitting; physical paragraph
metadata stays intact. Preparation rejects window drift or hidden bytes in
common focal metadata. This is a controlled single-action source-survey
fixture, not a full-case replay. References/categories never enter prompts.

Successful assessment actions are dispatched through the actual native Engine;
reports retain proposed decisions and effective source-gate state separately.
Read/skip/closure actions are reported as alternatives; they are not executed
to fabricate a context-reading sequence. The optional16-call sequence stage is
`NOT_READY_REQUIRES_STAGE1_REVIEW`, with zero admitted calls.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_source_need_decision prepare --packets PACKETS.json --configuration BOUND_CONFIGURATION.json --run-id source-need-RUN --output NEW_DIR
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_source_need_decision validate --plan NEW_DIR/PLAN.json
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_source_need_decision run --plan NEW_DIR/PLAN.json --journal cache/source-need-RUN --output stage1.json
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_source_need_decision evaluate --plan NEW_DIR/PLAN.json --journal cache/source-need-RUN --output evaluated.json
```

Use the dated AG review package for the actual sealed run. Validation/dry-run
make zero RPC. Execution reads the existing owner store without creating it;
an active global owner blocks starts and resumes. Shared once-effect fences
retain admissions/call IDs/raw/receipts; uncertain submission cannot be resent,
invalid cells remain charged, and no automatic retry/reset is admitted. No
embedding, reranker, deployment or corpus retrieval runs in stage1.

The report exports paired `review_tasks`, raw proposal, effective host state,
native feedback/errors, known token/latency floor and unknown usage counts.
Runtime startup/VRAM is separate from generation latency; billed GPU time and
money remain unknown. Manual review follows the dated rubric. Agreement with a
reviewer hypothesis is not gold or proof of a citation relationship. Correlated
windows and twelve single actions do not establish general COLIEE quality.
