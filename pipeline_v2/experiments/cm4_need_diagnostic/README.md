# Need diagnostic

Isolated operational diagnosis for Qwen3.8-27B-FP8. This module never changes
production survey behavior or historical artifacts. Model calls are explicitly
run by AG; preparation, validation, decoder audit and report are local.

Four frozen source packets run N (original visible context), C (expanded
context), S (fixed reviewer source-selection hypothesis), and U (independent
understanding task), at most two repetitions. N/C share the diagnostic prompt
and schema structure. Selectors are reconstructed diagnostic selectors, not
native historical catalog replay. Repetitions at temperature zero measure
observed stability only. Packet target IDs, review notes and reference queries
never enter model prompts. S exposes only its fixed selection.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_need_diagnostic prepare --packets PACKETS.json --configuration BOUND_CONFIGURATION.json --run-id needdiag-RUN --output NEW_PLAN_DIR
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_need_diagnostic validate --plan NEW_PLAN_DIR/PLAN.json
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_need_diagnostic run --plan NEW_PLAN_DIR/PLAN.json --journal cache/needdiag-RUN --output controller-report.json
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_need_diagnostic retrieve --plan NEW_PLAN_DIR/PLAN.json --journal cache/needdiag-RUN --output retrieval-report.json
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_need_diagnostic report --plan NEW_PLAN_DIR/PLAN.json --journal cache/needdiag-RUN --output combined-report.json
```

Use the dated review package's `run_ag.py` and `AG_RUN.md` for the admitted run,
not the illustrative names above. It seals the complete closure of inputs.
`run --dry-run` performs validation only, with zero provider calls.
`collect`/`collect-retrieval` collect admitted effects only and never start new
effects. `run`/`retrieve` resume unfinished cells while retaining every admitted
effect. A saved call ID is always recollected; an admission without a call ID
is uncertain and cannot be resubmitted. Invalid cells retain raw replies and
receipts; independent controller cells continue. No automatic retry/reset.

Retrieval defaults to exact CPU cosine over inventory-pinned cached vectors,
without Qdrant, re-embedding corpus or loading 4GB into memory at once. New
query embeddings use the configured pinned Modal function with the same
once-effect fence. After all admitted embeddings are collected, the offline
backend can score them together in a single shard scan. `--retrieval-backend qdrant` instead requires the already restored local
collection matching the frozen corpus, verifies schema/count/compatibility
before embeddings, and uses exact production dense search. A frozen retrieval
inventory cannot switch backend. Both paths keep case/passage BM25 separate,
exclude the query case, return at most100 unique candidate cases per channel
and cap dense raw passages at4096. No reranker/final selection is run.

At most32 controller generations, one runtime inspection and56 unique query
embeddings are admitted. Unknown/invalid calls count toward cost; final report
separates controller, embedding and runtime observations. Billed GPU time and
money remain unknown unless separately collected. Manual source/semantic
review is mandatory; protocol validity and retrieved IDs do not prove the
query case cites a candidate case. References are reviewed hypotheses, not
COLIEE gold. A null target rank means absent from returned top100, not absent
from the full corpus. No recall claim is made for packets without target IDs.

Local checks:

```powershell
.\.venv\Scripts\python.exe -B -m unittest pipeline_v2.experiments.cm4_need_diagnostic.tests.test_diagnostic -v
.\.venv\Scripts\python.exe -B -m pipeline_v2.experiments.cm4_need_diagnostic.audit_decoder --plan NEW_PLAN_DIR/PLAN.json --output decoder-audit.json
```
