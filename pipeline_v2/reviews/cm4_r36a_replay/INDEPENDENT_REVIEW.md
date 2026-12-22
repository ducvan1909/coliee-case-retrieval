# Independent tester_advanced review

Verdict: PASS for scoped R3.6a offline checks. No remaining confirmed P1 defect within this checkpoint. R3.6b is blocked pending external AG verification on the same full commit. Reviewer: /root/r36a_tester; read-only review, no file changes.

Executed the independent test script plus unittest test_preflight and test_recovery: 33 + 14 + 9 = 56 tests PASS. Commands and final code fingerprints are in TEST_RESULTS.json.

Independent source checks confirmed all five original ledger hashes, three approved original-byte prefix digests and JSONL/SQLite object linkage through admissions724/386/958. Source SQLite hashes stayed unchanged. Six forward native rows verify exact prefix/state/usage, scoped B2 publication, candidate ordering, inherited conclusions and admitted delivery. Three variant pairs have equal initial native state/context bindings. All24 native Source Gate negative checks reject missing, expired, wrong-source and wrong-action permits.

Budget review confirms present null cumulative quotas mean unlimited, while payload8500/output1024/retry0 are preserved. Three inherited malformed-response retries remain accounted. SQ3 is nested in SQ8; deduplicated historical requests421.

Six recovered committed reverse states match forward initial state/context, post-publication context, candidate order, prepared request ID and source prefix; the first five also match saved reverse stdout checkpoints. The completed diagnostic-table mutation changes one fixture DB while preserving the other five, every prefix and both original parent ledgers. Acceptance requires explicit mutation/state-comparison proof and cannot pass from summary flags alone.

Recovery proves current committed state equality and subsequent physical isolation. Byte continuity across interruption is UNKNOWN because earlier DB byte hashes were not retained. Lost reverse stdout/negative tests were not recreated. Forward native Engine/authority evidence is separate. Future Review citation correctness, future provider costs and operational readiness are not established. The final orchestrator preflight was added after the original Engine runs; unchanged worker fingerprints are recorded and AG must rerun fresh final-commit fixtures.

No provider, real controller or inference was invoked. All scoped Codex acceptance layers PASS; r36b_allowed remains false. External AG phase-1 source verification does not fulfill same-commit phase-2 verification.

Reviewed fingerprints:

```text
cd1153ab86e65aa38063231c1300a720dd257c120939f42dde383a05a5e8151c  native_engine_worker.py
4d937ae853a7b07b02bf82eac28d132602e7d24abb340ea2063dc942084765f1  recovery_worker.py
37a16b7bcb81ff2a4f0f150acaace99ab3979d784a5835c593bdd7348e39b365  recover_isolation.py
a30462ae8996bbc6098768a01c685684f3bd7f6e2ec3ddfe5477ca5a1f7f3f11  acceptance.py
26ec36549ff979f74b88f0e646af98416021bec11f89bf3c84bb00807b534862  ENGINE_MATRIX.json
62c0d9d78d6d88f211b9b820ccd2301331f49d0a4de7e12457b5553830b72ed1  ISOLATION_MATRIX.json
```
