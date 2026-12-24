# Derived-hash normalization contract v2

Raw proof is mandatory and is checked before any value is replaced. The old42/44-pin runner freeze remains unchanged. Tool code is outside the runner package and is identified by its own source hashes. Git objects for freeze.source_commit supply complete source pins, approved catalog and supported legacy collector/comparator bytes. Unknown helper versions block; the currently supported historical collector/comparator hashes are recorded in the tool source.

## Trusted inputs and read-only boundaries

Each old witness must bind the original freeze, complete approved query case/search query/need/runtime/prefix/variant scope, root manifest/seal and stable native database. The original prefix byte digest anchors PLAN and historical reducer code before imports. The tool imports the verified RunState/query reducers only, without Engine or action execution. Retired coordinator, operation and owner leases protect read snapshots. No new request, reservation, verdict, grant or delivery is written.

Every request binds sequential step index, registry attempt and native request IDs, request admission, raw checkpoint head and request-bound action-result endpoint. Original manifest/prepared payload, schema, excerpts, aliases, source revision, guard, SDK/HTTP/receipt, reserved token usage and literal source byte spans are verified. Original state/context/usage/conclusion hashes are recomputed by the supported old collector recipe before accepting the old witness. Candidate rows are rebuilt from native state and bound to the approved58-key inventory.

## Replacement policy

The locked historical prefix is preserved entirely. Post-prefix generated timestamps are normalized only for supported event kinds: action_started, action_result, request_admitted, request_result, request_reconciled and transport_error. The path is event.at_utc, not a recursive key-name rule. Timestamp values must have valid timezone-bearing ISO representation.

For request_result/request_reconciled/transport_error, the three explicitly supported latency names are http_elapsed_ms, latency_ms and provider_latency_ms at event top level or event.transport_metadata top level. Values must be None or finite nonnegative int/float, excluding bool. Presence is retained: absent and None are different. No arbitrary nested payload/evidence/span/grant/verdict/accounting key is removed, even if its name is at_utc or latency_ms. Unrecognized event/timing schemas are preserved or blocked according to the explicit gate; they are never repaired into plausible timing.

## Dependency order

Process events in sequence. For each new request admission, require complete original proof:

1. Original manifest.source_revision equals the canonical fingerprint of all actual raw events preceding that admission, independently matching prior head.
2. Original cm_manifest_sha256 equals the fingerprint of the original native manifest, matching the prepared manifest and request binding.
3. Normalize only approved event timing paths, preserving all prior normalized derived commitments.
4. Compute normalized_source_revision from the normalized preceding event prefix.
5. Copy the original manifest and replace only its proved source_revision with normalized_source_revision.
6. Compute the normalized manifest fingerprint and place it only at that admission's cm_manifest_sha256.
7. Rebuild complete RunState from the normalized checkpoint; calculate typed normalized full-state and event hashes, preserving all fields.

Later requests depend on prior normalized admission commitments, so independent per-step substitution or a dictionary of arbitrary hash-string replacements is invalid. Every post-prefix admission must have exactly one verified target; gaps, duplicates and extra/missing targets block.

Raw event heads, original legacy semantic hashes, raw/normalized derived hashes and normalized state/event hashes are retained separately. A raw mismatch never becomes PASS through normalization. No cm_manifest_sha256, source_revision or semantic-hash comparison is excluded.

## Official result

The combined CLI must produce24 verified session witnesses,42 matched step pairs and58 unique candidate-session keys per comparison schedule/group, with the other legacy semantic components retained. A missing field on both sides is still a failure. New witnesses bind the old witness bytes, source/freeze/tool hashes, IDs, endpoints and candidate scope. Reordered/duplicate steps, changed evidence/action/verdict/accounting and missing proof fail.

Codex runs isolated fixture/mock tests. AG runs the official read-only verification on existing artifacts and owns the resulting parity decision. This tool does not certify COLIEE quality, live savings, B3 benchmark readiness or production operation by itself.
