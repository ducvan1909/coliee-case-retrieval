# CM4 — bounded survey metadata and source reading, 25/11/2026

Implemented [plan section 20](../../docs/plan/CM4_INCREMENTAL_RUNTIME_SNAPSHOT.md#20-giới-hạn-metadata-survey-và-giữ-ngân-sách-cho-nguyên-văn--25112026) on the existing uncommitted H1–H5 checkout, base `9f75d5a`. No inference, embedding, reranker, deployment, commit or push. Use a fresh prepared namespace after binding changes.

## Problem and resulting behavior

AG's historical pilot `cache/cm4-host-fixes-pilot-20261125-002954` exhausted the 8,500-token input budget before T130, after 129 calls / 950,777 input / 23,867 output tokens, with prediction null and no retrieval. The old source fitter shrank new source text to one byte as historical metadata accumulated. This run does not prove every earlier H1–H5 path or a model strategy failure.

The controlled compact profile now sends relevant state and exposes details on demand. Host validators still retain the complete canonical state. Source fitting tries the compact representation before reducing source text, and uses syntactic clause/sentence candidates rather than bisecting down to individual codepoints. The model still decides assessments, grouping and survey closure.

## Files and encoding

- `survey_budget.py` (new): merge/clip settled intervals to the current query/support windows, with global counts/byte summary; shorten need preview to 96 characters and mark truncation; keep member counts; show only relevant context-request fields; remove duplicate next-options menu.
- `catalog_descriptor.py`: controlled compact survey descriptors share identical enum arrays through `m6.survey_tool_choices`. Lookup paths refer to the exact eligible arrays, not every need in the browser. Required/conditional fields and the decoder/host schema retain their original constraints.
- `survey_policy.py`: `show_source_need_details(source_need_ref, member_offset)` opens proposition, stable ID/revision, consumed state, attribution/supports and five group members. Member pages have routes to original source text; large group-member support lists are not dumped into the default view. The new view does not revise or assess a need.
- `engine.py`: add detail dispatch/no-op guard, expire detail view after the next accepted non-detail action, include the new module in code binding, use bounded source-prefix candidates under the new profile.
- `prompt_profiles.py`: version `cm4-survey-budget-projection-v1` is included in the input-policy fingerprint only for `model_controlled_v1 + compact_catalog_v1`. Full-coverage/full behavior stays on its previous path.
- New tests: `test_survey_budget_projection.py` (6 pure + 3 Engine integration) and `test_survey_budget_stdlib.py` (7 independent checks).

Canonical ledger/dispatch retain all source hashes, exact UTF-8 offsets, provenance, decision lineage, request guards, closure/consumed snapshots and original settlement validation. The clipped model table must never replace the canonical quote-overlap check. Reading/previews still do not count as accepted assessments.

## Local evidence

[Prefix measurements](prefix_measurements.json) restore historical canonical context/exposure in a **new fixture Engine**, using the original `021095.txt` bytes and pinned local tokenizer. This is not a complete historical ledger replay: historical feedback/repair events are not restored, and no new model decisions are generated.

| Context before turn | Historical admitted source | Newly compiled source | Exact new input tokens |
| --- | --- | --- | ---: |
| T01 | `[0,927)` | `[0,927)` | 4,634 |
| T64 | `[24507,24723)` | `[24507,24723)` | 5,339 |
| T109 | `[39470,39727)` | `[39470,39727)` | 5,456 |
| T129 | `[39912,39913)` — 1 byte | `[39912,40220)` — 308 bytes | 6,192 |
| T130 | `context_unfit`, no admission | `[39913,40220)` — 307 bytes | 6,188 |

Each new preview verifies original source text/hash, the frozen renderer/count, unchanged canonical context/events and unchanged assessed coverage. T130 keeps 39,647 assessed bytes; it does not mark the newly offered text assessed. There are zero provider requests. These are packet engineering measurements, not whole-run input savings or semantic quality results.

[Isolated projection measurement](projection_bytes.json) applies only the new metadata transform to old already-aliased packets, holding raw text fixed. T129 JSON wire size decreases 19,861 → 15,467 bytes (~22.1%); its M6 component decreases 8,810 → 4,658 bytes. This omits new descriptor/source-fit effects and is **bytes, not tokenizer counts**. T01 M6 gains a small summary overhead, so metadata savings are not uniform across all states.

Fresh production preflight: `cache/cm4-survey-budget-final-20261125`, 4,635 input tokens, original source `[0,927)`, zero controller/embedding/reranker calls. [Verifier](preflight_final.json) checks code binding, source hash/text, exact frozen body/schema/token count and empty request ledger. Startup sparse-index load is separate from compile time; concurrent local checks are not a benchmark.

## Validation and limits

[Targeted validation](validation.json): 7 independent stdlib checks + 6 pure projection checks + 47 selected Engine/regression checks passed. These counts overlap the full suite and should not be added to it. Independent reviewer ran 35 relevant tests and separately checked a synthetic eight-member group across pages, exact restart/preview and unchanged coverage; this is protocol evidence, not legal grouping quality.

Main reran the independent scripts with clean exit: [eight-member group/paging/restart](reviewer_group.json), [canonical duplicate-quote rejection after whole-paragraph reread](reviewer_duplicate.json). Their `reviewer_*_probe.py` scripts reproduce them without providers. The reviewer also exercised three consumed/revision/closure lifecycle cases with the compact policy and tight-budget UTF-8 cases using a fixture counter; those are distinct from the original-source/tokenizer measurements above. [Historical integrity](historical_integrity.json) verifies 162 files under the selected prior pilot/review folders unchanged after tests.

**412/412 tests passed**: 320 CM4 in 116.461 seconds, 92 shared/evaluator in 14.971 seconds. Exact commands and binding are retained in [validation_final.json](validation_final.json). [Differential](legacy_declared.json) passes ten baseline stages with the previously declared H3 metadata/ref and empty H4 field normalization. The earlier +9 fixture-token change remains explicit; this is not strict byte parity for all new controlled/error paths.

Initial native imports were blocked by Windows Application Control (`rpds`); later normal imports and Git worked without modifying dependencies or bypassing policy. Initial local helper/fixture failures are preserved in `attempt1_*`: a fixture expected an enum lookup despite offering only one choice; the first context-seed helper used an unsupported synthetic ledger event. The fixture now exercises multiple regions and the helper seeds only disposable RAM. Final results are separate from those failed attempts.

`prefix_ends` is a syntactic heuristic, not a determination that a legal proposition is complete. Short genuine logical-end remainders may still be short; the change prevents budget-created one-character prefixes in a continuing scope. Model-controlled requests for additional context remain available. No full-run inference, F1, semantic noninferiority or controller latency improvement is established.

Reproduce local checks:

```powershell
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_survey_budget_20261125/run_local_checks.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_survey_budget_20261125/run_regressions.py
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_survey_budget_20261125/measure_projection_bytes.py
```

AG can use the prepared fresh namespace only while its binding matches the checkout. Do not resume the stopped historical run or older preflights. Worker deployment is not required because this is a host/prompt/read-policy change.
