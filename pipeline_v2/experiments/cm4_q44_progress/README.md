# Q4.4 offline progress observer

Run from the repository root using the existing local virtual environment:

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q44_progress
```

`--input` selects a byte-identical Q4.2 locked artifact directory. `--output` selects a directory containing the predeclared `CONFIG.json`; the default is `pipeline_v2/reviews/cm4_q44_progress/`. Replay verifies Q4.2's lock and checksums before processing. It never imports the production runtime, starts a controller or calls a provider.

`adapt(row)` constructs the frozen `Observation` allowlist. Evidence and offered permissions are from the payload before action t; canonical state deltas are available after action t. The observer emits after t, before t+1. It does not read `next_action`, final session state, stop reasons, remaining length or benchmark labels. `Detector.update(observation)` is the streaming API. State is isolated by session, need and candidate case, with monotonic session ordinals and no consecutive streak carried over a scope switch.

Three consecutive reads without measured progress produce an advisory diagnostic. New coverage, new authority/grants, first target/context combinations, first context reacquisition, newly unproven displays, canonical progress and non-read actions reset the streak. Unknown exact proof suppresses a warning. Context/permission signatures retain source identity; wire aliases are not identity. Arbitrarily repeated legitimate comparison cannot be established from byte overlap: every warning retains UNKNOWN semantic utility. Memory grows with distinct observed signatures; this prototype does not define production retention limits.

The action-name baseline only counts consecutive equal action names per session. Its threshold is independently configured. Benchmark labels exist only in the scorer, after predictions. Known tail detection is not a blind evaluation; two CONTEXT tails are conservatively missed because changing offered cite authority repeatedly resets the streak. Do not tune against this diagnostic sample or claim savings from remaining observed charges.

PREDICTIONS contains deterministic decisions. METRICS contains nondeterministic per-step detector CPU/wall, adapter/baseline wall and Windows whole-process working set samples. Process working set is not detector allocation. VALIDATION records all-prefix invariance and input/code/config hashes. BENCHMARK reports segment detection, early warnings, completed-session warning ordinals, and inclusive/exclusive observed costs through segment end. No warning means no cost sample, represented as null.

This module does not change menus, grant rights, select verdicts, reject actions, pause, stop or resume anything. Future integration needs a separately authorized live adapter with explicit complete grant snapshots, payload delivery proof and independently reviewed warning behavior. In particular, distinguish changing offered cite enums from actual authority grants before attempting to improve the two missed CONTEXT tails.
