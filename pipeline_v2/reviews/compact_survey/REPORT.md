# E1-Compact offline implementation acceptance

Checked 14 December 2026, Asia/Saigon. Implemented on `compact-survey` from `856a4147e1eed6cb080213b371e444f38f4e2a28`; worktree `C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval`. Control `main` at `E:/Git/coliee-case-retrieval` remains at that base with its original untracked research inputs. No control code/campaign was modified.

E1 is opt-in through `openrouter-local-compact-survey.json`. It replaces Phase 1 only and reuses CM4 request admission, raw receipts, SQLite ledger, action results, checkpoint context, Source Gate v5, closure and downstream. Added package contains only E1-Compact, existing domain, flat sentences and the hybrid planner. No second pipeline, provider transport, ledger or live historical responder was introduced.

## Scope and authorization

Production changes: `context_manager_v2/compact_survey/`, survey hooks in `engine.py`, option validation in `live.py`, isolation checks in `cm4_local_runtime/runner.py`, and one experiment runtime entry. The user explicitly authorized minimal changes to `cm4_local_runtime/plan.py` for entry validation, prepared options and inspected pins. Default configurations, source gate, survey completion, retrieval/embedding/chunk/reranker/review/scoring code and historical artifacts are unchanged.

`train_run.py` was not changed. The separate request to authorize an early named-run guard has no affirmative reply at this checkpoint. Standalone per-query-case CLI checks isolation before writing. Named-run creation is not approved for this handoff: it can write its RUN manifest before the per-query-case isolation check rejects an invalid E1 path/name. Do not use named-run creation for E1 until this guard is resolved and tested.

## Results

| Criterion | Evidence / result |
|---|---|
| Branch isolation | Linked worktree and Python module path verified; input manifest recheck 0/56 mismatches; control HEAD/status unchanged |
| Anchor defect locked before fix | `ANCHOR_BEFORE.json`, synthetic reproduction of all three cases and both orderings |
| E1 validation/state/runtime tests | 24/24 E1 targeted PASS, including paired downstream; combined affected suite before paired addition 72 tests, 1 corpus-dependent skip, exit 0 (TEST_RESULTS.log; E1_FINAL_TEST_RESULTS.log) |
| Phase 1 historical replay | H5 51/51 needs, separate 006926 SQLite survey 19/19; readiness 6/6, 0 unassessed bytes |
| Evidence parity | Every replay need has equal source/refs, evidence spans, attribution, reason and search query; exact negative interval unions equal on all six query cases |
| Revision provenance | Historical stable IDs/revisions and newly extracted revisions are retained separately in REPLAY.json; no historical state was rewritten |
| Survey-only | Actual runner boundary fixture pauses after closure and before helper admission, helper admissions 0 |
| Full | Synthetic positive permit passes unchanged provenance verifier, retrieval/reranker/candidate review/query conclusion/finish; Engine final prediction `['B_A']`, stop reason complete |
| Paired downstream parity | PASS synthetic paired: naturally produced E1/legacy v5 permits have equal source hash, span [0,50] and retrieval query; same candidate order, select/not_select decisions and final prediction |
| Runtime pins | Recursive source closure includes all 12 compact package files; code/config/source/version bindings reject legacy checkpoints and drift |
| Live | Not performed; provider grammar, latency/cost and COLIEE quality remain unverified |

## Replay measurements

The replay uses the inherited Engine and ledger with fake responses from verified local history, pinned local tokenizer and inherited frozen prompt renderer. It uses production context/retrieval policies (`writer_source_v1`, `paragraph_context_v1`, `paragraph_v1`, `retrieval_query_plus_attributed_source_v3`). Prototype reference modules load by explicit absolute read-only location only in the review harness; they are absent from live imports. No benchmark report generator or gold selection is used. `006926.txt` is survey-only SQLite history, not a completed downstream workflow.

| Query case | Requests | Input | Output | Needs | Unassessed bytes |
|---|---:|---:|---:|---:|---:|
| 024310.txt | 1 | 1,650 | 365 | 4 | 0 |
| 053591.txt | 3 | 6,597 | 1,180 | 13 | 0 |
| 016438.txt | 3 | 6,614 | 739 | 6 | 0 |
| 038947.txt | 3 | 7,775 | 1,240 | 15 | 0 |
| 028250.txt | 4 | 10,568 | 1,348 | 13 | 0 |
| H5 | 14 | 33,204 | 4,872 | 51 | 0 |
| 006926.txt, SQLite survey only | 4 | 11,407 | 1,680 | 19 | 0 |
| Total six surveys | 18 | 44,611 | 6,552 | 70 | 0 |

Before integration, the reference replay reproduces exactly 18 requests / 42,119 input / 6,552 output / 70 needs. The CM4 envelope increases input; no claim of equal tokenization or provider billing is made. Final replay has 18 logical requests/18 fake returned attempts, 0 physical provider attempts, 0 retries/repair/split/context/continuation/unknown. Local elapsed time per query case is saved, including the initial failed replay. Provider latency and future provider cost are unmeasured; actual new provider/helper cost is 0.

`REPLAY_INITIAL_FAILURES.json` preserves the first integration replay: 17 logical fake requests, including source-ref binding errors and a reserialization token-count error. The source-ref bug was fixed by mapping to a canonical recorded source excerpt; commit revalidation now uses the original raw receipt, preserving the provider output representation. Do not sum rehearsals as live savings or discard their local attempts/usage. `REPLAY.json` is the successful final replay with per-need manifests, original historical IDs/revisions, input hashes and negative unions. `CONTROL_PROVENANCE.json` separately records control run pins and lineage, which differ from the implementation base.

## Failure handling and accounting

Global reference counting rejects null anchors with multiple refs or shared sentences regardless of response order. Cross-response identity uses source hash, source interval and unit text hash; explicit/null conflicts, duplicate needs, opposite negative evidence and stale validated outcomes fail closed. Partial anchors preserve pending source bytes. Same-unit continuation cannot authorize or settle the open sentence; prior explicit evidence is restored only after closure. Source drift after a returned response still records raw receipt/usage and durable blocked state; drift before commit writes a failed local action without introducing an unknown external effect.

Recovery is bounded by repair 2/batch, split depth 6, context expansion 2/unit, continuation 6/origin. Unknown outcomes pause without resubmission. Queue entries carry explicit request kinds and origin/parent links; batch numbering after split uses planned primary batches. The same native ledger records all transitions. `entry_kind` corresponds to request_kind; revision is in manifest compact context; fingerprints are the native request ID, manifest/schema/payload hashes. Physical retry index belongs to durable transport receipts, repair index to repair_count by repair_scope_id, continuation index to continuation_count by origin_batch_id, and recovery reason to attempt failure/errors/recovery plus receipt compact_validation. No parallel accounting ledger exists.

## Commands and limits

Use `E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe` from the experiment worktree. Exact offline commands are in [AG_RUN.md](AG_RUN.md). E1 targeted discovery and local CLI `--help` pass. Baseline source-gate/boundary/options checks ran 21 tests with one skip before integration; implementer reports 28 engine/one-way regressions PASS after integration. Main independently reran the final combined suite: 72 tests run, 71 passed and 1 optional-corpus skip, exit 0; full log is `TEST_RESULTS.log`. Whitespace check uses `git -c core.whitespace=cr-at-eol diff --check` to preserve the existing CRLF convention.

The final-payload frozen renderer enforces 8,500 input / 1,024 output / 12,288 context; effective policy and embedding cap 448 are checked against the pinned configuration. Guard is inherited stop, cycle 3/no-progress 6. Total requests/tokens/cost/helper allowances remain unlimited as configured, native retries 0, known physical upstream retries at most 2. These are not a finite live campaign budget estimate.

## Remaining operational gates

The experiment worktree lacks corpus/M2/M3/tokenizer/helper-binding assets and credentials for its own prepared plan; no real run, live preflight or campaign was created. See [AG_RUN.md](AG_RUN.md), [monitoring](../../docs/CM4_AG_MONITORING.md) and [runbook](../../docs/CM4_AG_RUNBOOK.md). No execute command is issued until isolated assets, selected query cases, exact pins, helper bindings, guard/caps, pause/stop and live preflight are verified. The sample manifest grants no execution authority. E1 has not been promoted to defaults or merged into main.

The final paired synthetic test compares both naturally produced permits through unchanged downstream code: candidate order ['B_A','B_B'], decisions select/not_select and final prediction ['B_A'] match. Main reran the full final E1 suite: 24/24 PASS in 5.272 seconds (E1_FINAL_TEST_RESULTS.log). This closes synthetic downstream parity; historical/live quality remains unmeasured.
