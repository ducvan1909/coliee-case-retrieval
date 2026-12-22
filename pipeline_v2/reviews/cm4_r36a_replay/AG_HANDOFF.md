# R3.6a â€” AG handoff

Verify an isolated checkout of the exact full commit containing this file. Record `git rev-parse HEAD` and matching input digests in the new AG report. Existing AG phase-1 source checks are not acceptance of this code. See REPORT.md for scope, hashes, corrections and limits.

## Offline commands

```powershell
$py='E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$out='<independent-output-directory>'
& $py -B -m pipeline_v2.experiments.cm4_r36_replay --output $out
& $py -B pipeline_v2/reviews/cm4_r36a_replay/test_independent.py
& $py -B -m unittest pipeline_v2.experiments.cm4_r36_replay.test_preflight pipeline_v2.experiments.cm4_r36_replay.test_recovery -v
& $py -B -m pipeline_v2.experiments.cm4_r36_replay.engine_probe --output $out
& $py -B -m pipeline_v2.experiments.cm4_r36_replay.isolation_probe --output $out --fixture-timeout-seconds 600
& $py -B -m pipeline_v2.experiments.cm4_r36_replay.accounting --output $out
& $py -B -m pipeline_v2.experiments.cm4_r36_replay.acceptance --output $out
```

Use independent writable outputs to preserve delivered hashes. Do not use diagnostic --resume for acceptance; rerun six fresh native fixtures on the final commit. Temp fixtures deny network and reject HTTP sends. A local Engine.prepare admission is unsent, not campaign prepare or inference.

## Recompute, do not trust PASS flags alone

Check all three original-byte prefixes and SQLite linkage through admissions724/386/958; PLAN, runtime/assets pins, full scope and exact B2 order for six variants/58candidate visits. SQ8 retains original957-event history, never newSQ3suffix. Verify native state equality, Source Gate positives/negatives, no candidate cite/conclude action at results boundary, preview/admission delivery, inherited verdicts/cache/recovery/pending, and paired/reverse physical write isolation.

Deduplicate SQ3withinSQ8 and sharedvariants:421historicalrequests/3retries/input1787459/output45129/cache85632/knownreceiptUSD.15991838424. AGphase1's zero retry statement for016438SQ5 conflicts with native3malformed-response retries; report a new discrepancy rather than editing history. Present null cumulative caps mean unlimited; missing caps are UNKNOWN. Payload8500/output1024/retry0 are unchanged. Future inference costs remain UNKNOWN.

Preserve timeout/error evidence. A240second reverse fixture timed out; the one additional600second allowance is local test wall time only. Partial roots/checkpoints cannot prove physical isolation after cleanup. No repeat-until-PASS policy is authorized.

Return per-layer PASS/FAIL/UNKNOWN, exact commit, hashes, commands and independent evidence via the user's handoff. No automatic message to AG is sent.

## Conditional transition

User already authorizes R3.6b once Codex and AG verify every mandatory condition on the same full commit and inputs. Missing or mismatched AG report, phase-1 only evidence, or mandatory FAIL/UNKNOWN blocks it. ACCEPTANCE does not independently authorize a runner. No need to ask authorization again when the actual gate is met.

R3.6b may only add experiments/cm4_r36_runner and reviews/cm4_r36b_runner. Preserve Review/old runner, no Targeted Read/Cycle Detector. No prepare/seal/inference/resume/newretrieval/deploy. Stop after offline R3.6b; no R3.6c authorization.

## Retained fixture recovery

ISOLATION_PRE_RECOVERY preserves the five saved reverse stdout results. Final recovery validates six committed native fixture states with the correct-runtime read-only recovery worker and performs a physical write-isolation probe. It does not reconstruct lost Engine negative results, CPU/time or pre-interruption DB byte continuity. Read ISOLATION_MATRIX recovery metadata and INDEPENDENT_REVIEW for these limits. For independent acceptance use fresh isolation_probe, without --recover-root.

Delivered local checks: 56 tests PASS; six forward Engine sessions PASS; six recovered committed native states and physical isolation PASS. SOURCE_RECHECK verifies all 14 input hashes unchanged. OUTPUT_LOCK.json and CHECKSUMS.sha256 identify the delivered files; neither substitutes for AG recomputation.
