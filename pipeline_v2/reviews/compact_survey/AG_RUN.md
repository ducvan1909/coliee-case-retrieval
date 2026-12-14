# AG handoff — offline acceptance and operational provisioning

Status: **BLOCKED_FOR_LIVE_EXECUTION**. Codex has not created a real run, submitted inference, deployed, or contacted provider/helper services. Existing control campaigns remain under their own handoffs.

Read [CM4 current](../../docs/CM4_CURRENT.md), the [monitoring procedure](../../docs/CM4_AG_MONITORING.md) and [runbook](../../docs/CM4_AG_RUNBOOK.md). Use only this experiment checkout for E1. Never reuse a control run directory, permit, writer lock or checkpoint.

## Verified offline commands

From `C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval`:

```powershell
$e1Python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $e1Python -B -m unittest discover -s pipeline_v2/experiments/context_manager_v2/tests -p 'test_compact_survey*.py' -v
& $e1Python -B -m pipeline_v2.experiments.cm4_local_runtime --help
& $e1Python -B -m pipeline_v2.reviews.compact_survey.replay
```

The replay command requires the original local prototype, sealed corpus/navigation, pinned tokenizer assets and historical artifacts at `E:/Git/coliee-case-retrieval`. It reads those inputs and writes fresh offline evidence under this experiment's `cache/` and review directory. It uses the inherited Engine/ledger and local frozen prompt renderer; the remote factory raises if called. Replay output and synthetic tests do not measure live provider grammar, latency, price or COLIEE quality.

## Provisioning blockers

At the local check on 14 December 2026, this worktree lacks `data/task1_train_files_2026/cases/`, M2 navigation seals/data, M3 full/sparse artifacts, pinned tokenizer assets and `cache/HELPER_BINDINGS.json`. No `.env` was copied. Restore verified immutable assets according to [CODEX_HANDOFF](../../../CODEX_HANDOFF.md), preserving relative paths and hashes; resolve credentials locally through the authorized environment. Do not link back to mutable control code or control write directories. Do not commit corpus, tokenizer caches, checkpoints, credentials or model data.

Before supplying any inference command, confirm the exact experiment commit, configuration `pipeline_v2/configs/runtime/openrouter-local-compact-survey.json`, selected query cases, run pins, isolated absolute paths after resolving junctions, helper bindings, Qdrant state and preflight output. The final query case selection/campaign has not been created by this handoff. The sample manifest is documentation, not a sealed RUN/PLAN or execute permit.

## Limits and stop paths to verify against the eventual sealed plan

The experiment configuration inherits the workload's model, corpus, chunking, reranker and retrieval policy. E1 fixes source batches to 3,800 tokens, target output 720, request input 8,500/output 1,024 and context 12,288. Recovery limits are repair 2 per batch, split depth 6, context expansions 2 per unit, continuation 6 per batch. The inherited configuration has unlimited total request/token/cost and helper allowances; no finite campaign price estimate has been established. Native request retry cap is 0; durable known upstream physical retries use the inherited maximum 2. Keep failed/retried/unknown attempts in accounting.

The local configured runner uses guard `stop`, cycle 3/no-progress 6. Apply the monitoring procedure's two additional evidence checks only where appropriate; stop immediately on unknown, source/model/target mismatch or duplicate submission risk. Do not interpret action success as need–candidate case progress.

A standalone experiment query case directory must resolve beneath `cache/cm4-runs/compact-survey-<unique-id>/`; for the eventual named run use only an authorized, guarded named CLI. Logs/receipts are in `<query-case-dir>/work/native/trace.jsonl`, `<query-case-dir>/work/native/session/events.sqlite3`, `<query-case-dir>/work/native/openrouter_requests/`, `<query-case-dir>/work/helper-rpc/`, and `<query-case-dir>/work/checkpoints.jsonl`, with `STATUS.json` at query case level. Verify the actual paths in the prepared manifest before execution.

For a standalone query case, create `<query-case-dir>/PAUSE` to stop at the next request/action boundary; `<query-case-dir>/work/native/STOP` is the inherited terminal operator stop. A pause does not cancel an already submitted provider request. Preserve the saved request/call ID and reconcile that same attempt; never resend unknown outcomes. If a campaign is later used, verify its separate campaign pause boundary as well. AG must report time, query case/candidate case, phase, exact IDs, final checkpoint, in-flight provider/helper state and complete usage/cost including errors/retries/unknowns. AG must not change code, pins, caps or resume after a diagnosed error without a new Codex handoff.

No runnable live execute command is issued while provisioning/preflight or acceptance gates remain open.
