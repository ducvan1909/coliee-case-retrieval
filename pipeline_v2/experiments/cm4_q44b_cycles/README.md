# Q4.4b offline cycle observer

From repository root using local venv:

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q44b_cycles --freeze
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_q44b_cycles
```

Freeze is required before first historical scoring. Do not overwrite freeze to hide post-score changes. Run replay into a writable copy of output directory containing CONFIG and CODE_FREEZE to preserve delivered timing artifacts. CLI validates immutable Q42/Q44 sources, never opens runtime/controller. API: Observation, adapt(row), Detector(max_period=3,repetitions=2).update(obs). Grant proof input is explicit; historical adapter keeps UNKNOWN. Synthetic explicit verified event IDs protect new grants/regrants. Needed reacquisition is explicit proof supplied by caller; historical necessity remains UNKNOWN. Subject here is source case/hash, not inferred quoted speaker. A suspicious repeated state does not establish semantic uselessness or unchanged permissions. Complete-channel/unchanged-rights proof required for bounded PROVEN_MEASURED_STASIS fixture classification; all historical warnings remain suspicious. No action intervention.
