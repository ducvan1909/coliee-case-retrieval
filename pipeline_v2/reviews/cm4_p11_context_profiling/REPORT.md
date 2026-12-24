# P1.1a — Production Context Profiling Tools

Scope: offline tools only. Implementation starts from `7464f84324622f53f08f4a68248ea32ab07a205c` on `codex/p11-context-profiling`, in an independent worktree. Instructions and the P1.1a prompt were read at `be65bf83a26b828e24921fd8917cd5272b8f186e`.

## Evidence and interpretation

Read the P1 `REPORT.md`, `MEASUREMENTS.json`, `LIFECYCLE_TABLE.csv` and checksum manifest in `pipeline_v2/reviews/cm4_p1_review_performance_ag_20261223/`. Verified all three checksums locally on 24 December 2026. No historical profiling audit was run by Codex.

P1 observes increasing historical `compile_context` stage wall time. It does not identify the exclusive contribution of context copies, query projections, fitting or tokenization, and does not establish the projected savings. At the requested base, `query_review.queries()` uses `runtime.queries` when its events argument exposes the runtime; only the fallback branch iterates the event list. Actual event visits must therefore be measured rather than inferred from history length times call count. The historical revision and the current replay revision must remain separate.

`context_manager_v2/live.py` wraps warning construction, the timed `Engine.prepare()` call, timing annotations and compile-cache trace emission in the outer `compile_context` stage. Engine timing does not reproduce that outer stage. A compile occurrence is not proof of a submitted model request.

## Boundaries

Only `pipeline_v2/experiments/cm4_p11_context_profiling/` and this review directory may change. Production source, runner, prompts, policies, pins, sealed artifacts and source ledgers are unchanged. R3.6 worktrees and their running suites are outside this task. Codex validation uses local fixture/mock data; AG owns historical measurement and interpretation. No optimization or P1.1b audit is included.


## Delivered implementation

Tooling implementation SHA: `0f625816a8a6ff3d6e217b5ad2c485a05e0094b8`. Branch: `codex/p11-context-profiling`. The subsequent handoff commit changes documentation/evidence only; the toolkit bytes are covered by `CHECKSUMS.sha256`. Checked on 24 December 2026, approximately 17:04 Vietnam time.

The package provides `make-fixture`, `inspect`, `profile` and `summarize`, two JSON schemas and 16 local tests. It invokes actual Engine.prepare on independent baseline/profiled/allocation copies. Reports retain nested inclusive/exclusive wall and process CPU clocks, signed unallocated time, RSS samples, actual forward/reverse/index/slice event reads, query index/fallback counters, deepcopy calls/visits, fitting calls, native compile-cache metrics, observed tokenization, payload bytes and candidate case counts. Setup, tokenizer/Engine initialization, sync, warmup and primary prepare timing are separate.

The data-only recorded adapter accepts recorded Engine options/tools/sources and actual InputPolicy with pinned local tokenizer assets. Missing recordings, wrong revision, invalid boundary, unmatched manifest or incomplete assets produce BLOCKED/UNKNOWN rather than fabricated parity. Source SQLite with unbound nonempty WAL/journal is rejected. It is not a general campaign importer; unavailable constructor, tools or recovery callback evidence remains an input-readiness limitation for AG.

Instrumentation parity compares the complete result/payload/manifest, refs/spans/permissions, action schema/menu, state/context, admission, errors and counter/native tokenizer call sequences. Only top-level append timestamps of new admission events are normalized. Historical output equivalence additionally requires the captured manifest/payload/tokens/request/excerpts and prefix to match; a fixture PASS does not establish production semantic quality.

## Executed validation

- Implementer: complete then-current 15-test suite PASS (50.480 seconds). After the final narrow malformed-input fail-fast patch, four affected tests PASS (11.611 seconds), including malformed top-level/counter types, input integrity, missing constructor and positive recorded replay. The delivered suite contains 16 tests; these figures are separate runs, not a summed unique-test count.
- Tester_advanced: independent 9-test reviewer suite PASS (37.397 seconds), with phase/source integrity, nested timing, event scans, no egress/source writes, cache, native tokenizer and grouping cases. Final targeted checks passed for recorded replay/full manifest, exact-token miss, schemas, all lifecycle modes with admission/allocation, WAL/journal, malformed inputs and phase mismatch. No confirmed blocking finding remains.
- Main: final CLI rehearsal PASS for 9 native synthetic tokenizer/InputPolicy pairs (3 repetitions each resume/sync/steady) plus 1 cold query pair, each with admission and a separate allocation pass. All instrumentation and allocation comparisons PASS; source unchanged; summary contains 3 separate native lifecycle groups. Both schema definitions and all four final replay/report files were independently validated.
- Final staged diff whitespace check PASS after normalizing only newly added toolkit/handoff files to LF. No production source or existing report was normalized or edited.

Exact fixture evidence, output hashes and local paths are in `FIXTURE_VALIDATION.json`. Main's native baseline median wall times were 27.655 ms resume, 23.954 ms sync and 22.496 ms steady; corresponding median profiler ratios were 6.305, 6.579 and 6.548. These tiny synthetic samples are diagnostic rehearsal only. P95 remains UNKNOWN. Provider/helper requests, provider input/output tokens, provider latency and provider cost are all zero; error/unfit runs remain represented in the tested reporting paths.

Reproduce the shipped tests from the isolated checkout:

```powershell
$python = 'E:\Git\coliee-case-retrieval\.venv\Scripts\python.exe'
& $python -B -m unittest pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_profiling -v
```

The ignored reviewer script used during development is `cache/p11-reviewer/checks.py`; it is not a distributed dependency. Its methodology and regressions are covered by shipped tests and the reviewer evidence above. CLI reproduction and historical input requirements are in `AG_HANDOFF.md` and the package README.

## Limits and stop point

Use paired unprofiled replay timing as the latency baseline. Profiler callbacks bias function attribution; exclusive categories are not unbiased production proportions. Process/OS coldness, peak RSS and unique deepcopy allocation bytes remain UNKNOWN. Recorded token lookup cannot measure native tokenizer cost. Recorded tool computation/I/O is outside the Engine replay measurement. The Python audit guard covers trusted-code accidental effects, not hostile native extensions; the expected measurement is single-threaded.

Codex did not audit historical prefixes, select query cases, prepare/seal/resume a campaign, infer, deploy or optimize. Production, runner, prompts, policies, models, pins and R3.6 worktrees/suites were not changed. The general CM4 entry was deliberately left unchanged because the P1.1a prompt explicitly restricts additions to the toolkit and this review directory. AG receives the tools/input contract for P1.1b. Stop after P1.1a.
