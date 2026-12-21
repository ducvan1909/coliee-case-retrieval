# Independent Q4.2 review

Result: PASS within the offline audit scope. Reviewer: tester_advanced, independent from implementer; no files modified by the tester. Final review returned after reading the stable extractor, derived tables, source registry/journals and Main's read-only verifier. Earlier findings were fixed before acceptance: historical content/rights separation, incomplete display inventory, canonical state values, prefix metric availability, strict host source identity and deterministic delta ordering.

Actual command executed successfully by both Main and tester from the runtime worktree:

```powershell
& E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B pipeline_v2/reviews/cm4_q42_review_loop_audit/verify.py
```

The verifier reads file/Git/SQLite only, imports no runtime and writes no artifacts. Main separately saved its stdout as VALIDATION.json. The tester also performed direct source checks and an independent sweep-line interval calculation rather than importing audit.py.

## Verified evidence

- Raw Git LOCKED_OUTPUTS digest: 878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004.
- All 270 composite attempt/session/native-request identities across 10 sessions match the registry, REGISTRY_AUDIT and timeline. All chosen actions were offered.
- New usage: 1,086,810 input; 18,224 output; 121,600 cached tokens; USD .103300830; HTTP elapsed 1,081,399.027800 ms. All new attempts SUCCESS, no new retry.
- 1,377 recorded source hashes checked; 1,106 exact source intervals independently verified using full-source and UTF-8 slice hashes. The 274 unproven intervals remain separate. Another 1,884 display records inventory previews/context without exact source proof.
- All 270 visible unions checked with an independent sweep-line algorithm: visible = new + repeated. Historical source seed requires exact source proof. Host resolution preserves subject/hash/ref and treats ambiguous identity as UNKNOWN.
- Five byte-identical prefixes counted once: 224 requests, 1,373,269 input, 51,675 output, 77,568 cached tokens, USD .14167704376; known receipt metadata 224/224. Prefix HTTP 2,522,331.509400 ms is distinct from journal transport elapsed 2,588,668.297600 ms. Three prefix retries remain in historical accounting.
- The three conservative tails have 13+7+6=26 requests, no additional global exact-source content and no canonical progress delta. Charges sum to USD .006086340. Direct admission/action-result temporal hashes for all 26 requests were checked against native journals.
- Seven completed sessions and three paired-complete groups remain separate from unfinished sessions. Cost/request differences are not claimed as quality-preserving savings.

Final LF-encoded files checked (SHA-256). Main normalized UTF-8/LF and made extractor writes explicitly LF; no analytical logic changed. A final extraction reproduced all six machine-file digests byte-for-byte; the tester reran read-only verification on these final files:

```text
audit.py         5a62475eee4c63bef65a97e250b9606650c42b0992113e0db02b2cff44ea91fb
TIMELINE.jsonl   747bce88fddb28205b66ebd3a524c645534021baeb8d12207ce8f64f0adc9e67
INTERVALS.jsonl  0ff37f05f1b11f8db41b75dac929c73234454a472acc4d8f958a56fa35ae6c23
PREFIXES.json   2e609323a384b4d98e46d8f000ede8112327dd80305a26557e3ee4d02f3a7339
verify.py       2ab32b99cd02ca91f1839cde3eba87c47c3b82c562bcb8d918434bc16b1a5738
```

## Acceptance limits

These checks establish source linkage, provenance, byte/usage arithmetic and the reported tail observations. They do not establish semantic citation attribution, forgetting by the model, eviction of decisive evidence by context fitting, or safe deletion of a request. Fine-grained offered cite authority is preserved as schema proof; it is not a semantic verdict. Two below-cap stops lack a worker-exit witness, so their operational termination cause remains UNKNOWN. Missing CPU/RAM/wall/provider latency remains UNKNOWN. There are no demonstrated savings.

Neither tester nor Main read Q4.1/R3.3 results. No controller, resume, provider or inference was called. No runtime/worker/guard/campaign changes were made. The audit ends at Q4.2.
