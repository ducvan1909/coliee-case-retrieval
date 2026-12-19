# Q3.1.1 history export (offline)

Version `cm4-q311-history-v1`. Mode is always `ADVISORY_ONLY`. The module never grants runtime reads, emits verdicts, changes an existing advisory rule or authorizes operation removal.

## Adapt input

Envelope: `{version, episodes, mode?, source_inventory_sha256?}`. Each episode requires string `episode_id`, `query_case_id`, `candidate_case_id`, `need_id`, `request_id`; positive integer `cutoff_seq`; `provenance`; arrays `evidence`, `grants`. Optional `human_signals` is separate from automatic lexical cues. Unknown keys, including gold/verdict/coverage annotations, are rejected.

Provenance requires lowercase SHA256 `ledger_sha256`, `manifest_sha256`, `payload_sha256`. Optional `origin_manifest` must be a nonempty path string. Optional `cutoff_proof` has exactly `request_id,admission_seq`, matching this episode's request and cutoff. Hashes are declared export bindings: the exporter must verify actual source files and capture boundary. The adapter does not fetch files or certify arbitrary hash declarations.

Visible evidence fields: `ref`, `role` (`query_case`/`candidate_case`), matching `case_id`, `source_hash`, UTF-8 `span_bytes`, literal `text`, `visible_at_seq`. Ref uniqueness, byte length and visibility at/before cutoff are checked. This fragment does not prove the full source hash independently; that is export-producer responsibility. Evidence must be the actual fitted/visible text, not a future excerpt or full corpus substitution.

Grants require existing Q3.1 grant fields (`id,role,case_id,source_hash,actions,span_bytes,episode_id,need_id,provenance`) plus `valid_from_seq`, `valid_through_seq`, `evidence_ref`. Both sequence bounds are explicit integers enclosing cutoff. Source association must match visible evidence. Q3.1 enforces role/case/source/episode/need/action/target bounds. Presence of an excerpt or hit_ref alone never creates a grant.

`LOG_OBSERVED` grants additionally require `origin_proof` with exactly `kind=FROZEN_TOOL_SCHEMA_ENUM`, `tool=read_query_citation_context`, `target_ref`, `payload_sha256`. The hash must match this episode's payload. The exporter must verify the target is actually an offered schema enum and that the byte range comes from its matching frozen reading option. A declaration alone is not native Source Gate authority. `SIMULATED` fixture grants may omit this proof. Unbounded candidate paragraph/focus tools do not imply a byte-range grant.

Lexical cue generation and Q3.1 application are separate APIs: `derive_signals`, `adapt_episode`, `adapt_export`. Regex cues only indicate text requiring inspection; they do not detect true identity conflicts, nested-quote ownership or judicial adoption semantically. Subject remains `UNRESOLVED_SUBJECT`, numeric pinpoint targets remain unresolved unless a separate human declaration supplies them. Query quotation/attribution cues may select an explicit active context offer containing the visible cue, marked TARGET_FROM_ACTIVE_CONTEXT_OFFER; this is not semantic pinpoint resolution. Human rows `{ref,signal,status,subject,target_span}` are explicitly counted `HUMAN_DECLARED`, never reported as automatic discovery. Caller annotations/evaluation labels must remain separate and outside decision input.

Outputs include bound provenance/cutoff, signal origin, unchanged Q3.1 advisory, episode coverage and missing target/permission counts. Semantic detection and downstream historical TP effect remain UNKNOWN.

## Replay input

Envelope: `{version,selection,selection_sha256,source_inventory_sha256,operations}`. Selection is exactly twelve unique `{request_id,action_name}` rows, three `read_case_passages` and nine `read_query_citation_context`. `selection_sha256` is SHA256 of Q3.1 `canonical_json(selection).encode('utf-8')`; source inventory hash must be supplied. The exporter must lock/verify these IDs against the approved source inventory. Adapter checks exact operation membership/action counts against approved_operations.json, copied from the approved request cohort and source CSV hash; these are scope IDs, not gold labels.

Every operation requires episode bindings, `request_id`, `action_name`, `classification`, `kept_trace`, `omitted_trace`; it uses unchanged Q3.1 trace wrappers and comparison. State value must be an observed object containing feedback and a request_order array; missing structure yields UNKNOWN. Include remaining state, permissions, receipt, next_action and model_input through the required Q3.1 layers. Missing trace stays UNKNOWN. First observed divergence stops equivalence reasoning; following historical model behavior is not replayed after divergence. Complete isolated simulations are SIMULATED, not live savings. All twelve operation records are required; their trace arrays may be empty. Sixty contract-change operations and 303 redesign operations are excluded.

## CLI

```powershell
& "<CHECKOUT>/.venv/Scripts/python.exe" -B -m pipeline_v2.experiments.cm4_q311_history adapt --input "<PROVENANCE_EXPORT.json>" --output "<NEW_ADVISORY.json>"
& "<CHECKOUT>/.venv/Scripts/python.exe" -B -m pipeline_v2.experiments.cm4_q311_history replay --input "<LOCKED_12_OPERATIONS.json>" --output "<NEW_REPLAY.json>"
```

UTF8 BOM supported; same input/output refused; validation finishes before output writing. No service, inference, retrieval, reranker, corpus scan, campaign preparation or runtime integration occurs.
