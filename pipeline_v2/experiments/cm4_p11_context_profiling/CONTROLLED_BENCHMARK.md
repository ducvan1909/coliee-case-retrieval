# P1.2a controlled benchmark tools

This is a synthetic fixed-policy experiment, not historical production replay.
Actual Engine.prepare, DualSearch fusion, InputPolicy, local tokenizers library,
selector and install_controller_budget(provider_usage=True) are used. Hybrid/rerank
results, raw source bytes and model replies are deterministic local mocks. The
pinned tokenizer vocabulary is synthetic. Cloud cache visibility hooks are absent.
Policy is fixed at pool/review/search 50, input cap 8500 and output cap 1024.
This explicit fixture policy differs from production defaults.

```powershell
$python = '<PRIMARY_REPO>/.venv/Scripts/python.exe'
Set-Location '<TOOLING_WORKTREE>'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling matrix --output '<FRESH_PLAN>' --seed 1729 --repeats 5
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling build-matrix --matrix '<FRESH_PLAN>/MATRIX.json' --output '<FRESH_FIXTURES>' --points reference-review
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling validate-matrix --fixtures '<FRESH_FIXTURES>/FIXTURES.json'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling run-matrix --fixtures '<FRESH_FIXTURES>/FIXTURES.json' --output '<FRESH_RUN>' --points reference-review --repeats 5 --allocation
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling summarize-matrix --inputs '<FRESH_RUN>/RUNS.json' --output '<FRESH_SUMMARY>'
```

Planning creates 31 OFAT points without constructing fixtures; use --groups or
--points for selected construction/execution. No Cartesian sweep. Codex tests only
small fixtures; AG owns the full matrix after resource availability is checked.
Independent paired prepare passes reuse P1.1a instrumentation/parity and include
actual admission. Allocation is a third independent replay, outside primary clocks.
Steady mode has a non-admitting warmup per pass; CompileFrame is still per-operation.
Cold Review/Retrieval is UNSUPPORTED rather than an invented header-only Review.

History is built through real admissions, deterministic known synthetic reply
telemetry and ordinary Engine dispatch/reducers. Stable-state navigation repeatedly
returns to candidates and opens the same candidate, retaining nearly fixed active
working evidence; requests/receipts/usage/catalog metadata can still grow. Growing
history selects deterministic fresh source spans through read_case_passages and native
continuation actions, then concludes candidates and opens remaining visible candidate cases; exhausted
policy/menus are UNSUPPORTED. Event levels are minimum targets: actions cannot be
split to hit an exact event count. Actual event count and co-varying state counts
must be used in analysis. No empty event padding or direct context mutation occurs.

Evidence levels change generated source/lead widths at fixed policy. Actual delivered
bytes/spans may be clamped by fitting; never treat target labels as measured doses.
Fullness uses bounded evidence-width attempts at the same 8500 cap. A target outside
five percentage points is UNSUPPORTED and records actual ratio. Targeting never
shrinks the cap. Pre-fit token count is UNKNOWN because nested planners lack a
single canonical pre-fit point. Actual counter/native tokenizer input hashes,
bytes and return values are observed without extra tokenization inside timing.

Seed identity covers recipe/source bytes and stable active projection. Native event
timestamps/action elapsed values and hashes bound to them remain observed volatile
artifacts; no ledger or manifest is rewritten to force deterministic byte hashes.
Validation recomputes metrics off-timing, checks revision/hashes/boundary/control
identity, and actual phase/mode/candidate/evidence/token/active projection counts.
Summaries exclude failed report/parity/allocation/cleanup and non-ready outcomes.
Median/total are given, p95 only for at least 20 samples. Do not infer live savings.

Costs: each repetition performs two primary prepares (baseline/profiled), plus one
allocation prepare if selected. Steady adds one warmup per pass. Fixture creation
adds one admitting prepare per ordinary scripted action plus previews and bounded fullness
attempts. MATRIX.json records nominal upper-bound paired counts; actual construction
and unsupported points are reported separately. Provider/helper requests and costs
are zero. No production/native historical adapter, campaign or B2/B3 change is made.

Every MATRIX/FIXTURES/RUNS/SUMMARY bundle contains CHECKSUMS.json covering its
manifest and artifacts. Treat the bundle as immutable. Validation verifies checksums
and schema before replay. Selected run validation checks the manifest and selected
point artifacts; it does not replay or hash unrelated point trees. A partial failed
recipe retains its event ledger, actual state counts, setup prepares, observed token
trajectory and synthetic usage, errors and retry count. Provider usage stays zero.
Summary rows carry an explicit comparability identity (runtime source hashes/revision,
seed, fixed policy, actual controls, spec hash, prefix, admission and lifecycle).
Different identities remain separate rows, including across input bundles. Allocation
cleanup/non-ready failure excludes the sample from speed statistics.
