# AG handoff — P1.1a

Read `REPORT.md` and the package README/schema before historical replay. This branch adds offline tools only. AG owns P1.1b sample selection, historical revision checks, historical measurements and interpretation. Codex ran fixture/mock checks only.

## Worktree and interpreter

The implementation worktree is `E:\Git\coliee-case-retrieval\cache\codex_worktrees\p11-context-profiling` on `codex/p11-context-profiling`, starting at `7464f84324622f53f08f4a68248ea32ab07a205c`. The instruction revision is `be65bf83a26b828e24921fd8917cd5272b8f186e`. The existing interpreter is `E:\Git\coliee-case-retrieval\.venv\Scripts\python.exe` (Python 3.12.0). No environment installation or model change is required by the tooling itself.

Run from an isolated checkout of the delivered tooling revision. Use a fresh output directory on each invocation. Historical source bundles must remain read-only. Do not point scratch/output into a source bundle, campaign, or active R3.6 worktree. The profiler is an offline Python diagnostic, not an OS sandbox for hostile code.

## Interpretation

Keep historical live trace timing, replay at a verified historical revision and current-code replay separate. The outer `live.py` `compile_context` stage includes work surrounding `Engine.prepare()` and cannot be substituted with the measured Engine root. Missing revision, boundary, tokenizer, policy or recording evidence must be reported as a blocker; successful schema validation alone is insufficient.

Inclusive timings overlap. Use exclusive timings for additive attribution and retain the unallocated residual. Baseline/profile ratios include instrumentation overhead; they are not optimization savings. Allocation measurement is a separate run. Serialized bytes, Python allocation estimates and process RSS have different meanings. `UNKNOWN` is missing evidence, not zero.

`CompileFrame` cache is scoped to a single compile. Cache hits do not imply a cross-request warm cache. Runtime indexed query projection can avoid event scanning at this base, so use actual event visits. Analyze history-length growth within phase/mode and account for payload/candidate size before assigning a cause. Preserve errors, unfit outcomes and rejected samples in the handoff.

## Windows CLI recipes

Run from the delivered isolated checkout; replace every angle-bracket placeholder. Keep output and source bundle as disjoint directories. The existing shared venv interpreter can be used without linking or modifying another worktree.

```powershell
$python = 'E:\Git\coliee-case-retrieval\.venv\Scripts\python.exe'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling --help

# Synthetic tokenizer + actual Engine/InputPolicy rehearsal, with synthetic history.
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling make-fixture --output '<FRESH_FIXTURE_BUNDLE>' --scenario local_policy --history-events 4
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling inspect --spec '<FRESH_FIXTURE_BUNDLE>\replay.json'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling profile --spec '<FRESH_FIXTURE_BUNDLE>\replay.json' --output '<FRESH_FIXTURE_PROFILE>' --modes resume,sync,steady --repeats 3 --admit --allocation
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling summarize --inputs '<FRESH_FIXTURE_PROFILE>\report.json' --output '<FRESH_FIXTURE_SUMMARY>'

# AG historical replay: inspect the complete recorded bundle first.
# Repeat --prefix for each independently evidenced pre-turn boundary.
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling inspect --spec '<VERIFIED_RECORDED_BUNDLE>\replay.json' --prefix <FIRST_PREFIX> --prefix <MIDDLE_PREFIX> --prefix <LAST_PREFIX>
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling profile --spec '<VERIFIED_RECORDED_BUNDLE>\replay.json' --output '<FRESH_HISTORICAL_PROFILE>' --prefix <FIRST_PREFIX> --prefix <MIDDLE_PREFIX> --prefix <LAST_PREFIX> --modes resume,sync,steady --repeats 3 --admit --allocation
```

For a cold Engine construction measurement, create a query fixture with `--history-events 0` and use `--modes cold`. Cold mode requires the initial header-only boundary. It does not flush OS caches or start a fresh interpreter. Resume reconstructs the captured durable prefix; sync explicitly invalidates and rebuilds the runtime projection; steady performs a non-admitting warmup before the measured prepare. Constructor/tokenizer initialization and warmup remain outside the primary Engine.prepare timing.

`--admit` writes only inside disposable isolated copies. It exercises the actual admission path but sends no model request. Omit it for preview measurements and keep preview/admission results separate. `--allocation` adds a third independent replay rather than contaminating primary timing with tracemalloc.

An events ledger or trace alone is not a complete recorded bundle. Follow the package input contract for exact constructor/policy options, recorded tools, raw sources, tokenizer assets, revision hashes, pre-turn boundaries and historical admission/manifest evidence. Missing recordings are blockers; AG must report them rather than invent return values, change policy/model, or relabel a current-code replay as historical parity.

## Profiler overhead and confidence

Use paired **uninstrumented** wall/CPU values as the primary replay latency measurements. The Python call profiler deliberately records nested call counts and inclusive/exclusive wall/CPU attribution, with a signed unallocated residual. Its callback bookkeeping is charged to surrounding intervals; exclusive categories describe the instrumented execution and are not unbiased production proportions. Do not subtract a global overhead ratio from individual functions. The initial small query rehearsal showed roughly sevenfold wall overhead; final fixture figures are recorded separately below. These observations establish that overhead must be retained, not that any production operation has that multiplier.

RAM fields are sampled process RSS before/after the measured root; peak RSS is UNKNOWN. The separate tracemalloc pass estimates Python allocations only. Deepcopy visit counts include memo hits and are not unique allocated-object counts; unknown copy bytes/unique allocations remain UNKNOWN. No heavy serialization or diagnostic tokenization is added inside the primary measurement solely to manufacture these numbers.

Baseline and profiled samples share the same offline safety guard, exact replay adapter and token-call observer. Baseline disables the call-tree profiler and event-iteration hooks; it is a controlled replay baseline, not a live production timing. Token observation hashes inputs of existing calls and never requests an additional tokenize. Native local tokenizer work and exact recorded token lookup are different counter modes and must stay in separate summary groups. Recorded lookup timings cannot identify native tokenization cost.

Function rows retain source file, line and symbol. Category names are diagnostic heuristics over those symbols, not new production tracing boundaries. Check function rows before assigning a bottleneck, and use the exclusive category sum only with the residual and profiler-overhead limitations above. Constructor/tokenizer setup and explicit sync are separately timed lifecycle scopes; call-tree attribution is focused on the Engine.prepare root.


## Accepted tooling revision and checks

Tooling implementation SHA: `0f625816a8a6ff3d6e217b5ad2c485a05e0094b8`. The delivery branch contains a subsequent documentation/evidence commit; its toolkit bytes are identical and covered by `CHECKSUMS.sha256`. Use the full delivery HEAD provided in the handoff response, and retain `git rev-parse HEAD` alongside AG measurements.

Tester_advanced acceptance: PASS for P1.1a fixture/mock scope, with no remaining confirmed blocker. Main reproduced 10 final CLI pairs with admission/allocation parity and unchanged sources. `FIXTURE_VALIDATION.json` records compact measurements and hashes; `REPORT.md` distinguishes all test rounds. No historical audit result is claimed.

Re-run tests using the command in REPORT.md. Verify the delivered checksums from repository root before measurement:

```powershell
& $python -B -c "import hashlib,pathlib; p=pathlib.Path('pipeline_v2/reviews/cm4_p11_context_profiling/CHECKSUMS.sha256'); rows=[s.split('  ',1) for s in p.read_text().splitlines() if s]; bad=[n for h,n in rows if hashlib.sha256(pathlib.Path(n).read_bytes()).hexdigest()!=h]; print({'files':len(rows),'mismatches':bad}); raise SystemExit(bool(bad))"
```

The Python audit callback is installed once per CLI process and inactive outside its guarded scope; active writable-root state, call profiling, event hooks and transport observers are restored. Run measurements through the standalone CLI in a disposable process. Avoid importing the diagnostic into a live production process. The profiler does not attach to any live process.
