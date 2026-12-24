# Standalone parity v2 schema

Input runner freeze: source_commit is a full Git object SHA, code is the complete original runner/base-adapter inventory. The tool validates those exact bytes through Git history. It does not compare them with the current runner working directory and never modifies the freeze. Supported historical collector/comparator versions and catalog content are checked separately.

Old witnesses remain original R36B2_READ_ONLY_NATIVE_PARITY_WITNESS documents. Every legacy session/step field is required. Both legacy mismatching fields are recomputed from raw source by the supported old collector functions before their values can be used. Step IDs, sequence and action endpoints are bound to registry/native proof; copied equality flags are insufficient.

Per-session output profile is DERIVED_HASH_PARITY_V2_WITNESS. It records original witness bytes/object hash, runner freeze/source, tool hash, full approved scope, candidate rows, per-step proof and normalization trace. Exact final keys are defined by verify_session.py. Raw event heads use native sorted compact UTF-8 JSON fingerprinting, not SQLite file bytes; raw manifest hashes likewise mean the original unnormalized canonical manifest fingerprint stored in admission. Native database byte SHA remains a separate input proof.

Each step keeps raw_events_sha256 and raw_full_state_v2_sha256 alongside normalized_events_v2_sha256 and full_state_v2_sha256. Legacy full-state/event semantic hashes are retained separately. V2 state hashing is a complete typed canonical digest implemented in state_hash; its schema differs from v1 and no v1/v2 numeric digest equality is implied. All state fields, types, mapping keys, sets, order-sensitive lists and source commitments remain represented.

Each trace entry includes admission sequence/request ID, raw and normalized canonical prefix hashes, explicit raw_source_revision and normalized_source_revision, and raw/normalized manifest fingerprints. Only the proved source_revision and corresponding admission commitment are recalculated. There is no graph-wide replacement of strings that happen to look like hashes.

Combined output checkpoints identify the serial verification children and each chosen source witness. The final result includes24sessions,42matchedpairs (24contiguous+18alternating),58candidate-session keys per comparison schedule, all compared field results and source/tool provenance. PASS requires complete inventory and matching normalized full-state/events while retaining all other semantic checks. Completed semantic mismatches are FAIL; missing/corrupt proof or a child failure is BLOCKED with evidence retained. Nonzero exit is never permission to retry a model request.

Timing policy is schema/path scoped in NORMALIZATION_CONTRACT.md. A marker replaces generated post-prefix event timestamps; approved latency fields become None while field presence remains. Strings/containers/bools/nonfinite/negative durations are not accepted as timing. Arbitrary payload/evidence/span/grant/action/verdict/accounting fields are retained, regardless of their key names.

No output means operational readiness. The tool sends zero requests, performs no native action, and does not establish quality, savings or B3 benchmark acceptance on its own.
