# P1.1a.1 source readiness checker

`check-source` checks metadata before any historical replay builder or native
adapter is authorized. It never imports the selected runtime, constructs Engine,
runs prepare/profiling, writes replay.json, copies corpus/index data, accesses
credentials or calls providers/services. Existing profiling commands are unchanged.
AG owns checking the locked 48 historical samples after handoff. The commands below
use placeholders; Codex validation uses only the synthetic producer.

```powershell
$python = '<PRIMARY_REPO>/.venv/Scripts/python.exe'
Set-Location '<TOOLING_WORKTREE>'
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling make-source-fixture --output '<FRESH_SYNTHETIC_ROOT>' --scenario positive
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling check-source --samples '<FRESH_SYNTHETIC_ROOT>/SAMPLE_LIST.json' --source-root '<FRESH_SYNTHETIC_ROOT>/source' --runtime-checkout '<FRESH_SYNTHETIC_ROOT>/runtime' --output '<FRESH_RESULT_OUTSIDE_INPUT_TREES>'
& $python -B -m unittest pipeline_v2.experiments.cm4_p11_context_profiling.tests.test_source_readiness -v
```

AG's locked-list invocation:

```powershell
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling check-source --samples '<PRIMARY_REPO>/pipeline_v2/reviews/cm4_p11_context_ag_20261224/SAMPLE_LIST.json' --source-root '<PRIMARY_REPO>' --runtime-checkout '<INDEPENDENT_RUNTIME_CHECKOUT>' --output '<FRESH_READINESS_RESULT_OUTSIDE_INPUT_TREES>'
```

Independent one-request diagnostic (mutually exclusive with `--samples`, so it
cannot silently drop rows from a locked list):

```powershell
& $python -B -m pipeline_v2.experiments.cm4_p11_context_profiling check-source --source-root '<PRIMARY_REPO>' --runtime-checkout '<INDEPENDENT_RUNTIME_CHECKOUT>' --source-run 'cache/cm4-runs/<SOURCE_RUN>' --case '<QUERY_CASE_DIRECTORY_KEY>' --request-id '<FULL_64_HEX_REQUEST_ID>' --output '<FRESH_DIAGNOSTIC_RESULT_OUTSIDE_INPUT_TREES>'
```

The source root is the repository/assets root. The source run is taken unchanged
from the locked list's `source_run`; overriding it with a different value is refused.
The runtime checkout and output must be independent of source inputs; output must
be fresh and outside both source/runtime trees. Git HEAD is first observed, then
fixed read-only `cat-file -t` and `ls-tree` commands verify local objects. No lazy
fetch, Git prompts, optional locks, global/system user Git config or network protocol
is allowed. Runtime Python/config/hooks are never executed. If local objects are
unavailable the revision proof is MISSING, not fabricated from a HEAD string.

The checker retains every original sample row, extra key, duplicate and original
JSON pointer/index; `selection.original` preserves the complete decoded document.
`selection.sha256` is the exact input file byte hash; `canonical_sha256` is separate.
Malformed leaf rows become blocked result rows. Invalid top-level sample structure
produces a structured CLI error. No sample is selected or substituted by the checker.

Resolution intersects query case, requested compile turn, request prefix/full ID,
and the full request link inside the same compile span with ledger admission and
manifest. A prefix collision can be disambiguated by unique joint full-ID/span
proof. Conflicting span links, duplicate admissions and remaining ambiguity block.
Compile turn is counted only within the trace's compile stage delimiters, never
used to join independent streams by index. The cutoff is admission.seq-1 and its
canonical prefix digest must match manifest.source_revision. This digest is not a
Git revision. Next admission/manifest/payload are output references only.

Preturn mode comes from a guard with exact cutoff seq and prefix hash, cross-checked
with prefix context. Output/timing mode is separate: automatic query-view changes
such as query -> query_span require admitted automatic-view binding. Warning None
requires linked guard proof; non-null cycles/no-progress/recovery spans are derived
without rerunning guard code. A continuing source does not automatically require a
new authorization for every later clean request. Recovery-gated requests require
branch-specific target/prefix evidence; unsupported formats remain blocked.

Outputs: `SOURCE_CHECK.json`, `SAMPLES.csv`, `FIELDS.csv`, `CHECKSUMS.json`.
`source-readiness.schema.json` defines output fields; `source-samples.schema.json`
describes the AG input shape. Each field reports AVAILABLE,
DERIVABLE_WITH_PROVENANCE, MISSING or INCOMPATIBLE, with evidence path/pointer,
sequence, byte hash, runtime revision, derivation and blocker. `CHECKED` means the
metadata checks completed with all required source fields sufficient; it does not
mean the adapter works. `CHECKED_WITH_BLOCKERS` exits 2; `CHECKED` exits 0.
`parity_certified`, `operational_ready` and `profiling_authorized` always remain false.

Required semantic inputs, transient timing state and existing adapter capabilities
are separate. Native OpenRouter renderer, class-sensitive MapFirst tools,
selector/budget/cache hooks and invocation/continuation support remain known
INCOMPATIBLE capabilities of the existing P1.1a recorded adapter. Those rows do not
inflate the number of samples missing source evidence. Original warm-process/OS
cache residency is UNKNOWN/MISSING in a non-required timing row, and does not block
a future controlled replay merely for lacking exact historical timing residency.
Cache state affecting decisions or read permissions is mandatory. It must be tied
to the prefix; final result files or timestamps cannot prove prior visibility.
An empty ready set can be derived from the absence of approved prefix permits under
the pinned ready rule. Otherwise missing permission/closure/acceptance proof blocks.
An invented empty snapshot is not sufficient to negate approved permits.

Pin domains remain separate: RUN source closure, PLAN epoch and inherited header
code-binding subset. A header subset is valid when its scoped pins match; inherited
conflicts require independent original/reviewed lineage evidence, not the header's
own repeated binding. Mandatory primitive identity/budget/adaptive schemas and
policy/header/frozen API/tokenizer/counter hashes are cross-checked without importing
runtime classes or tokenizing. Raw query/candidate closure includes prefix candidates
and hits/open refs, not only excerpts. Selected navigation closure follows accepted
full manifest -> passages seal/manifest -> navigation seal/manifest/registry ->
case records, checking case/source hashes and UTF-8 byte spans. Arbitrary empty
JSON files named navigation/manifest do not establish this closure. Unsupported
metadata formats are reported explicitly; full native tools/index/M1 execution
or parity certification remains outside this checker.

Source SQLite is streaming-hashed and opened `mode=ro&immutable=1`; nonempty WAL or
journal sidecars are rejected first. No source checkpoint/sidecar is created.
Every read artifact's identity and hash are checked again before output. Symlink,
traversal and credential paths are rejected. Hashing scope is per-source code pins
and selected raw/navigation/tokenizer/proof metadata, not the entire corpus/index.
Reports contain hashes and metadata locations, not source passages or prompts.
All checker provider/helper request/token/latency/cost counters are zero.

First/middle/last comparability is separate from row retention. Three repeated
copies of the same boundary remain three rows, but `repeated_boundary` is true and
longitudinal comparability is false. No performance/savings conclusion follows.

Synthetic scenarios include positive, mode_transition, prefix_collision (unique
joint proof), ambiguous_collision, wrong_mode, missing_manifest, wrong_pin,
off_by_one, future_cache, warning, continuation, clean_continuation and corrupt.
These are small metadata-only fixtures with their own local Git object tree,
not prepared historical campaigns or replay bundles.
