# AG handoff - R3.6b.2.1 parity tooling

This checkpoint changes only standalone verification tooling under derived_hash_parity_v2. The B2 runner42-pin freeze, original collector/comparator and all historical roots/AG artifacts stay unchanged. B3 optimization at da0daf7 is not modified. Official parity re-verification belongs to AG; Codex fixture results are not an official24-session PASS.

## Existing-artifact CLI

Run from the B2 source checkout using project .venv/Scripts/python.exe. Use the preserved mailbox cleanup CODE_FREEZE.json as the input runner freeze. Choose a new output child under this correction directory; existing output is rejected without rewriting it.

```text
<project-python> -B pipeline_v2/reviews/cm4_r36b_2_runner/derived_hash_parity_v2/verify_all.py --ag-package E:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_r36b_2_ag_validation_20261224 --freeze pipeline_v2/reviews/cm4_r36b_2_runner/mailbox_cleanup_fix/CODE_FREEZE.json --source-repo <B2-checkout-with-Git-history> --output <B2-checkout>/pipeline_v2/reviews/cm4_r36b_2_runner/derived_hash_parity_v2/<new-AG-output>
```

Expected input layout: native_witnesses/{cold_contiguous,warm_contiguous,cold_alternating,warm_alternating}/<session>.json plus benchmark_<group>_r1/BENCHMARK_MATRIX.json. Matrix root bindings point to the retained original fixtures. The tool verifies each root/provenance before reading native state. There are24oldwitnesses,84individualrequeststeps,42cold/warmmatchedpairs and58candidate-session keys per group/comparison schedule. No native benchmark or request is re-executed.

The combined CLI launches one isolated historical reducer verifier per session, serially, using the same project Python. It does not construct Engine or dispatch. This is CPU/RAM verification work on existing ledgers, not an inference or benchmark. Stop on any failed proof, record process/log/checkpoint, and do not start a second owner. Child timeout retains the child and marks the checkpoint; inspect its actual process/ownership before any subsequent command. There is no automatic retry or provider resend.

Per-session CLI is available for a new, separately owned output if a missing artifact needs investigation:

```text
<project-python> -B pipeline_v2/reviews/cm4_r36b_2_runner/derived_hash_parity_v2/verify_session.py --root <retained-root-from-matrix> --witness <original-session-witness.json> --freeze <original-runner-freeze.json> --source-repo <checkout-with-source-Git-object> --output <new-correction-output/session.json>
```

## Required result and failure handling

Accept official parity only if RESULT.json reports the required complete24sessions/42pairs/58keys inventory and every comparison passes. Inspect per-session raw proof, normalization trace and raw-versus-normalized hashes. The two old mismatching fields are recomputed and compared; they are not ignored. All other old step/session fields remain mandatory and are verified from raw source where applicable. Missing fields on both sides cannot become equality.

Raw manifest/payload/source revision/prefix/receipt/guard/span mismatch blocks. Never edit a source manifest, old witness, root, pin or freeze to make it pass. Historical-prefix bytes and commitments remain original. Timing allowlist and derived dependency order are in NORMALIZATION_CONTRACT.md. Invalid timing schema is blocked, not erased. The old comparator still fails timestamp-derived hashes as its regression requires; the new result uses explicit versioned normalized hashes while retaining raw and legacy hashes.

If a root, original native manifest, prior checkpoint, prepared payload, receipt/guard/SDK/HTTP proof, source text or original reducer code is missing, keep the result blocked and report the exact missing item. Try recovering the original file from an authorized preserved copy first. Re-running a native benchmark does not reconstruct proof for the old sealed root and is not automatically authorized by this tool handoff. A new read-only witness generation is sufficient only when the underlying original proof remains intact.

## B3 compatibility

The verifier checks runner code against immutable Git objects named by the supplied freeze.source_commit, not against the current runner package on disk. Thus new tool hashes do not require changing the old42-pin B2 freeze. The same method accepts B3's original44-pin CODE_FREEZE.json and corresponding existing witnesses on the approved6-session scope, without changing B3 optimization logic. Pass the B3 checkout/freeze and an AG package with the same declared layout. Unsupported legacy collector/comparator versions or missing source Git objects block rather than bypass provenance.

Do not cherry-pick runtime or optimization code for this correction. This is B2 verification-tool repair, not another optimization round. No inference, provider, production change or B4 is authorized. Keep operational_ready=false. Full B2/B3 acceptance remains a Main decision after AG's official result.

Local review evidence:30unique tests plus23independent checks PASS, with raw Main output in TESTS.*. B2_B3_COMPATIBILITY.json records source-only42/44-pin compatibility; no actual native/reducer audit is included in that result. For a completed semantic mismatch, RESULT.json status is FAIL_DERIVED_HASH_PARITY_V2 with exit2. Missing/invalid proof or child failure records BLOCKED_EVIDENCE_RETAINED in the new checkpoint and preserves diagnostics; a pre-existing output is rejected without modifying its checkpoint.

Tool source commit: bcf51a332044ecc23810e71d9120db69bcd61573. TOOL_FREEZE.json identifies only this standalone verifier. The --freeze CLI argument still requires the preserved runner freeze (B2 mailbox_cleanup_fix/CODE_FREEZE.json, SHA25606ff84e26ccb09cc2ac98dd8117af5a4f7e67c0579647b1f1642c730dc899888) or the corresponding original B3 freeze, never TOOL_FREEZE.json.
