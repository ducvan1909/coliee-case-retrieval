# Independent tester_advanced review — R3.6b

Verdict: PASS for the bounded R3.6b offline fixture checkpoint. No remaining confirmed P1 defect. Reviewer /root/r36b_tester_resume performed read-only review/testing, modifying no production files and making no inference/provider calls.

Executed32 independent review tests and30 production/CLI/continuation tests, plus12 recovery projection tests:74new PASS. The17 unchanged old-runner regression tests are separately retained, giving91total. Commands, outputs and code fingerprints are in TEST_RESULTS.json.

Six source-backed variants pass36 actual native actions, independently checked against prefixes, scoped receipts, usage, original verdicts and physical database identities. Positive citation/identity preparation and unresolved conclusion commits are exercised at016438. The four053591 variants exercise read/navigation within six steps; positive citation/conclusion is not established there. Inventory58 is not58 completed model decisions.

Order overlap passes a fresh016BASELINE first versus the same scope last in the reverse run. Both native crash boundaries pass: after_receipt HTTP7→7 with one action/result commit; after_native_commit8→8 with no additional events. Native unready rejection stops after a known failed action while preserving COMMITTED receipt usage. Timeout HTTP10→11→11 retains one UNKNOWN reservation and blocks both sending/reserve. Cleanup of the successful six-session root passes on Windows. All14 recorded source hashes and locked R3.6a outputs remain unchanged.

The positive matrix used worker4f1e9f3f81279c29a5968bef2f08fe553c1398114d2b0c4a31afbf6284ac818d. Finalworker481f0555273e19d121c6e7588574b570805f7641fb87e30a1207b445c0259991 changes only received-recovery metadata projection. Diff/AST evidence confirms the normal positive path is unchanged; affected recovery was retested against an actual durable native response without another HTTP send. The strict helper validates the five pinned-SDK omissions against original status/error/retry, native admission, saved body cap and API fingerprint, with exact common telemetry.

Mandatory limits remain explicit: synthetic unresolved/readiness replies are protocol exercises, not gold or semantic citation findings; full Review completion and operational readiness are not established. Native process memory may reach several GiB. No R3.6c or real operation is authorized.

Final reviewed file fingerprints:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  pipeline_v2/experiments/cm4_r36_runner/__init__.py
f55f3fc2d86b47769e14b629a5d196bf5b0912bc708e5c614bef2184d22604e0  pipeline_v2/experiments/cm4_r36_runner/__main__.py
cabb1594ad3b374d06ac2881aa41ebe0f73d04c107fe59c509fff8a12174a5d5  pipeline_v2/experiments/cm4_r36_runner/continue_fixture.py
0154790c1a440ee6dbb165bb67e86aa6a4e972b04d556927febb3a14246dfce5  pipeline_v2/experiments/cm4_r36_runner/core.py
8e0c130ab2de716baefd8afe89cf5789a19d879fb31148c862c841cf221f23c5  pipeline_v2/experiments/cm4_r36_runner/crash_probe.py
481f0555273e19d121c6e7588574b570805f7641fb87e30a1207b445c0259991  pipeline_v2/experiments/cm4_r36_runner/native_worker.py
93f06c653ce563490949d89ffed483cc32336d7e27e3362d272ab5fcc60676ad  pipeline_v2/experiments/cm4_r36_runner/recovery.py
dc2c0c75384e423e2ab624d33cb98dc8e69f87861747ab4ff5f80ad194601ec3  pipeline_v2/experiments/cm4_r36_runner/registry_probe.py
0594187f0ad4b27e8bdb39fab4504e17991a0d099b5ce94cfbf209571ba7f788  pipeline_v2/experiments/cm4_r36_runner/test_cli.py
f057b8540ac880d0ffbce26bc1e8af5a64b9dff3e6b1ea27c5da1b25420e63c3  pipeline_v2/experiments/cm4_r36_runner/test_continue.py
346d2c7fe3f94c0de002986b007deb5414fa3ffc37247752324f5ac06281bc8e  pipeline_v2/experiments/cm4_r36_runner/test_recovery.py
9b3efea144ca1c88079303bd6713d40a33dbe507315d8fc31b05daaf21b3bc2d  pipeline_v2/experiments/cm4_r36_runner/test_registry.py
```
