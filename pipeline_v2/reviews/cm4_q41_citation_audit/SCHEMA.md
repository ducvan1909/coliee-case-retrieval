# Q4.1 canonical citation audit scripts

Audit producer source is read-only `E:/r3b/p`; no controller/runtime imports, inference, retrieval,
resume, EVALUATION.json, or p4_locked_final.json in that producer. Separate post-lock evaluation is described below. Git input is exactly
`0d1d5b4:.../LOCKED_OUTPUTS.json`, raw SHA256
`878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004`.

```
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q41_citation_audit/audit.py --pilot-root E:/r3b/p --output pipeline_v2/reviews/cm4_q41_citation_audit/local/<NEW_EXPORT>
```

API `pair_inventory(locked)` preserves query case, need, search query, candidate
case, variant, session separately. Canonical conclusions must agree with the
full source binding; pending rows remain PENDING. `audit(root, locked,
locked_raw_sha)` returns `(metadata, local_raw_evidence)` without writing source.
The caller must obtain locked bytes from the pinned git input. CLI verifies its
raw digest; API verifies raw pinned bytes against the digest and parsed object as well. No semantic verdict is derived.

SQLite uses URI mode=ro. All 40 locked input hashes must match before processing;
every accessed source file is rehashed after audit. Attempt lookup uses session
and native request ID then checks candidate/need and available search query
scope against admission. Native admission sequences and canonical action-ID
occurrences are reported independently; an action occurrence is not proof of
provider delivery or valid citation authority. Missing receipts/attempt files
produce UNKNOWN. Missing links are not invented from alias or text similarity.

`AUDIT.json` and CSV metadata include pair/decision keys, request and attempt IDs,
frozen source hashes/UTF-8 spans, text SHA256, canonical refs and exact wire aliases.
Manifest excerpts are compared to serialized post-fit payload by exact case,
span and text. Alias equality alone is never used. Canonical source hashes are
not inferred from storage `.bin` filenames. Source-file byte validation and
semantic identity/attribution require the separate manual source inspection.

Citation authority is deliberately UNKNOWN pending packet/gate validation: being
visible, referenced by a conclusion, or present in a provider receipt does not
prove a valid identity packet/draft permission. Admission includes the frozen
source gate state for independent inspection. Conclusions and model reasons
are historical observations, not gold or a new correctness judgement.

`LOCAL_EVIDENCE.json` contains post-fit wire excerpts/tools, receipt action and
metadata, frozen gate/review-evidence, source file paths and matching top-level action-ID records for manual inspection. Only actual
action_started/action_result records are retained, with exact started request ID;
later state snapshots merely carrying a past conclusion are excluded. It is large and may
contain corpus text: output is constrained to ignored `local/`, never commit it.
Keep only selected metadata/report/checksums under version control. Script adds
no source bytes to the model and does not write to pilot root. Hashes protect
physical files before/after; `final_seq` limits native timeline interpretation.

Host proof separately checks canonical payload hash, exact admission payload,
manifest/excerpts/schema hashes, and provider receipt binding against registry.
The maximum label is HOST_PREPARED_ADMITTED_RECEIPT_BOUND_NOT_NETWORK_CAPTURE;
registry full binding algorithm remains UNKNOWN and is not implied by matching
opaque binding strings. These checks do not prove network delivery or citation
correctness. Synthetic tests: python -B -m unittest
pipeline_v2.reviews.cm4_q41_citation_audit.test_audit -v.

Additional bounded CPU checks: frozen compact `spec_ref` definitions are resolved
from `m6.tool_field_specs`, then the actual receipt action args are checked with
JSON Schema. Missing/cyclic specs remain UNKNOWN; success is labelled
CITE_SCHEMA_BRANCH_VALIDATED_NOT_SEMANTICS. Review packet source binding and
query/identity/rule selected-ref subsets are checked independently. Neither
schema validity nor packet-role membership proves Source Gate authority,
identity-packet correctness, semantic attribution, or network capture.

`authority_audit.py` separately validates the EXACT receipt action against the
actual frozen response `manifest.schema`. This authoritative response-schema
membership differs from the available-tool descriptor check: 29 descriptors in
this cohort omit `ready` at their additionalProperties root, while all 77 actual
response schemas accept the action. No field is stripped to obtain a match.
`verify_source_bytes.py` follows the independently pinned manifest/source mapping
to raw source bytes and verifies every literal post-fit excerpt and UTF-8 offset.

`profile_audit.py` uses the unchanged v3 extractor and sealed source pins, keeping
raw storage-object IDs distinct from source SHA256. `profile_compare.py` reports
full/partial visibility and missing fields. Compact projection is only a potential
upper bound without need eligibility/fitting; no profile is injected.

`publish_findings.py` is a one-time authoring step that refuses an existing
INDEPENDENT_LOCK.json. It hashes the findings table and MODEL_ASSESSMENT.md before
`join_evaluation.py` may read EVALUATION.json. Replay users should generate fresh
local outputs and compare to the committed lock, not overwrite it. The join and
delivery check accept --report-dir under this audit directory. Raw local material
and previous exploratory exports remain ignored; only metadata is committed.
