# R3.6a read-only prefix audit

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_replay --assets-root E:/Git/coliee-case-retrieval
```

This CLI checks only the three approved diagnostic search queries (six logical variants). It validates all five capture ledger hashes, original JSONL prefix bytes and selected admission, SQLite object linkage including the sequence wrapper, original PLAN lineage and the runtime checkout's full commit/code pins. Native `RunState.apply` runs in separate Python processes with network connections denied. A native ledger state projection is not full native Engine reconstruction or observation application; those layers remain UNKNOWN until separately evidenced.

`checks.verify_prefix` never hashes reserialized SQLite as original JSONL. `checks.validate_binding` requires the selected action's request/search query/need proof and original query case identity. The selected action after admission is used only as lineage proof, not as reconstructed prefix state. `inspect_budget` exposes missing usage as UNKNOWN; cumulative fixture fields are requests/max_requests/input_tokens/output_tokens. Native max_payload_tokens and max_output_tokens are per-request caps. Native max_input_tokens/max_total_tokens are cumulative charged-usage limits; this event-summary helper leaves their remaining values UNKNOWN until native charged usage is supplied and verified, rather than substituting reported totals. Unknown request/action outcomes remain in-flight. The isolated deepcopy check is explicitly simulated and does not certify native isolation.

No source ledger, PLAN, manifest or pilot directory is written. The output matrix is a diagnostic report, not READY or an operational campaign. `--skip-native` leaves the native-ledger layer UNKNOWN; it cannot produce acceptance. Full native authority, application, budget and isolation proof plus AG review on the same full commit are mandatory before R3.6b.

For AG certification, run the native probe command without --resume in a fresh output copy to regenerate all six fixture checks on the pinned commit. Resume checkpoints are for diagnostic interruption recovery only, not independent acceptance evidence.

Native probe commands (network denied, isolated OS-temp roots):

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_replay.engine_probe
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_replay.isolation_probe
```

The second command requires complete forward evidence, then recreates all six independent fixtures in reverse order. It compares initial and post-publication state/context and candidate order; hashes closed sibling native databases and exact prefixes before/after each other worker; finally adds a diagnostic table only to one already-closed fixture SQLite database and checks all other databases, prefixes and source ledgers remain unchanged. A physically isolated diagnostic write is not evidence of permission correctness. If interrupted without retained roots, its partial checkpoint cannot certify the final mutation check and the reverse set must be rerun together. Full authority and AG same-commit acceptance remain separate.

The final reverse fixture permits a bounded 600-second child wall allowance after a recorded 240-second local reconstruction timeout. This is solely an offline local test timeout, never a provider timeout, runtime cap or campaign-budget change. A further failure remains blocking; it is not retried indefinitely.

Interrupted reverse fixtures may be recovered only when the original OS-temp root still contains every numbered native database and exact prefix:

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_r36_replay.isolation_probe --recover-root <retained-r36iso-root>
```

Recovery replays committed state in the correct pinned runtime, checks prefix/suffix, PLAN pins, context/state/candidate/request bindings against forward and retained checkpoint evidence, then runs the physical mutation probe once. It cannot recover missing stdout assertions or prove byte continuity across an interruption without prior byte hashes; these limitations are recorded explicitly. A successfully mutated recovery root cannot be used again for the same mutation command. AG acceptance should use fresh fixtures and the normal forward/reverse commands, not inherit a diagnostic recovery result blindly. Fast negative suites: `python -B -m unittest pipeline_v2.experiments.cm4_r36_replay.test_preflight pipeline_v2.experiments.cm4_r36_replay.test_recovery`.
