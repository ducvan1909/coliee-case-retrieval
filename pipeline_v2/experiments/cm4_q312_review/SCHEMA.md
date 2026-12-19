# Q3.1.2 offline Review adapter

This module is host-only and always `ADVISORY_ONLY`. It does not change a prompt,
verdict, runtime permission, Source Gate, profile, or inference request. Source
Index locations are metadata, never permission to read their content.

```
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q312_review --input <EXPORT.json> --sources <SOURCES.json> --output <NEW_OUTPUT.json>
```

The export envelope is exactly `{version: "cm4-q312-review-v1", episodes: [...]}`.
Each episode retains the Q3.1.1 validated episode contract, including admission
cutoff, source-bound visible evidence, frozen-payload provenance, and existing
explicit query-case grants. No gold, later receipt, verdict, evaluation table,
or future model output is an input. Three additional optional arrays are accepted:

- `extra_grants`: the Q3.1.1 grant fields with required `origin_proof` containing
  exactly `kind`, `tool`, `target_ref`, `payload_sha256`. Kind must be
  `FROZEN_TOOL_SCHEMA_ENUM`; tool must be `read_query_citation_context`,
  `read_passage_attribution`, or `read_candidate_identity`, with matching role.
  All grants bind episode, need, source hash, visible evidence reference, and a
  positive validity interval covering the cutoff. The exported delivery window
  is `span_bytes`, never a larger requested span. Candidate offers may point to
  a gap next to their bound visible evidence. Presence of a ref or text is not
  an authority grant.
- `grant_assessments`: `role`, `case_id`, `source_hash`, `status`; optional
  `grant_ids`, `proof`. Status is `NO_PERMISSION`, `UNEXPORTED`, `OTHER_TYPE`, or
  `VERIFIED`. VERIFIED requires IDs of concrete validated matching grants.
  These are descriptive categories for exported capabilities only. Proof uses closed status-specific schemas for frozen enum/window, unexported
  reason rows, paragraph/focus route flags, or exported-capability absence;
  arbitrary metadata and future verdict keys are rejected. Proof never creates
  or expands access.
- `targets`: optional HUMAN_DECLARED fixture targets. Required fields are `ref`,
  `role`, `case_id`, `source_hash`, `subject_case_id`, `paragraphs`, `signal`;
  `origin` may only be HUMAN_DECLARED (also the default). Additional descriptive
  `cue_ref`, `bridge_refs`, `neutral_citation` fields are accepted, with refs
  bound to currently visible evidence and neutral citation syntax checked, but cannot
  grant authority or make a caller's target automatically detected. Main's
  historical export omits this array. Human inputs remain explicitly labelled.

The inventory is exactly `{root: <absolute directory>, files: [{case_id, path,
sha256}]}`; paths resolve inside root, duplicate case IDs are rejected, and full
file hashes are checked. Analysis verifies every supplied visible slice against
literal source bytes before feature extraction; equal byte length alone is
insufficient. Concrete grants are checked against source length and UTF-8
boundaries when that source is supplied. A missing source may retain attested
visible lexical cues but cannot resolve a paragraph through Source Index.

`analyze_episode(episode, sources)` and `analyze_export(export, sources)` return
only host advisory data. `sources` is a case-ID-to-raw-bytes mapping. The batch
adapter lazily reuses Source Index per `(case_id, source_hash)`; it does not build
an index for unknown subjects. `resolve_target` additionally checks exact source
identity and hash, unique explicit paragraph markers, requested range, and
quotation ownership. Unmarked, missing, duplicated, ambiguous, or quoted targets
stay UNKNOWN. Paragraphs and French paragraphes are recognized from visible
text. The narrow automatic self-source rule requires an adjacent self-reference. A preceding case-name, neutral citation,
quotation, or other-court cue in the current line (bounded to 400 characters)
keeps the subject UNKNOWN; no semantic identity is inferred from that context.

For cross-role paragraph cues, automatic mapping requires one literal neutral
citation in the visible query-case clause and a matching candidate-case labelled
neutral/citation header at source byte zero. Bare authority lines, quoted header
context, multiple matching headers, and ambiguous subject identities do not
establish that bridge. `cue_ref` and `bridge_refs` retain both visible sources.
This syntactic locator is not citation identity or adoption adjudication.

Each original lexical cue is retained with a staged disposition and separately
bound visible feature provenance. Labelled decision dates and reporter years,
signature labels and quoted judge mentions, and present-court versus other-court
adoption cues are distinguished syntactically. They remain UNKNOWN as semantic
conflicts; no regex rejects a citation. Explicit context offers can resolve an
attribution read target without extrapolating their byte window. Source Index
metadata may locate an unpermitted span, but its text is never emitted or used
as a cue. Read suggestions require matching concrete grants and unseen bytes.
Warnings are grouped by role/source/hash/target while `reason_refs` retains all
cue reasons; `raw_warning_count` preserves the original observation count.
Existing Q3.1 advisory rules perform the bounded-span subtraction and deduplicate
read intents. Historic TP impact remains UNKNOWN without separate evaluation.

Output stages and coverage distinguish cue, target, location, grant, and final
suggestion counts. `visible_features` contains only byte-span provenance from
already visible text, never extra source content. Historical corpus analyses
are protocol/coverage checks, not evidence of COLIEE semantic accuracy.
