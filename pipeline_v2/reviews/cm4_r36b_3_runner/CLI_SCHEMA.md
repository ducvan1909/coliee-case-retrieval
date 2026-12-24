# Development CLI/schema

Public runner lifecycle CLI remains the B2 interface. Cold is the control/fallback. B2 standalone mailbox_recovery is synchronized unchanged; it is acknowledgement/cleanup only and never grants execute authority to an old sealed root. Its historical lineage check remains 169a04d/77e2639, not the B3 source revision.

The only B3 runtime-adapter output addition is numeric route observations inside existing cache_components: memory_proof_route.v2 and memory_proof_route.legacy_v1. Each row has calls and zero inclusive CPU/wall markers; do not sum these as measured cost. Native worker source, payload/wire/receipt/ledger hash schemas and action policy are unchanged.

Internal cache memory seal values are versioned cm4-memory-merkle-v2:<digest> or cm4-memory-legacy-v1:<digest>. This proof is not a payload/evidence/receipt hash. Mutable containers are traversed every invocation; only immutable scalar value digests are memoized locally. Unsupported shapes and ambiguous typed keys use full legacy proof; cycles fail closed. A route/digest mismatch blocks before use and never reseals current state as a recovery shortcut.

Light tests:

```text
<project-python> -B -m unittest pipeline_v2.experiments.cm4_r36_runner.test_memory_proof pipeline_v2.experiments.cm4_r36_runner.test_persistent pipeline_v2.experiments.cm4_r36_runner.test_mailbox_recovery pipeline_v2.experiments.cm4_r36_runner.test_lifecycle pipeline_v2.experiments.cm4_r36_runner.test_recovery pipeline_v2.experiments.cm4_r36_runner.test_status_cache pipeline_v2.experiments.cm4_r36_runner.test_cli_errors pipeline_v2.experiments.cm4_r36_runner.test_typed_fingerprint pipeline_v2.experiments.cm4_r36_runner.test_profiling -q
```
