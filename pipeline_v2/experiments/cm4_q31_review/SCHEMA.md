# Q3.1 offline input and output contract

Version: `cm4-q31-offline-v1`. Each CLI input is a JSON array. UTF-8 BOM is accepted. Objects reject unknown keys; evaluation annotations/gold/old verdicts must stay in a separate file outside decision input. This module is not a citation or semantic truth oracle; signals and statuses are declared fixture/log observations. It never grants permissions or emits a citation verdict.

Common required string bindings: `episode_id`, `query_case_id`, `candidate_case_id`, `need_id`, plus `version`. Episode IDs must preserve distinct needs; candidate case identity alone is never a reuse key.

## Quality

Required arrays: `evidence`, `permissions`. Each evidence observation requires:

- `ref`: existing evidence reference, not a hit_ref or newly minted receipt.
- `role`: `query_case` / `candidate_case`; `case_id` must equal the matching episode binding.
- `source_hash`: lowercase SHA-256; `span_bytes`: `[start,end]` with integer `0 <= start < end`, UTF-8 source offsets.
- `subject`: declared speaker/subject; `status`: `missing`, `conflicting`, `verified`, `suppressed`, `unknown`.
- `signal`: `decision_reporter_year`, `quoted_signing_judge`, `citation_conflict`, `suppressed_name`, `nested_quote`, `adopted_quote`, `pinpoint_outside_excerpt`, `unresolved_paragraph`, `near_duplicate_id`.
- Optional `target_span`, `covered_spans` (array of spans), `permission_id`. An unresolved paragraph has no numeric target and remains `UNRESOLVED_TARGET`; this module cannot invent its offsets.

Each explicit permission requires `id`, `role`, `case_id`, `source_hash`, `episode_id`, `need_id`, `actions` (only generic offline `read_source` allowed), `span_bytes`, and `provenance` (`SIMULATED` or `LOG_OBSERVED`). The producer must substantiate the permission from the actual tool/receipt contract. A metadata item, ranking hit or source match cannot be converted into a grant. All bindings and target bounds must match before a read is suggested. The generic action is an offline intent, not a newly available runtime tool.

Outputs: bound episode, observation warnings, targeted read intents, expected new intervals after declared coverage/dedup, and redundant read proposal count. Technical provenance remains host-only. Verified observations produce no additional read. Conflicts, years, judges, suppression and nested/adopted quotes produce advisory checks, never hard rejection. Near-duplicate official IDs remain distinct. `verdict=NOT_PRODUCED`, `runtime_authority=false`; historical TP risk and warning recall need separate evaluation annotations.

## Efficiency

Required: `operation_request_id`, `classification` (`SIMULATED` or `LOG_OBSERVED`), `kept_trace`, `omitted_trace`. Every trace checkpoint has these fields:

`need`, `source`, `attribution`, `state`, `read_permissions`, `release`, `receipt`, `aggregation`, `next_action`, `model_input`.

Each field is an explicit wrapper: `{"observed":true,"value":...}`. `value` is a JSON projection of the documented state layer, not a boolean claim that two states are equivalent. Known empty lists/objects are allowed only with `observed=true`. Missing wrapper/value, `observed=false`, `null` or recursive literal `UNKNOWN` means unobserved. No-op is not inferred from zero new bytes. Post-positive status does not authorize dropping another need. Absent counterfactual trace is UNKNOWN, not evidence of equivalent execution.

Outputs compare complete supplied snapshots, recording the first **observed** difference and missing proof. All complete simulated traces equal gives `SIMULATED_TRACE_EQUIVALENT`; complete supplied log traces equal gives `SUPPLIED_TRACE_EQUIVALENT`. Neither result authorizes runtime removal or model-forward equivalence; savings stays null. Changed model input/state/permissions/receipt/aggregation must remain a divergence, not replayed historical behavior after that point.

## CLI

```powershell
& "<CHECKOUT>/.venv/Scripts/python.exe" -B -m pipeline_v2.experiments.cm4_q31_review quality --input "<EPISODES.json>" --output "<QUALITY.json>"
& "<CHECKOUT>/.venv/Scripts/python.exe" -B -m pipeline_v2.experiments.cm4_q31_review efficiency --input "<PAIRED_TRACES.json>" --output "<EFFICIENCY.json>"
```

No provider, service, corpus scan, retrieval, inference, campaign preparation or runtime integration occurs. Schema validation errors fail without writing a result. Output paths must differ from input and from source artifacts.
