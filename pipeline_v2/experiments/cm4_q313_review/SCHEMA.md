# Q3.1.3 immutable Review lineage audit

Host-only `DIAGNOSTIC_LABEL_FREE`, `ADVISORY_ONLY`; runtime authority is false.
No new signals, retrieval, model call, prompt, gate, or Q3.1.2 modification.

```
python -B -m pipeline_v2.experiments.cm4_q313_review analyze --input <Q312_EPISODES.json> --q312-output <LOCKED_Q312_OUTPUT.json> --delivery <OPTIONAL_DELIVERY.json> --output <NEW_LOCK.json>
python -B -m pipeline_v2.experiments.cm4_q313_review evaluate --locked <NEW_LOCK.json> --annotations <INDEPENDENT_ANNOTATIONS.json> --output <NEW_EVALUATION.json>
```

Use the project's `.venv/Scripts/python.exe`. Output must be a new file and must
not overwrite input. Read JSON accepts UTF-8 BOM. Existing Q312 input/output are
unchanged. Source text is not read from the corpus by this module.

`analyze_export(export, outputs, bindings, delivery_proofs=None)` accepts the
Q312 export envelope and the Q312 output array in identical episode order.
`bindings` contains canonical-JSON `input_sha256`, `q312_output_sha256`, plus
`delivery_sha256` only when delivery is supplied. `digest` is SHA256 over sorted,
compact, UTF-8 JSON with nonfinite numbers disallowed. CLI `file_bindings` separately
records original file byte hashes, including whitespace/BOM. Canonical hashes
prove integrity against an external trusted inventory, not authorship of a file.

Episode, request, need, cutoff, role, source/hash, proof and span bindings are
validated. No gold, future verdict or evaluation annotations enter analysis.
Q312 cue/stage output is treated as immutable detection output: this module adds
lineage and first-stop descriptions without re-extracting or changing cues.
All layers remain available even when an earlier layer is unresolved. A zero
stage episode receives a synthetic `NO_SIGNAL` row. Context-offer permission is
`VERIFIED_CONTEXT_ONLY`, never paragraph/focus authority. A located paragraph
with context-only permission and unseen bytes stops at
`NO_PERMISSION_FOR_PINPOINT_TOOL`. Unknown subject always stops first; an
explicitly located target fully present in visible evidence stops at
`ALREADY_VISIBLE`, because it needs no new read. Prior delivery stays a separate
layer and does not overwrite these earlier stops. Existing
Q312 context suggestions are still reported separately; they are not semantic
pinpoint successes. Unknown subject, missing locator, no permission and visible
bytes are distinct. No independent semantic usefulness is inferred.

Optional delivery is an array with exact fields `episode_id`, `request_id`,
`need_id`, `role`, `case_id`, `source_hash`, `grant_id`, `span_bytes`, `cutoff_seq`,
`proof`. Proof contains exactly `kind: FROZEN_READING_OPTION_FLAGS`, `target_ref`,
`tool`, `payload_sha256`, `currently_visible`, `previously_delivered`. The entry
must match a concrete frozen grant and current cutoff exactly. A true visible
flag must agree with the union of frozen visible excerpts. A true delivered flag
marks a contained span `KNOWN_REVISIT`; false means `PARTIAL_OR_NEW_UNKNOWN`, not
zero prior delivery. Without proof delivery is `UNKNOWN_PRIOR_DELIVERY`.
`ALREADY_VISIBLE` and prior-delivery `KNOWN_REVISIT` are separate; proposed bytes are not claimed
to be actual delivery or cost savings. Source/proof attestation is supplied by
the frozen exporter and is not a new runtime grant.

`lock_analysis(analysis)` deep-copies analysis into `{analysis, analysis_sha256}`.
`evaluate_locked(locked, annotations)` validates the checksum, returns only a
separate evaluation, and cannot modify locked analysis. Annotation envelope:
`analysis_sha256`, nonempty `reviewer` and `provenance`, `annotations` array;
optional `potential_targets` array. Each annotation contains exactly
`suggestion_id`, `label` (USEFUL/EXCESS/UNKNOWN), `evidence_refs`, and `reason`.
References must come from that episode's frozen visible inventory. External
reviewed-reference inventories are not supported yet. Labels remain reviewer
assertions, not machine-verified semantic truth. Missing labels are explicitly
unassessed, not useful. Duplicate or unknown suggestion IDs are rejected.

Human potential targets contain exactly `episode_id`, `role`, `source_hash`,
`span_bytes`, `evidence_refs`, `reason`. Source/role must match the locked episode;
these remain `HUMAN_POTENTIAL_TARGET_NOT_AUTOMATIC`, grant no access, and cannot
alter automatic first stops or suggestions. Supplied reasons/provenance do not
prove an annotation independently correct. Obtain independent annotations after
locking; do not generate fake usefulness labels to complete an evaluation.
