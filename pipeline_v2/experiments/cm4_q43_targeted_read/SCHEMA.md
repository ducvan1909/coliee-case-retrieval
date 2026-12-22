# Q4.3 isolated targeted-read prototype

`execute(request, sources)` runs CPU-only structure lookup, declared permission
checking, a mock fitter, and optional mock receipt. `sources` maps exact case IDs
to raw UTF-8 bytes. Source Index enforces source hash and byte boundaries; no
source bytes are normalized. No runtime/controller/provider imports or calls.

```
python -B -m pipeline_v2.experiments.cm4_q43_targeted_read --input <REQUEST.json> --sources <SOURCES.json> --output <NEW_RESULT.json>
```

Use the project `.venv/Scripts/python.exe`. Inventory reuses Q312 format:
`{root,files:[{case_id,path,sha256}]}`. Every source path stays within root and
its raw SHA256 must match; storage filename is not treated as raw SHA.
Output must be new and cannot overwrite an input/source file.

Request has exactly `version:cm4-q43-targeted-read-v1`, `scope`, `source`, `need`,
`marker`, `grants`, `old_evidence`, `mock`.

- `scope`: query_case_id, need_id, search_query_id, candidate_case_id, variant,
  session_id, cutoff_seq (positive integer).
- `source`: case_id, source_hash, role (query_case or candidate_case), matching
  the role in scope and full source bytes.
- `need`: anchor_refs (visible old refs), association (EXPLICIT or INFERRED).
  INFERRED never establishes a target automatically. Caller must attest the
  source of EXPLICIT binding, such as a frozen predecision gate paragraph;
  a search query string or keyword alone is insufficient historical proof.
- `marker`: kind (footnote, citation_introduction, antecedent), span_bytes,
  text, ref. It must be literal source bytes wholly inside an old visible row
  of the same role/source and in need.anchor_refs. Quoted marker containers
  remain UNKNOWN because container ownership is not reconstructed. Target bodies
  intersecting a quotation likewise remain UNKNOWN, even with an own-case marker.
  This conservative guard may abstain on a legitimate own footnote that quotes
  an authority; explicit container proof is not implemented.
- Each `old_evidence` row: ref, text, role, case_id, source_hash, span_bytes.
  Exact raw source slices and UTF-8 boundaries are checked. These are protected
  old excerpts and are always preserved in the mock model DTO.
- Each grant: id, scope, source, span_bytes, tool, target_ref, valid_from_seq,
  valid_through_seq. It must exactly match scope/source and cover cutoff; it
  must be a real declared bounded tool offer, not a generic paragraph/focus
  capability. Query role accepts read_query_citation_context; candidate role
  accepts read_passage_attribution/read_candidate_identity. Historical caller
  must independently verify frozen enum/menu offer and its actual span_bytes;
  this API treats that input as attestation, not newly minted runtime authority.
- `mock`: max_utf8_bytes (text-byte cap, not tokens), drop_target (boolean),
  emit_receipt (boolean). No exact runtime fit or tokenizer is claimed.

Locator recognizes explicit Footnote N body declarations and numbered entries
under a standalone Footnote(s)/Notes de bas de page heading, including multiline
body until the next entry or document terminator. A bare heading is not a body.
Multiple matching bodies stay UNKNOWN; there is no closest-keyword choice.
Introduction and antecedent use the whole pre-marker prefix of the unique
Source Index paragraph when available, including wrapped lines and excluding
its structural paragraph label. The prefix is bounded to 4096 UTF-8 bytes;
missing/ambiguous/oversized prefix remains UNKNOWN. It cannot cross into a
previous numbered paragraph, and does not select among several possible authors
or semantic introductions. The full prefix is positional context, with semantic
identity unresolved. When no numbered paragraph exists, the narrow same-line
introduction or adjacent preceding line fallback remains positional context only. They never establish semantic subject or citation identity.

FOUND is metadata-only. A grant must cover the complete body; the model reads
only the full actual offered window, rather than silently inventing a smaller
paragraph contract. With no grant only host read-request metadata is produced;
no new text appears in model_payload. Old text is already provided as visible
input. When protected old text alone exceeds the mock byte cap, FITTED becomes
UNFIT_OLD_EVIDENCE_MOCK, preserving the baseline view without a receipt. Otherwise
new text is dropped first on mock overflow; old rows remain unchanged.

The model DTO contains only `excerpts:[{ref,text}]`, with no source hashes, need,
session, offsets, permissions, or telemetry. Host output retains all provenance.
FITTED_MOCK_ONLY and ISOLATED_MOCK_RECEIPT are separate stages; fit-drop creates
no receipt. `validate_receipt(result, receipt)` checks a trusted result's exact
new target ref, scope, source, offered span, offered-text SHA, fitted-payload SHA,
and grant, and requires an actually emitted matching isolated receipt on the
trusted result. Fitted metadata with emit_receipt false is insufficient.
Same-length text changes, relabeling to an old ref, or dropped targets
are rejected. Caller must preserve the trusted result; checksums are integrity
bindings, not signatures authenticating a caller-modified result and receipt.

CITABLE is UNKNOWN without a receipt. A validated isolated receipt can yield
MOCK_CITABLE_UNDER_DECLARED_FIXTURE_POLICY only; it does not replay real identity
packet readiness, Source Gate, semantic attribution, network delivery, or a
historical receipt. Exact runtime fitter and token counts remain UNKNOWN.
No selection/verdict is produced, including when identity fields are missing or
a candidate case quotes another case. Protocol success does not imply TP gain.
