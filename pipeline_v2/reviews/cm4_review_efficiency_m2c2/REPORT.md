# M2c.2 — separate model descriptors from enforcement schema

**OFFLINE FOUNDATION ACCEPTED · EXPERIMENT NOT PROMOTED · DEFAULT OFF · 16 December 2026, 10:35 ICT.** Branch `codex/review-efficiency-m2c2`, exact user-specified base `6d65d1bbf52a765be16fdbe80b0e6f97a49dac68`. Implements the M2c.2 foundation in section 6 of the plan read on main at `06d42a2`. This authorization opens M2c.2 only; M2b.2 stays BLOCKED_PROVENANCE and M2c.3/M3 are not implemented.

The codec passes offline preservation and provider/host contract checks. Its measured efficiency is insufficient for automatic use: explicit opt-in replay saves only **67 local input tokens across 704 attempts**, while testing candidates adds counting work. **Final runtime defaults retain the M2c.1 representation and do not try the new codec.** This is an unpromoted experimental foundation, not a demonstrated useful production optimization.

## Final code and API

- `review_schema.py` provides a versioned reversible model-input notation. Canonical object nodes become `["object", properties, required, additionalProperties, optional extra keywords]`; arrays become `["array", items, optional extra keywords]`. All original names, refs, types and constraints remain. An explicit visible legend explains the tuple positions, that extra keywords retain their JSON Schema meanings on the same node, and that tuples describe schemas rather than output argument arrays.
- Only `available_tools[*].parameters` and the existing `m6.tool_field_specs` schema definitions can change. Source evidence, provenance, instructions, tool descriptions, action names, argument names, enums, aliases and menu order stay intact. Literal `enum`, `const`, `default` and `examples` data is opaque, including objects/arrays that resemble schemas. Existing `spec_ref` values keep their meaning and IDs.
- Unsupported schemas such as `$ref`/`$defs`, unknown keywords, boolean schema nodes and tuple-form `items` preserve the old whole payload. No implicit defaults are inserted. Missing versus empty `required`, false/true/schema `additionalProperties`, bounds, uniqueness, conditional branches and extra constraints are retained or fall back. Invalid reserved versions/legends/tuples/colliding constraints fail closed.
- `InputPolicy(..., review_schema_compaction=False)` is **off by default** and strictly boolean. `True` requires `compact_catalog_v2`; only recognized candidate-review, identity-only or candidate-list phases try a proposal. There is **no CLI/runtime configuration wiring** for enabling it in campaigns in this milestone.
- At entry, `InputPolicy.prepare` can decode a valid versioned input back to ordinary descriptors before catalog, phase, recovery and progress consumers. This read compatibility is intentional even when projection is disabled; it does not trigger another projection. Ordinary unmarked default inputs take the original path.
- When explicitly enabled, the legacy body is frozen/counted and checked against the payload cap first. Only then is a proposal frozen/counted with the **same original enforcement schema** and complete legend. Selection requires strictly fewer whole-prompt tokens and exact expansion back to the fitted legacy payload. Unsupported consumers, no net gain or local freeze failure retain the already fitted legacy request. Baseline overflow is not bypassed; M2b.1's bounded fit/coverage/admission behavior remains.

`review_schema_compaction=True` adds codec version/enable state to the input-policy fingerprint, separating enabled and disabled fit memo entries. Default `False` preserves the frozen-base policy fingerprint. The helper is also explicitly included in `Engine.code_binding`; changing only its bytes changes the helper hash. Operational source closure independently includes it. These source-code pin changes are intentional: default body/spec equivalence is **not** permission to reuse old pins or request IDs. No sealed data is edited or migrated.

Provider/host enforcement remains separate. OpenRouter `response_format.json_schema.schema`, Modal spawn's schema argument, manifest schema, host validators, restore_action, enum eligibility and verdict/readiness checks are unchanged. The schema's presence outside the prompt is not used as a reason to remove guidance from the model input.

## Why default OFF

Three bounded alternatives were checked rather than weakening constraints or deleting the legend:

1. Short JSON Schema keyword codes increased complete message tokens once their legend was counted.
2. A required/optional-pairs object representation did not improve the small positional result; punctuation, empty containers and a sufficient legend consumed the gain.
3. Reusing recursive `spec_ref` for repeated required-list values also produced no net-positive candidates in its historical screen.

Those preliminary screens used raw historical subsets and are not comparable headline deltas on the requested base. They were not committed into runtime. The implemented positional codec preserves the clearest fully tested reversible format, but its final requested-base replay is still only 67 tokens. The [initial draft result](PROTOTYPE_POSITIONAL_V1.json) and [matching codec snapshot](prototype_positional_v1.py) are retained as diagnostic evidence; their then-enabled disposition is superseded by default OFF. The current codec itself is unchanged from that tested format.

Keeping candidate evaluation on automatically would trade hundreds of additional counts for negligible input reduction. Main and independent reviewer therefore chose an explicit offline opt-in API with unchanged default rendering; no production-efficiency promotion is claimed.

## Final fixed-window replay

[Script](replay.py), [final result](REPLAY.json). **REPLAYED explicit opt-in experiment** over the existing E1 histories for `024310.txt` and `053591.txt`. Both case PLAN files confirm `compact_catalog_v2` and `phase_instructions_v1`. The baseline reconstructs existing M2b.1 plus M2c.1 on exact historical windows, instructions and schemas: **3,091,734 local input tokens**, matching `6d65d1b`.

Every attempt uses its contemporaneous manifest; no later evidence is used. The script checks byte-exact original serialization, manifest instruction equality, original provider schema equality, full descriptor/source expansion, visible refs, phase and idempotence. It simulates the actual new-policy → candidate-text dedup → new-policy sequence and the existing M2b.1 equality gate, separately from fixed-selection comparison.

| Scope | Attempts | Local input tokens before → after |
| --- | ---: | ---: |
| Final default behavior | 704 | 3,091,734 → 3,091,734 |
| Explicit opt-in experiment, all attempts | 704 | 3,091,734 → 3,091,667 |
| Supported proposals | 605 | 2,641,387 → 2,641,320 |
| Strict token gate selected | 11 | 68,470 → 68,403 |

Default equality follows the unchanged disabled branch plus exact frozen-base tests; it is not a claimed optimization. Opt-in saves **0.00217%** of whole-workload local input. Of 605 supported final-window proposals, **594** have nonpositive net reduction and keep their old body. The other **99** full/nonreview attempts are unchanged. Selected legend metadata alone counts 1,111 standalone tokens across 11 requests; that is a nonadditive descriptor metric, already included in net whole-message counts.

All 11 selected requests are in candidate-review profile; candidate-list navigation and frozen identity profiles have no selected historical cases. M2b.1 mapping selection remains **231 → 231**; composition interactions and regressed token cases are both zero. The four named historical query case/candidate case regressions (`053591.txt` with `030760.txt`, `086229.txt`, `045501.txt`; `024310.txt` with `064454.txt`) receive no new descriptor selection and retain every byte/ref. The inherited 64-scope replay remains **44 current + 3 union complete; 17 incomplete blocked**.

Both pinned assets are verified: tokenizer `0997f410c57a1f4e53b09e4be8f4a172d90edd9564368fb0847030937229b9f3`; chat template `af16f654968d47d09a6c604e00370b12dbc21f76456f59c9e98b82e84d9f6375`. Independent replay confirms digest `2ea925a6a7d3a1f41a2752398c871c3949d2370422a157658b50025942d50d49`. Last Main replay: 35.625 CPU seconds / 36.798878 wall seconds, including historical I/O, reconstruction and multiple counter checks; this is not incremental runtime latency.

All 704 attempts include historical retry/error/unknown cases. Local input estimates are distinct from provider-reported usage and billed cost; the three historical unknown billing cases remain unknown. Request count and output tokens are not reduced. Requests saved = 0. Model comprehension, repair/read-more behavior, live latency/caching/cost and COLIEE precision/recall/F1 remain unmeasured. Lossless schema reconstruction does not prove legal citation accuracy or identical future model choices.

## Tests and source binding

Final independent **17-module suite: 173 tests in 27.712 seconds**, with exactly **3 pre-existing missing historical case fixture errors and 6 skips**, no new failures/errors. Main final new module: **12/12 PASS in 3.887 seconds**. The complete suite is not labeled PASS.

The three errors are `Q22_032817`, `Q49_087624`, `Q47_018712` missing `case.json`, already reproduced on M1. The six skips remain prior tokenizer/pilot/corpus/shared-history dependencies. Old `test_compact_input_integration` and `test_shared_catalog_aliasing` require unavailable qwen36 tokenizer assets and are not included in the acceptance suite; their asset setup limitation was previously reproduced on the base lineage. No wrong tokenizer or replacement historical fixture was fabricated.

Committed tests cover:

- Complete descriptor roundtrip, absent/empty fields, bounds, uniqueness, additional-properties schemas, branches/conditionals and opaque literal objects. Valid/invalid argument examples before and after expansion have identical validator outcomes for unknown/duplicate refs, missing required/optional fields, types, bounds, extras and branches.
- Existing shared-ref compatibility, unsupported-keyword whole-payload fallback, malformed reserved metadata/tuples, collisions, renderer fallback and no-token-gain fallback.
- Eighteen catalog/instruction/mode combinations; real frozen-transport counts/spec verification, idempotence and cap rejection at `tokens - 1`. OpenRouter's request body and actual mocked Modal `send_frozen` retain the original enforcement schema; altered admitted spec is rejected before a second mock submission.
- Actually selected normal and forced frozen-fallback paths through preview, admission, receipt, crash/reopen and commit. A selected positive frozen conclusion retains original identity/ref checks and produces the same final verdict/context/schema. These are isolated mock/fixture requests, not operational receipts.
- Default disabled comparison against frozen **6d65d1b InputPolicy** across three catalogs and two instruction profiles: exact fingerprint/payload/tokens/spec, one freeze and no proposal call. Invalid flag types and unsupported catalogs are rejected.
- Standalone helper code binding via a mock byte-read mutation; only the helper's code hash changes and no file is modified. Operational import closure also includes the helper.

The independent reviewer additionally ran 10,000 seeded supported-schema trees (8,684 proposals), all exact roundtrip/idempotence, on the unchanged codec. This supplemental transient check is separate from the committed 173-test suite. Earlier draft/prototype runs and a corrected tester command typo are not relabeled as final acceptance. Agents resumed their existing checkpoints after a temporary workspace-credit block; the final code and suite were checked after restart without a model substitution.

## Actual prepare cost

[Benchmark script](prepare_benchmark.py), [54 raw samples](PREPARE_BENCHMARK.json): frozen 6d65d1b InputPolicy, current default OFF, and explicitly enabled codec, three repeats per scenario/admission. Same current Engine/M2b.1 path, same compact-v2 catalog, same fixture/overlap/duplicate guidance in all arms. Real pinned tokenizer/chat template are used in a pure local freeze proxy; no provider/campaign. Admitted medians, columns are **base → default OFF → opt-in**:

| Fixture | Fits | Tokenizer calls | JSON calls | Input tokens | CPU ms | Wall ms |
| --- | --- | --- | --- | --- | --- | --- |
| Small partial | 1 → 1 → 1 | 1 → 1 → 1 | 77 → 77 → 77 | 1152 → 1152 → 1152 | 93.750 → 78.125 → 78.125 | 85.390 → 78.344 → 90.498 |
| Full scope + overlap | 2 → 2 → 2 | 4 → 4 → 6 | 216 → 216 → 220 | 2104 → 2104 → 2104 | 156.250 → 171.875 → 187.500 | 177.390 → 173.488 → 195.298 |
| Same + 535 synthetic history entries | 2 → 2 → 2 | 4 → 4 → 6 | 216 → 216 → 220 | 2104 → 2104 → 2104 | 171.875 → 156.250 → 203.125 | 183.258 → 189.321 → 217.093 |

All samples retain **0 historical payload deepcopies**, zero preview budget checks, two admission budget checks, preview request delta zero and admission delta one. Enabled fitting adds local counting without a token benefit on these particular fixtures; the default does not add that count. The historical 605 proposal count is for final windows, not a claim of only one extra count for each complete Engine.prepare: M2a fit/menu and M2b.1 representation passes can multiply local trials. No extra provider request/admission is created by those trials.

Limits: tiny durable fixtures, optional 535 in-memory synthetic history entries, fixed execution order, instrumentation/tracemalloc/cache/external load and Windows timer granularity. The benchmark is a local freeze/token proxy, not production transport attestation; separate tests verify frozen transport/schema contracts. Default timing fluctuations do not establish a speedup.

## Reproduction and AG handoff

From this isolated checkout:

```powershell
$python = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
& $python -B -m unittest -v pipeline_v2.experiments.context_manager_v2.tests.test_review_schema
$names = @(
  'test_review_schema', 'test_compact_input_v2', 'test_review_instructions',
  'test_prompt_profiles', 'test_catalog_descriptor', 'test_model_view', 'test_current_catalog',
  'test_review_query_context', 'test_shared_query_source_context', 'test_review_evidence_dedup',
  'test_review_evidence_lifecycle', 'test_evidence_packet', 'test_evidence_continuity',
  'test_passage_review', 'test_merged_hardening', 'test_recovery_contract_regressions',
  'test_review_budget_view'
)
$modules = $names | ForEach-Object { 'pipeline_v2.experiments.context_manager_v2.tests.' + $_ }
& $python -B -m unittest @modules
& $python -B pipeline_v2/reviews/cm4_review_efficiency_m2c2/replay.py
& $python -B pipeline_v2/reviews/cm4_review_efficiency_m2c2/prepare_benchmark.py
git -c core.whitespace=cr-at-eol diff --check 6d65d1b
```

Replay/benchmark require the existing main-local audit helpers, pinned Qwen assets and two E1 histories. They fail when the recorded evidence is absent; do not create or prepare a campaign to replace it. For an **isolated fixture experiment only**, the Python constructor supports:

```python
policy = InputPolicy(offline_transport,
    catalog_profile='compact_catalog_v2', instruction_profile='phase_instructions_v1',
    review_schema_compaction=True)
```

Default construction omits that flag. No operational CLI/config enables it. No instruction is given to AG to deploy or turn on this experiment. A later operational comparison would need separate authorization and justified value, with [runbook](../../docs/CM4_AG_RUNBOOK.md), [monitoring](../../docs/CM4_AG_MONITORING.md), fresh validated code bindings/configuration and provenance-preserving campaign handling. Do not edit old pins or resume a sealed campaign using this changed source inventory.

New provider/helper calls, charged input/output tokens, retries, failed/unknown provider requests, remote latency and cost are all **0**, including rejected offline prototypes. Workspace agent usage is separate and was not measured as pipeline billing. Fixture usage/local tokenizer work is separate from billing; partial exploratory local CPU/tokenizer totals are not fully instrumented and are not savings. No query case selection, campaign prepare/READY/seal, migrate/resume, inference/deploy or Qdrant write occurred. No model/chunk/reranker/cap/guard/verdict/ref-identity/writer-context change.

**Stop after M2c.2 foundation; automatic optimization remains OFF.** Commit/push identity is given in final delivery. No main merge or force push.
