# P1.1a offline Engine.prepare profiler

Run from the isolated checkout using the original repository virtual environment.
AG owns historical sample selection/audit. Codex checks synthetic fixtures only.
This tool never calls the production runner runtime factory, provider, retrieval,
campaign preparation or deployment. It changes no production code.

```powershell
$python = '<PRIMARY_REPO>/.venv/Scripts/python.exe'
Set-Location '<P11_WORKTREE>'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling --help
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling make-fixture --output '<FRESH_FIXTURE>' --scenario review --history-events 4
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling inspect --spec '<FRESH_FIXTURE>/replay.json'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling profile --spec '<FRESH_FIXTURE>/replay.json' --output '<FRESH_MEASUREMENT>' --modes resume,sync,steady --repeats 3 --admit --allocation
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling summarize --inputs '<FRESH_MEASUREMENT>/report.json' --output '<FRESH_SUMMARY>'
& $python -B -m unittest pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_profiling -v
```

CLI emits JSON/CSV and SHA-256 checksums; BLOCKED/FAIL exits 2. It measures actual
Engine.prepare including runtime_operation sync. live.py compile_context includes
additional work and is a different metric. Missing measurements are UNKNOWN.
A parity PASS does not imply successful preparation or historical equivalence:
inspect execution_status, errors and historical_equivalent. Equal unexpected
exceptions cause BLOCKED. Expected synthetic exception/unfit outcomes retain clocks.
All provider/helper request/token/latency/cost counters are zero under the guard;
offline estimated tokens are separate. No quality/COLIEE conclusion follows.

## Verified input

See replay.schema.json. Bundle-relative artifact paths cannot escape the bundle.
Each baseline, profiled and optional allocation pass copies declared assets into
an independent temporary root, creates a new SQLite DB with only the selected
prefix, and hashes source artifacts/spec before and after. The future event
suffix is not supplied to Engine. Next-event evidence is inspected outside replay.
Output must be fresh and outside/away from the source bundle.

source_revision is a full historical runtime SHA. runtime_files maps every tracked
pipeline_v2 Python source (excluding this toolkit) to SHA-256. Inspection compares
current files to both declared hashes and Git blobs at that SHA. Missing revision,
hash or file means UNKNOWN/BLOCKED, even for unrelated tracked Python changes.
Exact historical replay needs an isolated checkout at the original runtime SHA
with this toolkit copied into it; never relabel historical revision to pass a gate.
This CLI does not orchestrate historical checkouts or modify pins.

Each boundary declares prefix (event count), prefix_sha256 over canonical events,
position immediately_before_prepare, phase and mode. Historical evidence requires
the immediately following captured request_admitted event, its proof.event_sha256,
and a hash-listed proof.manifest. That manifest must bind prefix, request, payload
and original admission. A single trace cannot establish state. Only explicitly
synthetic fixtures may use an end-of-prefix fixture_checkpoint proof. Restored
runtime phase/mode must match labels; coarse phases query/survey/retrieval/review
remain separate from exact context mode.

## Recorded adapter

adapter recorded_engine constructs the real Engine from data-only recorded
constructor arguments: original identity/config/tools/initial_observation/
query_excerpt/execution_mode and original Engine options. Budgets/config decode to
actual dataclasses. Historical execution_mode live is preserved because the flag
affects admission/header semantics; it does not itself send inference. Engine
checks the original frozen run config. No policy, gate or callback is fabricated.

Use original manifests, run header and recorded read-only tool artifacts. raw_sources
maps query case/candidate case IDs to hash-listed relative source files. Tools are
recorded_object values containing attributes and methods dictionaries. Methods map
fingerprint({'args': [...], 'kwargs': {...}}) to exact recorded return values.
Missing calls fail with a blocker; they never retrieve anything. Nested objects
can describe read-only query trees/backend metadata. Typed results:

```
{'__type__': 'excerpt', 'value': <SourceExcerpt fields without ref>}
{'__type__': 'tool_result', 'value': {observation, excerpts, candidates, source_requests}}
{'__type__': 'recorded_object', 'attributes': {...}, 'methods': {...}}
```

This is not an arbitrary campaign importer. Missing constructor/tool/recovery
callback evidence remains BLOCKED. AG must return missing functionality/evidence
to Codex, not invent recordings or write an adapter script. No CLI creates such
evidence from an incomplete trace. Recorded tool methods' original computation/
I/O is excluded; Engine code and actual tokenizer/fitting can be measured.

For actual tokenizer/fitting profiling use counter.mode local_qwen with original
complete model_profile, tokenizer_dir, instructions, tokenizer_fingerprint and
prompt_fingerprint. Hash-list copied tokenizer.json and chat_template.jinja.
Actual ProfiledQwenTransport validates local assets; remote_factory always raises.
constructor.input_policy is the original InputPolicy keyword dictionary; actual
InputPolicy uses that transport. No download or tokenizer substitution occurs.
Fingerprint-dependent tokenizers/Jinja versions must match. Alternatively recorded
counter mode maps SHA-256 of exact count input bytes to integer counts. It checks
count equivalence, but native tokenizer time is UNKNOWN; InputPolicy refuses that
substitution. fixture_bytes is restricted to synthetic fixtures.

## Interpreting measurements

Wall/process CPU clocks are nanoseconds. RSS before/after/delta are actual process
memory when psutil is present; RSS peak is UNKNOWN. Inclusive times overlap.
Only exclusive function/category rows partition the measured interval; signed
unallocated residual exposes hook/clock boundary error. Deepcopy helpers all fall
in deepcopy. Callback overhead remains visible and is measured by paired delta/
ratio, never assumed/subtracted. Repetitions alternate baseline/profile order.
The Python profiler covers the calling thread; native/worker internals are opaque.
Process CPU includes process activity. Run alone, without competing suite load.

cold requires the header-only initial boundary and fresh Engine/tokenizer objects;
resume restores a captured durable prefix; sync additionally invalidates and times
explicit synchronization; steady performs one non-admitting warmup before prepare
with no durable suffix. Cold interpreter/OS cache state remain UNKNOWN. Copying,
tokenizer/Engine initialization, explicit sync, warmup and prepare clocks are
separate. CompileFrame cache is recreated per prepare, including steady mode;
steady does not imply cross-request CompileFrame reuse.

Counters distinguish actual EventLog forward/reverse yields and index/slice reads,
query fallback yields and runtime-index fast-path calls. Zero query event yields
on the index fast path is valid; len(events)*calls is never substituted. Deepcopy
recursive object visits include memo hits and are not unique allocations. Unique
copy objects/copy byte volume remain UNKNOWN. Fitting calls are keyed by source
method, native last_compile_cache gives actual hit/miss/source/frame/verification
counts. Counter/native tokenizer input sequences are observed without adding
tokenization. Payload serialized bytes and candidate case count are separate from
RAM. Diagnostic observations/semantic hashing occur outside prepare timing.

--allocation performs a third independent tracemalloc replay, excluded from primary
timing. Python traced allocation bytes are not RSS or serialized bytes. Conflicting
caller profiling/allocation tracing is refused and preserved. Hooks are restored
on errors. Process-wide Python audit guard rejects network/process creation and
writes outside scratch, including ordinary child-thread writes. It guards trusted
code against accidental effects; it is not an OS boundary against hostile ctypes/
extensions. Single-thread measurement is expected.

Parity compares whole payload/manifest, refs/spans/permissions, menu/schema, state,
context, admission events, errors and exact observed counter/native tokenizer
sequence/count. Only top-level at_utc in newly appended ledger events is normalized;
original prefix and all nested/source timestamps remain exact. Full code/source
bindings are never normalized. Historical equivalence additionally requires the
complete captured manifest/payload/token count/request ID/excerpts to match.
Missing evidence keeps it false even if instrumentation parity passes.

Summary groups include spec SHA, prefix SHA, query case ID, runtime SHA, admission
and counter mode, phase, exact context mode and lifecycle mode. Equal event counts
do not establish equal state. Non-equivalent historical samples are excluded with
reasons. Median/total are reported; p95 is UNKNOWN below 20 samples. Examine payload,
candidate count and phase before assigning growth to history. No savings extrapolation.

Synthetic scenarios: query; survey (actual model-controlled Survey); retrieval;
review; review_policy (actual InputPolicy with byte-count mock); local_policy
(actual InputPolicy and actual pinned synthetic local tokenizer); unfit; exception.
Synthetic history consists of matched no-tool action records, not real request/
provider history. Fixtures exercise code, not production corpus/model quality.

## Recorded bundle template (values require recorded evidence)

The following is a field map, not executable configuration. All `<...>` placeholders
must come from the original source artifacts; use inspect before profile. When a
required artifact is absent, keep the audit blocked. The positive recorded-adapter
fixture test provides a complete synthetic construction and admission parity example.

```json
{
  "version": "cm4-p11-replay-v1",
  "adapter": "recorded_engine",
  "purpose": "historical_replay",
  "source_revision": "<FULL_RUNTIME_SHA>",
  "runtime_files": {"<TRACKED_RUNTIME_PYTHON_PATH>": "<SHA256>"},
  "events": "events.json",
  "artifacts": {
    "events.json": "<SHA256>",
    "next-manifest.json": "<SHA256>",
    "query-case.txt": "<SHA256>",
    "tokenizer/tokenizer.json": "<SHA256>",
    "tokenizer/chat_template.jinja": "<SHA256>"
  },
  "raw_sources": {"<ORIGINAL_QUERY_CASE_ID>": "query-case.txt"},
  "counter": {
    "mode": "local_qwen", "tokenizer_dir": "tokenizer",
    "model_profile": {"<ORIGINAL_MODEL_PROFILE>": "<VALUE>"},
    "instructions": "<ORIGINAL_INSTRUCTIONS>",
    "tokenizer_fingerprint": "<ORIGINAL_FINGERPRINT>",
    "prompt_fingerprint": "<ORIGINAL_FINGERPRINT>"
  },
  "constructor": {
    "identity": {"<ORIGINAL_HEADER_IDENTITY>": "<VALUE>"},
    "config": {"<ORIGINAL_ADAPTIVE_CONFIG>": "<VALUE>"},
    "tools": {"__type__": "recorded_object", "attributes": {}, "methods": {}},
    "initial_observation": {"__type__": "tool_result", "value": {}},
    "query_excerpt": {"__type__": "excerpt", "value": {}},
    "execution_mode": "live",
    "input_policy": {"<ORIGINAL_INPUT_POLICY_OPTIONS>": "<VALUE>"}
  },
  "boundaries": [{
    "prefix": 1,
    "prefix_sha256": "<CANONICAL_CAPTURED_PREFIX_SHA256>",
    "position": "immediately_before_prepare", "phase": "survey", "mode": "query",
    "proof": {"kind": "next_admission", "event_sha256": "<SHA256>", "manifest": "next-manifest.json"}
  }]
}
```

Provide every runtime file and every required candidate case raw source, not only
the illustrative query case entry. For SQLite inputs, a nonempty `-wal` or `-journal`
sidecar is rejected: supply a closed checkpointed standalone copy or hash-verified
JSON. Source SQLite is opened read-only and never checkpointed by this tool.

## P1.1a.1 source readiness

The metadata-only `check-source` and `make-source-fixture` commands are documented in
[SOURCE_READINESS.md](SOURCE_READINESS.md). They do not build historical replay
bundles or fix the existing adapter incompatibilities. Use that checker handoff
before considering any historical profiling; AG owns the locked-list source audit.

P1.2c C0/C1 paired CLI: [PAIRED_BENCHMARK.md](PAIRED_BENCHMARK.md).
