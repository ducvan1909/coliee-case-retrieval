# M2a — Review Evidence Lifecycle Fix

**LOCAL ACCEPTANCE WITH PRE-EXISTING ASSET ERRORS · 15/12/2026, 17:59 ICT.** Continued on `codex/review-efficiency-m2a` from checkpoint `9010e29`, exact M1 base `53761fc5801dcd7b1dcf92b3a73ed31838c5e533`. The user's new authorization explicitly permits `Engine.prepare` and its direct final-fit/request/manifest helpers. BLOCKED_SCOPE is resolved. No new branch or main merge; M1 and operational compact-survey are unchanged. Stop after M2a.

## Final solution and lifecycle

The original one-turn mismatch is confirmed: menu projection used receipt-confirmed historical bytes before the current request's final wire was known. The repair keeps historical receipt coverage, current visibility and durable received state separate.

- `passage_review.compile_view(..., project_actions=False)` lets Engine retain the unrestricted semantic action contract; the default remains conservative for other callers.
- `Engine._fit_review_evidence_payload` first fits the conservative menu. `action_contract.visible_refs/visibility` then compares actual final wire literals against canonical verified records through issued aliases: exact case, source hash binding, byte offsets, literal text and UTF-8 length. Metadata/handles/previews alone do not count. Complete canonical records may union across adjacent/overlapping spans and with prior receipt bytes; truncated records are conservatively excluded.
- If new pending keys are fully covered, project and fit the expanded menu once. Recheck the resulting final wire using the same historical snapshot. If a grant disappears, overflows, or leaves no action, reuse the already fitted safe payload/schema. At most **two fit calls per payload/byte window**; the existing bounded outer byte-window search remains, so this is not a claim of two calls for every whole prepare under overflow.
- Only after the chosen fit does prepare compute the logical request ID and freeze proof into the existing fingerprinted manifest. Proof binds request/revision, canonical query case–search query–candidate case pair, pending key/role/source/hash/span, final payload/schema and prior/current coverage. No admission, usage increment, received state or delivery is written by trial fits or `admit=False`.
- Admission keeps canonical records/provenance but `current_payload_source_refs` includes only complete literals actually visible in that final wire. Hidden canonical records cannot become falsely delivered after receipt.
- `passage_review.execute` validates proof against the exact admitted manifest/payload/schema/excerpts, unchanged context and matching successful receipt (`received_response=True`, schema passed, no telemetry error). It handles both pending-action validation and Engine's active-action stage, where pending_action has already cleared. Coverage is recomputed; mismatches fail closed. Action evidence refs must be receipt-confirmed before use.
- Only the existing valid receipt lifecycle can resolve persistent pending to received. Explicit release still requires the correct key/reason, and conclusion still uses all original verdict/ref/identity checks. No automatic release/conclusion or fabricated receipt.

Legacy manifests without the optional proof retain their existing compatibility behavior; this is not a migration or retroactive repair of historical receipts. No ledger/checkpoint schema version, receipt writer or Engine.execute_pending change.

Production files/symbols changed: `action_contract.py` (project, visible_refs, visibility, validate_visibility), `engine.py` (direct final-fit helper and both normal/frozen-fallback prepare paths plus manifest/admission construction), `passage_review.py` (deferred projection and action validation). `evidence_packet.py` and M1 budget code remain unchanged. Other changed files are the existing lifecycle test, this report and branch-local CM4_CURRENT.

## Offline result, not realized savings

The original 64-row classification/provenance table is preserved below; no full audit was rerun. New coverage acceptance reads those exact historical final-wire payloads/manifests and exercises the new path with a controlled menu/renderer fixture.

| Evidence category | Requests | M2a coverage/menu fixture result |
|---|---:|---|
| B: fully in the current payload | 44 | Current-request grant possible; old scope no longer blocks by itself |
| C: partial current, complete with prior receipt bytes | 3 | Union grant possible |
| C: still missing bytes after the union | 17 | Finalization remains blocked |
| A / D / E / F / G | 0 | None in these 64 under the recorded audit method |

**REPLAYED:** source-bound historical coverage. **SIMULATED:** the unrestricted menu/renderer fixture and downstream choices, not the original full prompt/schema or model judgment. Controlled menus change for 47 scopes, with 34 distinct query case/candidate case pairs; the 44 current-only scopes affect 31 such pairs. All 17 missing scopes remain pending. Actual historical commits already recorded 47 received/17 released; they are preserved, not rewritten.

A coverage grant does not prove the semantic prerequisites for conclusion. **Potential request savings remain UNKNOWN; actual requests saved=0 in this offline work.** The 47 are coverage opportunities, not 47 removable model calls. Legal verdict quality/COLIEE F1 and production prompt token delta remain unmeasured.

## Tests and independent acceptance

- New lifecycle module: **27/27 PASS, no expected failure**. The original reproducer now passes through the actual final-fit helper; direct pre-fit project remains conservative.
- Final Main run: **114 tests in 36.098 s, 3 subtest errors, 5 skips**. Independent tester_advanced run: **113 tests in 29.566 s, same 3 errors/5 skips** (same final production, before the additional positive frozen test); independent final lifecycle 27/27 PASS in 8.494 s. No new regression was found. The whole regression suite is not labeled PASS.
- All three errors are the same missing historical `case.json` files for `Q22_032817`, `Q49_087624`, `Q47_018712` in `test_real_source_examples_preserve_union_hashes_and_original_provenance`. The reviewer ran the identical test on M1: 1 test with the same 3 FileNotFoundError subtests. Searches/checks at main, compact-survey, M1 and local files did not recover matching version/provenance; no fake fixture or historical snapshot edit.
- Five existing skips: pinned local tokenizer assets expected by the old fixture path (one); original pilot candidate (two); canonical pilot corpus (two). The separate CPU benchmark uses the installed tokenizer by absolute path and verifies its pinned SHA-256; this does not restore the old integration fixtures.

Coverage includes full/one-byte-short/partial, adjacency/overlap/gap, multibyte UTF-8, wrong source/case/role/ref/alias, many pending keys, historical/current union, second-fit drop/truncate/overflow/nonconvergence, safe fallback/no actions, pure preview, one admission/usage increment, manifest/payload/schema/key/source/span/revision mismatch, invalid/stale/duplicate receipt, real error/unknown rejection, valid receipt commit, crash before receipt, reopen after receipt and duplicate commit rejection. Added actual newly-unlocked conclusion commit, positive frozen conclusion with original identity/ref checks, fault-injected inconsistent menu blocked at commit, and frozen fallback through receipt/commit/reopen. Retry proof with a new request retains the old failed receipt; inherited M1 tests verify retry charges. This is fixture/mock acceptance, not provider retry execution.

Local bugs found and corrected during review: tuple/list offset equality after JSON serialization, mixed tuple/list coverage union, and the no-admissible-action optimistic branch. Final tests exercise those cases. Main reviewed the diff against M1; implementer and tester_advanced independently reviewed the final production boundaries.

## CPU cost and preservation of M1

MEASURED fixture medians, three repeats. Actual Engine.prepare compares the frozen M1 method with M2a, using real pinned Qwen tokenizer on JSON payload/schema and actual admission budget wrappers. Fit trials do not create provider requests.

| Fixture, admitted prepare | Fits / tokenizer calls M1→M2a | JSON serializations | CPU ms | Peak Python bytes |
|---|---|---|---|---|
| Small partial scope | 1→1 / 1→1 | 59→59 | 78.125→78.125 | 556540→560572 |
| Full scope fixture | 1→2 / 1→2 | 67→70 | 78.125→125.000 | 578429→685680 |
| Full scope + 535 synthetic history entries | 1→2 / 1→2 | 67→70 | 93.750→125.000 | 579101→689472 |

All samples: **historical payload deepcopy count=0**, preview budget checks=0, admitted budget checks=2, preview request usage delta=0 and admitted delta=1. The fix adds bounded current-payload work; it does not restore M1's historical-payload deepcopy. Existing receipt scans and usage aggregation remain.

Limits: the source fixture is small, “full” means a complete requested scope rather than a production-sized full review; 535 entries are in-memory synthetic admissions/receipts added to a tiny real durable fixture, not a 535-event ledger replay. M1's frozen prepare uses unchanged helpers/current conservative projection defaults. The tokenizer input excludes the real production chat template/instructions. M1 runs before M2a, preview before admission, and instrumentation/tracemalloc/cache effects are included; Windows CPU timer granularity is about 15.625 ms. Peak is extra Python allocation, not RSS. The raw 36 samples are retained at the end. A full-scope fixture has **+650 JSON/schema input tokens (2082→2732)** due to the expanded available actions; this is not a production token-saving measurement. No new CPU optimization was added.

## Reproduction and operational handoff

From this isolated checkout:

```powershell
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m unittest -v pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet pipeline_v2.experiments.context_manager_v2.tests.test_evidence_continuity pipeline_v2.experiments.context_manager_v2.tests.test_passage_review pipeline_v2.experiments.context_manager_v2.tests.test_merged_hardening pipeline_v2.experiments.context_manager_v2.tests.test_recovery_contract_regressions pipeline_v2.experiments.context_manager_v2.tests.test_review_budget_view
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -c "import json; from pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle import offline_prepare_benchmark; print(json.dumps(offline_prepare_benchmark(), indent=2))"
```

Prove the missing dependency on the M1 checkout without modifying it:

```powershell
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m unittest -v pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet.PacketEngineTests.test_real_source_examples_preserve_union_hashes_and_original_provenance
```

CLI/operational scope is unchanged. No campaign was selected/prepared/pinned/sealed/migrated/resumed, no inference/deploy/helper call. New provider requests/tokens/retries/errors/unknown attempts and cost are all zero; benchmark/test telemetry is synthetic, not charged usage. Existing historical costs/unknowns/retries remain in their original artifacts.

AG must use separately authorized provenance-checked runtime preparation for any future operational use; this code does not authorize old pinned campaign resume. No M2b/M2c/M3, profile, batching, prompt/schema compression, semantic verdict change, model/chunk/reranker/cap or budget policy change. Remaining limitations are missing historical regression assets, conservative all-or-nothing canonical-ref visibility, compatibility behavior for old manifests, and absence of live quality/performance evidence.

---

## Preserved checkpoint investigation

The following checkpoint-9010e29 investigation, original 64-row source table, reproducible audit code and earlier test results are retained for provenance. Its BLOCKED_SCOPE and “not implemented” statements describe that checkpoint only and are superseded by the final acceptance above. The final measured CPU samples follow the retained checkpoint.

### Checkpoint 9010e29 — Review Evidence Lifecycle investigation (then BLOCKED_SCOPE)

Checked 15 December 2026 (Asia/Saigon). Isolated branch `codex/review-efficiency-m2a`, exact base `53761fc5801dcd7b1dcf92b3a73ed31838c5e533`; main documents read at `2d8cb81`. M1 and operational compact-survey remain unchanged. This is an offline investigation/test handoff, **not completed acceptance of the lifecycle fix**.

## Root cause and scope gate

`passage_review.compile_view` calls `action_contract.project`. `pending_requests` drafts the active pair and calls `evidence_packet.refresh` with `passage_review.delivered`, which only contains receipt-confirmed historical bytes. The menu therefore hides finalization even when the next request exposes the whole pending scope. This is a confirmed one-turn mismatch; it does not establish that every release is dispensable.

No production edits were made. A preflight inside project cannot alone verify the later final fitting result. `Engine.prepare` adds source-survey/progress feedback after compile_view and invokes `_fit_review_payload`; actual request ID, serialized payload, source revision and manifest are then frozen outside the allowed files. The user explicitly requires final-fitting verification, request/revision binding and revalidation if the menu changes, and explicitly disallows expanding file scope.

Current real `InputPolicy.prepare` preserves review literal excerpts and rejects overflow; **no historical truncation by that policy is alleged**. The adverse policy test is SIMULATED: preflight retains an excerpt; progress feedback causes the final policy call to drop it while an optimistically expanded menu still permits conclusion. This proves why an unverified preflight-only patch fails the mandatory negative contract.

Required narrow additional scope for a subsequent authorized fix:
- `pipeline_v2/experiments/context_manager_v2/engine.py`, `Engine.prepare`: post-final-fit projection/refitting with a bounded fixed point, fail closed when final wire coverage is incomplete or unstable; bind the result at manifest/admission construction.
- Commit checks can stay in the already permitted `passage_review.execute` if actual admission/manifest and valid receipt provide all bindings. Existing `Engine._manifest` checks payload/schema/canonical excerpts hashes and execute_pending checks unchanged context; these checks alone do not prove canonical excerpts survived rendering.
- Do not change budget policy, protocol persistence, verdict semantics or M1.

No hooks, monkeypatches or wrapper mutation were installed in runtime to bypass this scope gate.

## Lifecycle trace and required invariant

1. Read action resolves a source-bound handle and calls `evidence_packet.add_request`: Requested, persisted in action context with case/hash/span/role/key.
2. Next compile drafts that packet; prepared rows and menus are ephemeral. refresh uses earlier receipt coverage only.
3. compile_view selects and unions source records with provenance. `project` filters menus and read aliases using historical gaps.
4. `Engine.prepare` tries byte budgets, adds feedback, calls `_fit_review_payload`, projects model view, compacts and freezes the full prompt. An oversized candidate is rejected/retried at a smaller window.
5. Final serialized payload, schema, canonical rows, aliases and revision are frozen into manifest; request admission binds their hashes. Prepared/admitted is not received.
6. `Engine.reply` validates the actual manifest/schema, handles the model result and writes the receipt. Error/unknown is not authority for a speculative new grant.
7. `execute_pending` verifies the same context/manifest; `passage_review.execute` refreshes from receipt coverage and validates evidence readiness. Received is a derived packet status after valid delivery, not a prepare-time write.
8. Explicit release validates key/reason and keeps the candidate case open. Existing compatibility handles a scope that became received during that request without inventing a released row.
9. Ledger/checkpoint replay reconstructs the same state; no live checkpoint was changed.

Required after-fix behavior (not implemented): count exact source/hash/byte/role-bound coverage temporarily for the **final current payload** when projecting the menu; do not persist receipt/delivery/received on prepare. At commit verify the same request, revision, payload/schema and valid receipt before resolving pending. Missing one byte, source mismatch, a gap or post-fit eviction must keep pending. Coverage does not establish citation truth or replace role-specific verdict evidence.

## Historical method and classifications

MEASURED is read-only artifact inspection, not a new model run. Read all 64 E1 release actions from REQUEST_LEDGER.csv; reconcile each with read-only SQLite admissions/receipts, saved actual attempt body, immutable manifest, wire aliases and canonical source records. Verify exact wire text, UTF-8 byte length/text SHA-256, payload SHA-256, manifest fingerprint and excerpts fingerprint. Resolve pending key from canonical response action, and verify wire pending case/span/role/status agrees. Wire source_hash is omitted by compact representation, so bind it through exact alias/ref + case/span/text to the canonical hashed record. Handles/previews alone are never coverage.

Categories: A=fully receipt-covered before this request; B=full exact current wire coverage; C=partial current coverage; D=only wrong-source/hash coverage; E=canonical full coverage lost in final wire; F=no earlier/current matching bytes; G=insufficient/inconsistent artifacts. Historical prior coverage intentionally follows the existing delivered/received_response contract, not a redesigned receipt policy. Classification B demonstrates the menu lag for the requested read scope, **not that a legally valid conclusion was available, nor that the model would choose it**.

Summary (MEASURED): `{"count": 64, "categories": {"B": 44, "C": 20}, "candidates": 31, "errors": {}}`.
## All 64 releases

Canonical pair is query case / search query / candidate case; need is retained separately. The run suffix identifies one of the two immutable run roots below. Full IDs and source evidence are retained, without abbreviation. Pending before each listed request is pending; current valid receipt permits coverage refresh, but no retrospective removal of historical actions is performed.
| # | Class | Query case / candidate case | Run | Request / call / attempt | Search query / need | Pending key / role / revision | Source case / SHA-256 / requested bytes | Prior bytes intersecting requested scope / final visible bytes / missing bytes | Receipt status / response / schema / telemetry; before -> after / action result |
|---:|---|---|---|---|---|---|---|---|---|
| 1 | B | 024310.txt / 049568.txt | compact-survey-e1-2cases-v2-20261214 | 64257c20d04ba0d6d6d410076084b3df8cf3ed83ffacaceab647ec8af175890d / gen-1797262629-jIYshgbuxw74JgdjewMp / 0 | fd268bc54eb2a4a8323c65003b6024041761c4c8bcb2ee13ff5662fb35d1eb7b / need-f6c2497c16bb160f4607fdd8 | da936bc16d40bdac9286 / a_refs / context=20, packet=1 | 024310.txt / 3b86d1f7b2da73d9e7156fbdbeed3805b19b66df1007289a4b362cc9b5d3faed / [291, 1641] | [[291, 1051], [1053, 1490], [1492, 1639]] / [[291, 1641], [0, 146], [148, 289], [291, 430], [430, 583], [583, 675], [675, 811], [811, 897], [897, 973], [973, 1051], [1053, 1283], [1283, 1320], [1320, 1400], [1400, 1490], [1492, 1639], [1641, 1703], [1703, 1727], [1727, 1837], [1837, 1854]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 2 | B | 024310.txt / 035399.txt | compact-survey-e1-2cases-v2-20261214 | 0ca17a43165c354f408e728f158818c4683a1ecfefbd27b8b012225d6e263524 / gen-1797262708-r2tiPNIpzXO2KU8HUA2E / 0 | 8f9e89887409b4ce33e42094f643cc08b42cb68b9b9ef4c04f7edc1c32f123d4 / need-9f995e65d6d4656e10e2f11a | fd130f9f8f998fa06cfc / a_refs / context=37, packet=1 | 024310.txt / 3b86d1f7b2da73d9e7156fbdbeed3805b19b66df1007289a4b362cc9b5d3faed / [148, 1492] | [[148, 289], [291, 1492]] / [[148, 1492], [0, 146], [148, 289], [291, 430], [430, 583], [583, 675], [675, 811], [811, 897], [897, 973], [973, 1051], [1053, 1283], [1283, 1320], [1320, 1400], [1400, 1490], [1492, 1639], [1641, 1703], [1703, 1727], [1727, 1837], [1837, 1854]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 3 | B | 024310.txt / 044929.txt | compact-survey-e1-2cases-v2-20261214 | 0c8f04824ebf886dc004a2f853554609b9ac41ec68179d2319c45d8489609029 / gen-1797262728-Q5bfwLyn1KuupJBLfedn / 0 | 8f9e89887409b4ce33e42094f643cc08b42cb68b9b9ef4c04f7edc1c32f123d4 / need-9f995e65d6d4656e10e2f11a | 4ca0ee3e347cd1863036 / b_rule_refs / context=41, packet=1 | 044929.txt / 6174ab5c34c456b9f1b8f3ed5063a0a0b1708a6c5b81e0c1f10b26352bfa572a / [2011, 3835] | [[2011, 2189]] / [[0, 2189], [2189, 3835], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 4 | B | 024310.txt / 049568.txt | compact-survey-e1-2cases-v2-20261214 | ea2bf1a7e24e4143652b1049aaf4dc94d0c62dbc90cae7d7d5e491efe89e7967 / gen-1797262758-SZfKmlins7daOVl8I5c9 / 0 | 8f9e89887409b4ce33e42094f643cc08b42cb68b9b9ef4c04f7edc1c32f123d4 / need-9f995e65d6d4656e10e2f11a | a075042ac499789db197 / b_rule_refs / context=47, packet=2 | 049568.txt / 39618f57976a1d34588b249c88b08bd6deaa8bfae3b1215ced31b13427d4a333 / [729, 1110] | [[729, 900], [932, 1110]] / [[0, 900], [900, 2578]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 5 | B | 024310.txt / 042319.txt | compact-survey-e1-2cases-v2-20261214 | ffe5c1ce85c9a17ddaca9e877fc877150e2bcf259433a2f252da867d16dd1b65 / gen-1797262953-EgfMIIAE3Ba7jTJXpgDp / 0 | dc33af4c75e5b24cf0cd326f8168046c5043d872f1913c913a867c96c03a54a4 / need-dcea2f6277d85af3ad27ffe4 | ae1571352028d3275726 / b_rule_refs / context=85, packet=2 | 042319.txt / eb12b627514d06205fbcc01b46e7d09164af90d2bc42b36a41573ee10cc3fdb4 / [12639, 14166] | [] / [[0, 900], [9835, 10973], [12639, 14166]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 6 | B | 024310.txt / 003658.txt | compact-survey-e1-2cases-v2-20261214 | 8c5477766180d03c8694a0b270a4f3b630433c56b280f6e5aafce6e4655c19cc / gen-1797263056-eW1UsABZBaHevZXJr9fC / 0 | dc33af4c75e5b24cf0cd326f8168046c5043d872f1913c913a867c96c03a54a4 / need-dcea2f6277d85af3ad27ffe4 | e0899487fc72cfb04efe / b_rule_refs / context=99, packet=1 | 003658.txt / 63d5cbe406afdb4284f774092347c54a50ff40984ab8925dcb3f0185caad485f / [14641, 15542] | [[14641, 14819]] / [[0, 900], [13710, 14819], [14819, 15542]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 7 | B | 024310.txt / 077526.txt | compact-survey-e1-2cases-v2-20261214 | 28a007cb0d00de1ea808e3b964e247a158af19ffa604f09ae5dee110698f9947 / gen-1797263251-lRGzIVmiVPLwdfuFpEdK / 0 | 014b7a78b1b6e286c39fdcbbecec512878c48e925e0d6df4c258794edb89dd94 / need-abeebfcbb1014efd74677faa | 14a2109ff8e9fa6dbc4b / b_rule_refs / context=121, packet=1 | 077526.txt / b442237ae4920abf9707cfa118ad5e777b8ae2a97feec44e8c07814601f74016 / [3151, 3457] | [] / [[0, 900], [3151, 3457], [3981, 5279]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 8 | B | 053591.txt / 056675.txt | compact-survey-e1-053591-v4-20261215 | 000241bcf7a57a970be3cf63a7310bde73b6b6ed873b1d4cbf6fe91ca1a51791 / gen-1797268848-OlOws3qlgLLZ4wHThMnI / 0 | 002e0ea276662ca722e3ec2a1ff3dbe774fc523cf82ca47c7376d007c91c2be2 / need-8523ce33bc4d96c1d834dd68 | 9462c5c04e0a9c4ce0b7 / a_refs / context=9, packet=1 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [6219, 8168] | [[6219, 6703], [6705, 7619], [7621, 8166]] / [[6219, 8168], [7125, 7213], [7213, 7310], [7310, 7619], [7621, 7686], [7686, 7869], [7869, 8065], [8065, 8166], [8168, 8589], [8591, 8868]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 9 | B | 053591.txt / 055753.txt | compact-survey-e1-053591-v4-20261215 | 53c5824d017254bbc724705afbf557fc13f0b43a29ff4e828325d977bf7a60b9 / gen-1797268993-RJKY2WLutZ9n7f4RU10J / 0 | 002e0ea276662ca722e3ec2a1ff3dbe774fc523cf82ca47c7376d007c91c2be2 / need-8523ce33bc4d96c1d834dd68 | de5e4810d77570963660 / b_rule_refs / context=33, packet=1 | 055753.txt / 9e1f55b17112200e9e031d933ff684f6fbf1deb624a44f8c185197e9ee63e993 / [4802, 5108] | [] / [[0, 914], [4802, 5108], [9206, 10050], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 10 | B | 053591.txt / 055753.txt | compact-survey-e1-053591-v4-20261215 | e852afb7f3175bb36e0fa19585d7c8323380511eb7dc3d465d9d37a962339c6e / gen-1797269005-8gYOXPbVx7JHaGrkojNC / 0 | 002e0ea276662ca722e3ec2a1ff3dbe774fc523cf82ca47c7376d007c91c2be2 / need-8523ce33bc4d96c1d834dd68 | 90c1892637386a70261d / b_rule_refs / context=35, packet=2 | 055753.txt / 9e1f55b17112200e9e031d933ff684f6fbf1deb624a44f8c185197e9ee63e993 / [8266, 8455] | [] / [[0, 914], [8266, 8455], [9206, 10050], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 11 | B | 053591.txt / 076109.txt | compact-survey-e1-053591-v4-20261215 | 5cbc1511d35a618345b0b242888ff49a35dacc340e91acc5fd954415beec7aef / gen-1797269101-dJCJL0FgQquHM1tC1YmI / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | 5b695d869d47d224102e / a_refs / context=46, packet=1 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [8168, 10185] | [[8168, 8589], [8591, 9918], [9920, 10183]] / [[8168, 10185], [7125, 7213], [7213, 7310], [7310, 7619], [7621, 7686], [7686, 7869], [7869, 8065], [8065, 8166], [8168, 8589], [8591, 8868]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 12 | B | 053591.txt / 076109.txt | compact-survey-e1-053591-v4-20261215 | 57669b5f994dc2506225748e785257bfd9eb17ce72cfbf0370c608722bf701be / gen-1797269119-3mAFndVdXvD0BGKOt2BT / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | 0da02d4adfd2f37eed2f / b_rule_refs / context=48, packet=2 | 076109.txt / d4251a9bdd39b1cead98d508b15a8df3072c75f1fa8e4f4171a0333cf1c92395 / [11640, 12515] | [] / [[0, 1315], [11640, 12515], [16407, 17267], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 13 | B | 053591.txt / 076109.txt | compact-survey-e1-053591-v4-20261215 | 80b2be955e887058948ff5922ae9f4edc1bfdfb65641156fc5f12ff83e8ac9bc / gen-1797269140-qceRrW35D2OVwlMIR5AK / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | c2fe5dbcc6c7b9d2c4c8 / b_rule_refs / context=50, packet=3 | 076109.txt / d4251a9bdd39b1cead98d508b15a8df3072c75f1fa8e4f4171a0333cf1c92395 / [7043, 7169] | [] / [[0, 1315], [7043, 7169], [16407, 17267], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 14 | B | 053591.txt / 076109.txt | compact-survey-e1-053591-v4-20261215 | 7706c729965d5d2d1f5e4e3f262b8dc4a8382704179e4ba9052a11cf4267037a / gen-1797269155-FX5uqN9ryw0Xv6PPbjza / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | 563371bf6a15f480aa7f / b_rule_refs / context=52, packet=4 | 076109.txt / d4251a9bdd39b1cead98d508b15a8df3072c75f1fa8e4f4171a0333cf1c92395 / [12517, 12811] | [] / [[0, 1315], [12517, 12811], [16407, 17267], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 15 | B | 053591.txt / 076109.txt | compact-survey-e1-053591-v4-20261215 | 0ce95d1240d5b2d5502b53dd848e79e94be26de02d9899160ac5e46dd432f07a / gen-1797269171-rdjGyCyCCLTUP74DHQiA / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | afed3d64ca955742cd35 / b_rule_refs / context=54, packet=5 | 076109.txt / d4251a9bdd39b1cead98d508b15a8df3072c75f1fa8e4f4171a0333cf1c92395 / [7379, 7707] | [] / [[0, 1315], [7379, 7707], [16407, 17267], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 16 | B | 053591.txt / 005036.txt | compact-survey-e1-053591-v4-20261215 | da269a15e49e5cace9a3c2447d7a10ab9212138464bbf9463f039034afaad75c / gen-1797269248-q9hK8fXZ3QsDXFAvBMwL / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | 437b72c25f038d74df0b / b_rule_refs / context=65, packet=1 | 005036.txt / 044b7de58b293f6be872f49bd1c0ed4285061d8f29461012117f02ebe4e86e78 / [43616, 44391] | [] / [[0, 1393], [16087, 17615], [43616, 44391], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 17 | B | 053591.txt / 023747.txt | compact-survey-e1-053591-v4-20261215 | 5f718f630c3ada560fdf792e293d31e159df1782c89ac15e03952dd74a6dbb04 / gen-1797269292-7zmr1vbZP5Kds9GsciNZ / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | d230e48bd4427f2775b9 / b_rule_refs / context=71, packet=1 | 023747.txt / 39bccecb80f71540f9955c4b5c58d5ee809fd9a49898579b71718c7c299e2389 / [9024, 9995] | [] / [[0, 1641], [9024, 9995], [19860, 20593], [0, 900], [158, 171]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 18 | B | 053591.txt / 024973.txt | compact-survey-e1-053591-v4-20261215 | 292e2feef4fd3509ecf3240fbece1751cf0f5d570e3ba729370f7606603d0286 / gen-1797269333-rgieKEhAyB3nt2Ubv2Su / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | c573f132ec09b69b2c5f / b_rule_refs / context=76, packet=1 | 024973.txt / ec98c3f79df3f538b62728b9d00053a4781f2f163bf3558ad17f12b6ad89f806 / [21453, 22088] | [[21453, 21631]] / [[0, 900], [20953, 21631], [21631, 22088], [44, 61]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 19 | B | 053591.txt / 024973.txt | compact-survey-e1-053591-v4-20261215 | 94942bb365aa892dd5af4319bb78d7353a286d349e14c5447966cafa8715b5f6 / gen-1797269351-MhRk0mXBfXLcQFTv5PlG / 0 | 25584a2ff10555bb510f76903f79c1bd3999b91c072031937316002df274d221 / need-70b988d548b26b8a25be2981 | b12b9ae33220d422a2c4 / b_rule_refs / context=78, packet=2 | 024973.txt / ec98c3f79df3f538b62728b9d00053a4781f2f163bf3558ad17f12b6ad89f806 / [6630, 6891] | [] / [[0, 900], [6630, 6891], [20953, 21631], [44, 61]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 20 | B | 053591.txt / 034252.txt | compact-survey-e1-053591-v4-20261215 | 7f5a0fa386dc9db268531d0135328517b7ed585e1a83087d19fe25df457ce0d5 / gen-1797269440-qPuiyvKwjHClPnNgW49i / 0 | 2e6397062ffd9d0d66ba441ab4fb2809f527929f1a20fcfc6270aa10cc62eb1d / need-d4203130b0ed6585c3063f06 | 7b7d43692e3cea91ac77 / a_refs / context=88, packet=1 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [10323, 12730] | [[10323, 10473], [10475, 12177], [12179, 12728]] / [[10323, 12730], [8868, 9212], [9212, 9774], [9774, 9855], [9855, 9918], [9920, 10183], [10185, 10321], [10323, 10473], [10475, 10892], [10892, 11045], [11045, 11225], [11225, 11334], [11334, 11633], [11633, 11909], [11909, 12160], [12160, 12177], [12179, 12415], [12415, 12544], [12544, 12647]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 21 | C | 053591.txt / 089349.txt | compact-survey-e1-053591-v4-20261215 | 61187cf788f45f7ed8dfad35ee4c5d88ce8ea4029d474775602040a0dbb01bad / gen-1797269570-5C5y730BAuA521UGB9lA / 0 | 2e6397062ffd9d0d66ba441ab4fb2809f527929f1a20fcfc6270aa10cc62eb1d / need-d4203130b0ed6585c3063f06 | 19d7855f89e1b1c95017 / a_refs / context=99, packet=1 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [10433, 13109] | [[10433, 12856], [12858, 13105], [13107, 13109]] / [[11633, 11909], [12856, 12858], [8868, 9212], [9212, 9774], [9774, 9855], [9855, 9918], [9920, 10183], [10185, 10321], [10323, 10473], [10475, 10892], [10892, 11045], [11045, 11225], [11225, 11334], [11334, 11633], [11633, 11909], [11909, 12160], [12160, 12177], [12179, 12415], [12415, 12544], [12544, 12647]] / [[10473, 10475], [12177, 12179], [12647, 12856], [12858, 13109]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 22 | B | 053591.txt / 001937.txt | compact-survey-e1-053591-v4-20261215 | 4e2e353c60d0a31c8663e407380297b3e26c867c8276fb17618e6ed1d74afc15 / gen-1797269643-womOyH4TXCHUlMoIQDHx / 0 | 2e6397062ffd9d0d66ba441ab4fb2809f527929f1a20fcfc6270aa10cc62eb1d / need-d4203130b0ed6585c3063f06 | 76444e42fdfa9e1b9d75 / b_rule_refs / context=107, packet=1 | 001937.txt / 1d9e2dca43e6bab51ca54ee1e972961c664bbfa17b5bfa3b24a078756056c06c / [3675, 5041] | [] / [[0, 1715], [3675, 5041], [10925, 11465], [0, 900], [25, 38], [52, 66]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 23 | C | 053591.txt / 012839.txt | compact-survey-e1-053591-v4-20261215 | a913a889d6906fd07e86387d5aa6eff8d9ce451424f8ddf9e3babc2443f8b52a / gen-1797269690-yANqQjxjg6tvSs3nYk3w / 0 | 2e6397062ffd9d0d66ba441ab4fb2809f527929f1a20fcfc6270aa10cc62eb1d / need-d4203130b0ed6585c3063f06 | efdea0963194a7e39904 / b_rule_refs / context=112, packet=1 | 012839.txt / dc989fde698575e5cb57819821fb005906e186bd798f6d30a00479cbde10c2cb / [20518, 24066] | [[21718, 22866]] / [[0, 900], [2194, 3094], [20518, 21718], [21718, 22866], [25, 38], [51, 69]] / [[22866, 24066]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 24 | C | 053591.txt / 027878.txt | compact-survey-e1-053591-v4-20261215 | e041e3edebe63ac4f57e5d4caf3e5394257bd66075e014b0e6b69b5d9bc6627f / gen-1797269836-YMiX5qmusvJGBYKVsIRc / 0 | 2e3a30122dc3bcc7ae0df73eca4d148a3ce815246806dbd5e9dac3d71c7b084a / need-d92ef8b7f2406bd3f15effcd | 67baa0853ecf40379649 / b_rule_refs / context=125, packet=2 | 027878.txt / 091ecba6ce8c6fbe77cb75a4d1aa303518044c0c757f6e0152ae35327722e40e / [7539, 11183] | [[8739, 9983]] / [[0, 1024], [7539, 8739], [8739, 9983], [0, 900]] / [[9983, 11183]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 25 | C | 053591.txt / 094029.txt | compact-survey-e1-053591-v4-20261215 | af141c88c6cc5661cbdd4701ae586e937b73f2c5b96b533330817a0e64c54059 / gen-1797269936-rsrOegc0QBXo1pMDAVjS / 0 | 2e3a30122dc3bcc7ae0df73eca4d148a3ce815246806dbd5e9dac3d71c7b084a / need-d92ef8b7f2406bd3f15effcd | 547808728b1bf009575f / b_rule_refs / context=134, packet=1 | 094029.txt / 7f882b44a89554e388ff0cb37fc23cb1e8d9c75b17bb3261bce1b139802290aa / [32390, 35800] | [[33590, 34600]] / [[0, 1585], [32390, 33590], [33590, 34600], [0, 900], [244, 257], [275, 292]] / [[34600, 35800]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 26 | C | 053591.txt / 014486.txt | compact-survey-e1-053591-v4-20261215 | 7f83ce0d458b6738e7db1dc30c3d62611298e7be512c7dac5ea59739413ef25e / gen-1797270118-EuMbNQL9ZAfuFawylVY0 / 0 | 2e3a30122dc3bcc7ae0df73eca4d148a3ce815246806dbd5e9dac3d71c7b084a / need-d92ef8b7f2406bd3f15effcd | 71e6a8693161421423ca / b_rule_refs / context=146, packet=1 | 014486.txt / b84f3aee051542fd7204df608ab4ba094ff7d79e009c71a463376e4d821e6399 / [7501, 10614] | [[8701, 9414]] / [[0, 900], [902, 1802], [7501, 8701], [8701, 9414], [59, 72], [84, 100]] / [[9414, 10614]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 27 | C | 053591.txt / 023667.txt | compact-survey-e1-053591-v4-20261215 | 75f5df75e62168dfdc3c5c0475d52cbf33afe2887e1b3e2dd28e6a5b71b17358 / gen-1797270221-QtYl3RLHug7r9E0cjTo0 / 0 | 2e3a30122dc3bcc7ae0df73eca4d148a3ce815246806dbd5e9dac3d71c7b084a / need-d92ef8b7f2406bd3f15effcd | 19d4d4ef666c213fa9d5 / a_refs / context=155, packet=2 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [10025, 12534] | [[10025, 10321], [10323, 12534]] / [[10321, 10323], [11225, 11334], [8868, 9212], [9212, 9774], [9774, 9855], [9855, 9918], [9920, 10183], [10185, 10321], [10323, 10473], [10475, 10892], [10892, 11045], [11045, 11225], [11225, 11334], [11334, 11633], [11633, 11909], [11909, 12160], [12160, 12177], [12179, 12415], [12415, 12544], [12544, 12647]] / [[10183, 10185], [10473, 10475], [12177, 12179]] | ['success', True, 'passed', None] / pending -> received / action=success |
| 28 | C | 053591.txt / 023667.txt | compact-survey-e1-053591-v4-20261215 | 3ecde541f3d6812528e4325ec35ddf42ab8a8dd076559ae809bd112344e309df / gen-1797270247-vBNEd7gpkkpyyVDSsxQ3 / 0 | 2e3a30122dc3bcc7ae0df73eca4d148a3ce815246806dbd5e9dac3d71c7b084a / need-d92ef8b7f2406bd3f15effcd | ac9e195294146d54aecf / b_rule_refs / context=157, packet=3 | 023667.txt / 0cb6099da2b4b5df8110cc68c5f201dfdb526eeb7b9c566151cd9ed404ceb628 / [6542, 10142] | [[7742, 8942]] / [[0, 900], [1636, 2536], [6542, 7742], [7742, 8942], [25, 38], [51, 70]] / [[8942, 10142]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 29 | C | 053591.txt / 074300.txt | compact-survey-e1-053591-v4-20261215 | 1486b592335f147d7a50ec30c1e8d844c86bdbfe17232966e73825ab42712a05 / gen-1797270439-q2FsVFBhfW9ODwcRuuHJ / 0 | 4cf206adafcd408233ac5ebd8084cc9473415fa0f674d42d7dc5c858d4772ad3 / need-9828b316aa9108c9efef006f | e061ee21af30534e5e7b / a_refs / context=170, packet=1 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [10709, 13312] | [[10709, 13105], [13107, 13176], [13188, 13312]] / [[11909, 12160], [13105, 13107], [8868, 9212], [9212, 9774], [9774, 9855], [9855, 9918], [9920, 10183], [10185, 10321], [10323, 10473], [10475, 10892], [10892, 11045], [11045, 11225], [11225, 11334], [11334, 11633], [11633, 11909], [11909, 12160], [12160, 12177], [12179, 12415], [12415, 12544], [12544, 12647]] / [[12177, 12179], [12647, 13105], [13107, 13312]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 30 | C | 053591.txt / 074300.txt | compact-survey-e1-053591-v4-20261215 | 659d808af2e63e85c753695186db806f0ffb0b4cfa75b6a134403a4e9881ac3e / gen-1797270465-bZ0Gw3UmvIKD1YtSNjQC / 0 | 4cf206adafcd408233ac5ebd8084cc9473415fa0f674d42d7dc5c858d4772ad3 / need-9828b316aa9108c9efef006f | 514d27c37671f3835c01 / b_rule_refs / context=172, packet=3 | 074300.txt / 0c262ad1161d6835b754ca69faff09a9bc6d52e92a28a32b262e810053327fd0 / [15653, 19209] | [[16853, 18009]] / [[0, 941], [15653, 16853], [16853, 18009], [0, 900]] / [[18009, 19209]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 31 | C | 053591.txt / 079773.txt | compact-survey-e1-053591-v4-20261215 | 29be8b73902ab65af6d754b18c215e273b7e6c7e4ceb0d6c2e5f0b2533fa1740 / gen-1797270531-NKHQ3LOmoE8hNJZFbmYQ / 0 | 4cf206adafcd408233ac5ebd8084cc9473415fa0f674d42d7dc5c858d4772ad3 / need-9828b316aa9108c9efef006f | e061ee21af30534e5e7b / a_refs / context=177, packet=1 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [10709, 13312] | [[10709, 13176], [13188, 13312]] / [[11909, 12160], [13176, 13188], [8868, 9212], [9212, 9774], [9774, 9855], [9855, 9918], [9920, 10183], [10185, 10321], [10323, 10473], [10475, 10892], [10892, 11045], [11045, 11225], [11225, 11334], [11334, 11633], [11633, 11909], [11909, 12160], [12160, 12177], [12179, 12415], [12415, 12544], [12544, 12647]] / [[12177, 12179], [12647, 13176], [13188, 13312]] | ['success', True, 'passed', None] / pending -> received / action=success |
| 32 | C | 053591.txt / 079773.txt | compact-survey-e1-053591-v4-20261215 | a4e7a9dc570a44de80cbcd939ed15617caea9df508bf5dce22bde528b5e2c0d1 / gen-1797270563-bXmmhqG2mcWIQxPz8Tuz / 0 | 4cf206adafcd408233ac5ebd8084cc9473415fa0f674d42d7dc5c858d4772ad3 / need-9828b316aa9108c9efef006f | 32123c8f5b5c55c822e8 / b_rule_refs / context=179, packet=2 | 079773.txt / 508b182ac09694cce8428977e77ef351e1248d45eb933fcdc1c46e870e7766b2 / [11427, 15164] | [[12627, 13964]] / [[0, 989], [989, 1889], [11427, 12627], [12627, 13964], [0, 900], [397, 475], [521, 534]] / [[13964, 15164]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 33 | C | 053591.txt / 019505.txt | compact-survey-e1-053591-v4-20261215 | 5df660edef2d7b08833ce766f887870667e7a2a57b0ff53dced6223d678dde3f / gen-1797270838-msT07kaABvuOyhnd5Zli / 0 | 4cf206adafcd408233ac5ebd8084cc9473415fa0f674d42d7dc5c858d4772ad3 / need-9828b316aa9108c9efef006f | e35614cffe67d40c3f7d / b_rule_refs / context=196, packet=1 | 019505.txt / 6108dc3ddee37a2b37ea81d6af8eab3c81ff7081c67bd2ed775117910800089f / [17034, 20499] | [[17591, 19299]] / [[0, 900], [2109, 3009], [17034, 17591], [18234, 19299], [326, 339], [352, 364]] / [[17591, 18234], [19299, 20499]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 34 | C | 053591.txt / 026060.txt | compact-survey-e1-053591-v4-20261215 | 4022b1b65fa746aeeda2152b130af3628ba11abcedbc5d259d9ed240c35737f4 / gen-1797270907-01UssFv2xrhD0UIBNgS4 / 0 | 4cf206adafcd408233ac5ebd8084cc9473415fa0f674d42d7dc5c858d4772ad3 / need-9828b316aa9108c9efef006f | 205e3c965bf379499b59 / b_rule_refs / context=200, packet=1 | 026060.txt / e3374eada36d609251c4aeb531265cfed8b974a5fbad82123dc2b069dc36efb9 / [12112, 15845] | [[13312, 14645]] / [[0, 900], [12112, 13312], [13312, 14645]] / [[14645, 15845]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 35 | C | 053591.txt / 034252.txt | compact-survey-e1-053591-v4-20261215 | c469da7fc0dd80900b2b2c8cebc3af854e6efeea273b7e43484df4b7670485bd / gen-1797270971-13mZAzARy1TpPnE117Sz / 0 | 4cf206adafcd408233ac5ebd8084cc9473415fa0f674d42d7dc5c858d4772ad3 / need-9828b316aa9108c9efef006f | 1ca700e9b12756067f19 / b_rule_refs / context=204, packet=1 | 034252.txt / 757b7595082163454cd51db48eaca25b747ef1f66dfc81f75ba1db0536af6244 / [915, 4136] | [[2115, 2936]] / [[0, 900], [915, 2115], [2115, 2936]] / [[2936, 4136]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 36 | C | 053591.txt / 019505.txt | compact-survey-e1-053591-v4-20261215 | ed74b39fccbc53ff4840d4672d658ad28df5f5fa9306de3e9717fa43ab23ac7c / gen-1797271370-mdJExr2OxNj7D0nsugA5 / 0 | 004ec2896a1969766e092e32e9a2dfe55be58947c7b0e83551bffa85e09061eb / need-13612b6c75755959d2e65795 | e563f43559e34836bed4 / b_rule_refs / context=229, packet=1 | 019505.txt / 6108dc3ddee37a2b37ea81d6af8eab3c81ff7081c67bd2ed775117910800089f / [11428, 14953] | [[12628, 13753]] / [[0, 900], [2109, 3009], [11428, 12628], [12628, 13753], [326, 339], [352, 364]] / [[13753, 14953]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 37 | B | 053591.txt / 050682.txt | compact-survey-e1-053591-v4-20261215 | f79e9e85213638d07501f1dff24e8b81156d64cf98feb4b638ec876deb06cc3d / gen-1797271647-CbCdeGXmMPR38ovEFwyJ / 0 | 59562b4429492aaf6c7a104b2c1291bc3c5e4a3afc70f38d554fc8f5ab602bd6 / need-ee7af7f2239ef4e3ca0d0626 | 30813b210a312b6b2758 / b_rule_refs / context=245, packet=1 | 050682.txt / 3a04f9d4bb6b2d5d5c6ffb6c108e34dcdaea974d02e23cf135771d767c15b5b1 / [12101, 12901] | [[12101, 12279]] / [[0, 1750], [10851, 12279], [12279, 12901], [0, 900], [25, 38], [53, 67]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 38 | B | 053591.txt / 071670.txt | compact-survey-e1-053591-v4-20261215 | 10e82178d64f92e68745eebc1076a4b6026868864a62607d99f81bccd997f28a / gen-1797271760-3QqRhJ6vTHDKbLz92Nkb / 0 | 59562b4429492aaf6c7a104b2c1291bc3c5e4a3afc70f38d554fc8f5ab602bd6 / need-ee7af7f2239ef4e3ca0d0626 | e27399c7bba84e3cf692 / b_rule_refs / context=251, packet=1 | 071670.txt / 06663f8fa2c24c95cf308cfe7f078c5657fc804676666f4761b301ad3a2c244f / [33982, 34504] | [] / [[0, 900], [932, 1832], [19984, 21421], [33982, 34504], [25, 38], [53, 70]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 39 | C | 053591.txt / 073660.txt | compact-survey-e1-053591-v4-20261215 | 4370bb3cfb013dde10cd4eb6c81fce232e2cbbd6cc686595d71d9d72d6a5e4ca / gen-1797271850-lf8l7ujUAglszHmWEkOn / 0 | 59562b4429492aaf6c7a104b2c1291bc3c5e4a3afc70f38d554fc8f5ab602bd6 / need-ee7af7f2239ef4e3ca0d0626 | bebd4e7ea32d65ea0a75 / b_rule_refs / context=255, packet=1 | 073660.txt / d633d447d11e1997618d8070695b2d6020a79c0035a0cfc303bb0d7a2abc1d36 / [30286, 33500] | [[31486, 32300]] / [[0, 1482], [30286, 31486], [31486, 32300], [0, 900], [318, 389], [402, 415], [443, 458]] / [[32300, 33500]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 40 | C | 053591.txt / 008459.txt | compact-survey-e1-053591-v4-20261215 | 9ce0168502cf584942774659546c4a1585ad1dbbf92e9ca2257fea0dc456267a / gen-1797272063-LbqwHrRl69tYrm6KKUKD / 0 | 3eb493eaf684c68da61eba65668c9a8b3b72c28d65ce1c76aad228d4f1775aa4 / need-ce747e71bd77f27781feefc8 | 19c7bed736ed6af5ab12 / b_rule_refs / context=265, packet=1 | 008459.txt / 5d6e53319e9059278b3e4bccda17ab1d8be76a6585771f235b4ecb6c7f43f0fd / [11458, 14480] | [[12658, 13280]] / [[0, 1362], [11458, 12658], [12658, 13280], [0, 900], [25, 38], [58, 72]] / [[13280, 14480]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 41 | B | 053591.txt / 060540.txt | compact-survey-e1-053591-v4-20261215 | 32dfad46a34ba121705096b8f7aed246907a1d3cf81b341108ccb183044686e1 / gen-1797272248-jySCUD1KDUvCj6e9MymE / 0 | 3eb493eaf684c68da61eba65668c9a8b3b72c28d65ce1c76aad228d4f1775aa4 / need-ce747e71bd77f27781feefc8 | e58dc555b38fe5bbd736 / b_rule_refs / context=274, packet=1 | 060540.txt / 901d889e76797a0bd69fcc8deff1087cb41e6d1bb03bac4bf739b785ff83e32e / [7083, 7991] | [] / [[0, 1298], [6246, 6856], [7083, 7991], [0, 900], [25, 38], [54, 73]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 42 | B | 053591.txt / 075395.txt | compact-survey-e1-053591-v4-20261215 | 865c5259d6cf8ebeea882cf4cce2b351d7ae33a750cdcc18323d81f3c876f4b6 / gen-1797272389-QB9nGyu3I0TToXE609v9 / 0 | 3eb493eaf684c68da61eba65668c9a8b3b72c28d65ce1c76aad228d4f1775aa4 / need-ce747e71bd77f27781feefc8 | 4e22e0604cc9a2aaaed6 / b_rule_refs / context=281, packet=1 | 075395.txt / 84e22a7322efb37be6b51ffeb9872fd7dd46afb5d1b35c02c14d81d9e6dfed2a / [22502, 23082] | [] / [[0, 1739], [22502, 23082], [0, 900], [158, 171]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 43 | B | 053591.txt / 076758.txt | compact-survey-e1-053591-v4-20261215 | d6c0687c860be9234032fd2d5b735fd5789f5e53a60e78336d5147e7d62b4ad1 / gen-1797272491-rYbT7MVWUm8xUsL5Xrwf / 0 | 3eb493eaf684c68da61eba65668c9a8b3b72c28d65ce1c76aad228d4f1775aa4 / need-ce747e71bd77f27781feefc8 | 36b2880e6b693da824dd / b_rule_refs / context=286, packet=1 | 076758.txt / e380548b7a2a102a3c5924d78e1e6a7d4bf71073206feefd3724a0a3716556f9 / [25706, 27187] | [] / [[0, 3134], [25706, 27187], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 44 | C | 053591.txt / 030760.txt | compact-survey-e1-053591-v4-20261215 | cb8969eadcc5ff7242ca82e7c69bea87716eb4b098ceb0823435bff163a7f397 / gen-1797272936-npkeIkVJURUOyK5UVxnU / 0 | afbeae1c7e969c0199729c4ee44d8b2c66e7a5f35bbc1d19a5af5b98b8571465 / need-d037a830063f451b5fd64452 | 95cb299ae04cf5dc6ad4 / b_rule_refs / context=306, packet=1 | 030760.txt / 3539089fb78b1a410576dbeb15f7117e1f7e025a7fe3e39b2f15fdef5e06bc50 / [8306, 11517] | [[9506, 10317]] / [[0, 900], [974, 1874], [8306, 9506], [9506, 10317], [25, 38], [55, 69]] / [[10317, 11517]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 45 | B | 053591.txt / 034861.txt | compact-survey-e1-053591-v4-20261215 | fa1eac86bbbfd9b2d8cce0dc0cb57206b47cc6694bc7c671a708e14f36fdde36 / gen-1797273117-BaF8AUYhXAugtPNRlnqn / 0 | afbeae1c7e969c0199729c4ee44d8b2c66e7a5f35bbc1d19a5af5b98b8571465 / need-d037a830063f451b5fd64452 | 8d41cd378c6e122afc3f / b_rule_refs / context=314, packet=1 | 034861.txt / 7940b53258f9afc32d86a65dc33d57e71cd9455e57ee78eac0e2b4c001ba2ef5 / [2140, 2512] | [] / [[0, 900], [2140, 2512]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 46 | B | 053591.txt / 006346.txt | compact-survey-e1-053591-v4-20261215 | 3a9998c166436ea68159ba389aebb5dd454145cb3b9aa6c2205993ba39da3356 / gen-1797273738-b2Jri0wY9bR54sXKMscW / 0 | 450c9c28a49997062f7087368deb004ab16d438d63ff66eb3183c63a56fc34b5 / need-49d24cb3cf2663e3a27fdd38 | 00c0731c83a80d62f833 / b_rule_refs / context=340, packet=2 | 006346.txt / f6e6bc764a06f85293170d13bb70a13a725b007b49f1e24b388240d4ecbb84c1 / [3125, 4295] | [] / [[0, 1650], [3125, 4295], [19668, 20719], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 47 | B | 053591.txt / 043919.txt | compact-survey-e1-053591-v4-20261215 | 04e5676c5088074578f47377dd5b86922c65ec58b7047057c8a5dbf5f550fc85 / gen-1797273992-huRUrxwiSnsm9VllVeYV / 0 | 450c9c28a49997062f7087368deb004ab16d438d63ff66eb3183c63a56fc34b5 / need-49d24cb3cf2663e3a27fdd38 | 14de00c276abd0686e0d / b_rule_refs / context=350, packet=2 | 043919.txt / 0915c09bf928bfa0c971a06b4b69203565590895b6f559971d5a55a935afedcf / [15576, 17003] | [] / [[0, 1211], [15576, 17003], [21827, 22693], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 48 | C | 053591.txt / 043919.txt | compact-survey-e1-053591-v4-20261215 | 2f3ae9f3943f4835e46df009a1f320303c46733e7629d197ed431f6e49f283dd / gen-1797274045-j8I50dPkRVsCa38vGd3U / 0 | 450c9c28a49997062f7087368deb004ab16d438d63ff66eb3183c63a56fc34b5 / need-49d24cb3cf2663e3a27fdd38 | a8e76e96c21d11b44992 / b_rule_refs / context=352, packet=3 | 043919.txt / 0915c09bf928bfa0c971a06b4b69203565590895b6f559971d5a55a935afedcf / [20627, 23893] | [[21827, 22693]] / [[0, 1211], [20627, 21827], [21827, 22693], [0, 900]] / [[22693, 23893]] | ['success', True, 'passed', None] / pending -> released / action=success |
| 49 | B | 053591.txt / 043919.txt | compact-survey-e1-053591-v4-20261215 | 4434b84737bdf25c1c9d9f88053ccd6b09b56fa3376ef244a1814f96f90536d4 / gen-1797274099-3MdfWwA8iTHdf3MXDrb2 / 0 | 450c9c28a49997062f7087368deb004ab16d438d63ff66eb3183c63a56fc34b5 / need-49d24cb3cf2663e3a27fdd38 | f6440864c29e153e6d7e / b_rule_refs / context=354, packet=5 | 043919.txt / 0915c09bf928bfa0c971a06b4b69203565590895b6f559971d5a55a935afedcf / [15077, 15346] | [] / [[0, 1211], [15077, 15346], [21827, 22693], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 50 | B | 053591.txt / 074300.txt | compact-survey-e1-053591-v4-20261215 | 6ead8c18cdd351b75fb3dfac2f80b8eaa114657dd7c53bf234cc764b97889151 / gen-1797274206-e6lcZE61UhmTfay0n51j / 0 | 450c9c28a49997062f7087368deb004ab16d438d63ff66eb3183c63a56fc34b5 / need-49d24cb3cf2663e3a27fdd38 | b952b5c0a3beb7f47ea4 / b_rule_refs / context=358, packet=1 | 074300.txt / 0c262ad1161d6835b754ca69faff09a9bc6d52e92a28a32b262e810053327fd0 / [19107, 20306] | [] / [[0, 941], [16853, 18009], [19107, 20306], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 51 | B | 053591.txt / 069632.txt | compact-survey-e1-053591-v4-20261215 | 0cd8fbd955975f894d447a9ff28f1bd60482a9db13cfffda770a24e978024203 / gen-1797274518-Z0Yv1m9JRU4Z1yGjpMy5 / 0 | 57c6efde1a8a96d399f3a5ecec88b0702b2d9371a25d5b94ab0c17245fdb9f56 / need-2b37426d371470a4e7902281 | 7b59229798630c598840 / a_refs / context=369, packet=1 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [5232, 6705] | [[5232, 5859], [5861, 6217], [6219, 6705]] / [[5232, 6705], [4798, 4978], [4978, 5230], [5232, 5559], [5559, 5750], [5750, 5859], [5861, 6217], [6219, 6703], [6705, 7008], [7008, 7125]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 52 | B | 053591.txt / 082664.txt | compact-survey-e1-053591-v4-20261215 | 298099cdd26eba81f8295625d174f7327b41254bf410268a0443aab663b522a6 / gen-1797274841-KBAchk4nuBs1wX1BIiTE / 0 | 57c6efde1a8a96d399f3a5ecec88b0702b2d9371a25d5b94ab0c17245fdb9f56 / need-2b37426d371470a4e7902281 | 2892af17ecb9f8a698ea / b_rule_refs / context=380, packet=2 | 082664.txt / 6caad726fb60c1b0fafb29bab59f9385c297c2bc78e847105b33631cdaf0bd0b / [11516, 11674] | [] / [[0, 1024], [11516, 11674], [12956, 13587], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 53 | B | 053591.txt / 040729.txt | compact-survey-e1-053591-v4-20261215 | 7fa40c32e7719f15ea5b3eda662c0c452b7571be053b56a942bd79d56c987372 / gen-1797275689-2PwQYffZmGap8oPGYZlC / 0 | 953b6750829379423d0e598c13b5166f51b2ae6632df21f4fcf1feec612b8327 / need-63d44d3aed848717faea9e82 | ed6c5598101d25c6e579 / b_rule_refs / context=406, packet=1 | 040729.txt / acb9ee8e5137bb1acb4e6dc35db63ec4ab8ce2e807a2812226c2dbaba5affa8b / [14045, 14574] | [] / [[0, 1024], [10593, 11254], [14045, 14574], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 54 | B | 053591.txt / 045501.txt | compact-survey-e1-053591-v4-20261215 | 4cc3414812a910ce5c38f96228b220f26e13b9b81c0d0d0c0aafd245cd0570ec / gen-1797275886-6rRZcllu9SgU0uC2g05u / 0 | 953b6750829379423d0e598c13b5166f51b2ae6632df21f4fcf1feec612b8327 / need-63d44d3aed848717faea9e82 | bb9d833fed0a3597fbe4 / b_rule_refs / context=412, packet=2 | 045501.txt / 891bab6be9c1999d3d1cd7d293a7bb32e3f2af16e7d7999af733c361ef92cdb6 / [22032, 22188] | [] / [[0, 900], [2042, 2942], [6454, 7239], [22032, 22188], [25, 38], [54, 72]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 55 | B | 053591.txt / 045501.txt | compact-survey-e1-053591-v4-20261215 | 9bde2b58fb357ef60718e1719a4642269f01e896cb5535b2f69d414bbaed274d / gen-1797275961-egRfFTmhvzkIloqUn3Fr / 0 | 953b6750829379423d0e598c13b5166f51b2ae6632df21f4fcf1feec612b8327 / need-63d44d3aed848717faea9e82 | 3c9ae8e12a96b7ad8afe / b_rule_refs / context=414, packet=3 | 045501.txt / 891bab6be9c1999d3d1cd7d293a7bb32e3f2af16e7d7999af733c361ef92cdb6 / [20157, 21338] | [] / [[0, 900], [2042, 2942], [6454, 7239], [20157, 21338], [25, 38], [54, 72]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 56 | B | 053591.txt / 045501.txt | compact-survey-e1-053591-v4-20261215 | fe7b9a775755685bb3c0bba6be508f8ce3620be84c928f05b6c223499e8e4461 / gen-1797276033-agNEoBgRGsHtFv6bXDOK / 0 | 953b6750829379423d0e598c13b5166f51b2ae6632df21f4fcf1feec612b8327 / need-63d44d3aed848717faea9e82 | 277dc9ffbc76a84f3ffc / b_rule_refs / context=416, packet=4 | 045501.txt / 891bab6be9c1999d3d1cd7d293a7bb32e3f2af16e7d7999af733c361ef92cdb6 / [4660, 5156] | [] / [[0, 900], [2042, 2942], [4660, 5156], [6454, 7239], [25, 38], [54, 72]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 57 | B | 053591.txt / 045501.txt | compact-survey-e1-053591-v4-20261215 | e48e50823c9f42e697278cc4a92ca7697181b79643882f06e91068ac28d724d9 / gen-1797276108-Armbj9IlxTZVNQM3ZzRD / 0 | 953b6750829379423d0e598c13b5166f51b2ae6632df21f4fcf1feec612b8327 / need-63d44d3aed848717faea9e82 | 4eb1a8497af617991e79 / b_rule_refs / context=418, packet=5 | 045501.txt / 891bab6be9c1999d3d1cd7d293a7bb32e3f2af16e7d7999af733c361ef92cdb6 / [21340, 21699] | [] / [[0, 900], [2042, 2942], [6454, 7239], [21340, 21699], [25, 38], [54, 72]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 58 | B | 053591.txt / 045501.txt | compact-survey-e1-053591-v4-20261215 | 0470713a84110c6c9f6414d53666f0cf32bae504a063a28fdcc28f1bfb7ff943 / gen-1797276266-NGlFNZsiRZu5UOcT14aQ / 0 | 953b6750829379423d0e598c13b5166f51b2ae6632df21f4fcf1feec612b8327 / need-63d44d3aed848717faea9e82 | b1c25f2d092102ae6bf0 / b_rule_refs / context=420, packet=6 | 045501.txt / 891bab6be9c1999d3d1cd7d293a7bb32e3f2af16e7d7999af733c361ef92cdb6 / [19831, 20155] | [] / [[0, 900], [2042, 2942], [6454, 7239], [19831, 20155], [25, 38], [54, 72]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 59 | B | 053591.txt / 023441.txt | compact-survey-e1-053591-v4-20261215 | 29e5f9ec808cd129280d17ca294183088b54d40df42deda4579c38b22f255ae0 / gen-1797276855-AuX28jRlx1Es7jxOqIgv / 0 | 953b6750829379423d0e598c13b5166f51b2ae6632df21f4fcf1feec612b8327 / need-63d44d3aed848717faea9e82 | 273e657b537aaf8e6a32 / b_rule_refs / context=436, packet=1 | 023441.txt / e35d19ba986051a660d4c6fe7eae3cf4b2574fa8d63f3a59dceb464ef8fa7f88 / [2166, 2318] | [] / [[0, 1517], [2166, 2318], [2619, 3726], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 60 | B | 053591.txt / 079472.txt | compact-survey-e1-053591-v4-20261215 | 7c731ffb71a31d4cf2ed78f1cbbc2703b23a1268fdac679a713fbef3be4074f4 / gen-1797277475-OdMdQurOHJOSh0v4VfbM / 0 | ca6e7785e8280dd1488d51570a21f385a1e65d23803e9c3e2d766092b8c0a48b / need-e178003f4e106fc8034ede7d | ae202f3e4164b04b73f8 / b_rule_refs / context=451, packet=1 | 079472.txt / 5136adee2e7ae93cd11fa6b5840e150400ead048edc44f13cbfa4992a030cd7f / [36446, 36758] | [] / [[0, 914], [22805, 23426], [36446, 36758], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 61 | B | 053591.txt / 079472.txt | compact-survey-e1-053591-v4-20261215 | 19ae38b5d3a7904e83e111bee447f23d0403fca30dcb7a4ad91afe53d550d1c4 / gen-1797277554-nj62JjdpuCs89cYuGXis / 0 | ca6e7785e8280dd1488d51570a21f385a1e65d23803e9c3e2d766092b8c0a48b / need-e178003f4e106fc8034ede7d | 2cba697c0ab6f44ce492 / b_rule_refs / context=453, packet=2 | 079472.txt / 5136adee2e7ae93cd11fa6b5840e150400ead048edc44f13cbfa4992a030cd7f / [40013, 41018] | [] / [[0, 914], [22805, 23426], [40013, 41018], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 62 | B | 053591.txt / 004268.txt | compact-survey-e1-053591-v4-20261215 | e82b093b963046499414db7329984f1afd39a6fab6b0242731509bd0e9bc95d6 / gen-1797278025-ana929Z0tS95DZ8gNs4y / 0 | ca6e7785e8280dd1488d51570a21f385a1e65d23803e9c3e2d766092b8c0a48b / need-e178003f4e106fc8034ede7d | d94ec3d5bf12032a32cb / b_rule_refs / context=465, packet=1 | 004268.txt / 7c9e0434dcb295d973b16948f200fbddff5c094dbe9f3452164d92227594d4ba / [6578, 8189] | [] / [[0, 900], [2317, 3217], [6578, 8189], [10541, 11149], [25, 38], [51, 66]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 63 | B | 053591.txt / 046810.txt | compact-survey-e1-053591-v4-20261215 | ba2d929a70683347181464073d55b8b59d2b6e3bcf3ebdf3d5916697a2422daa / gen-1797279081-fzkhQ7ME1zfuVddHicID / 0 | a98078822ed94ca5db5433288e6b48325c405dbc3c9106fbb779cf3d5e0202a5 / need-5c8b10267c992bf8092ef42e | 84beb5c999747e450f1a / b_rule_refs / context=486, packet=1 | 046810.txt / 1854d2e6edfd0f5c9edd53673a51c28354388c55298ff6d4e0028543af3e9778 / [16611, 17127] | [] / [[0, 1750], [15137, 16461], [16611, 17127], [0, 900]] / [] | ['success', True, 'passed', None] / pending -> received / action=success |
| 64 | C | 053591.txt / 011121.txt | compact-survey-e1-053591-v4-20261215 | 63b4bb5a36cbde2d262ae8cc1841d520bafb92157da4f2c1863a5262fe6a5256 / gen-1797280655-pKYAaAHta7kpunqJ43nz / 0 | 1a693691ae9bf75efd6290ef4e295d399c3a7f28e47a1fb92be647685f4825b7 / need-f6c2f06fdc4b91bc9a641d79 | 7dd474fdff8a80474e90 / a_refs / context=523, packet=2 | 053591.txt / 3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989 / [5019, 7903] | [[5019, 5230], [5232, 7903]] / [[5230, 5232], [6219, 6703], [4798, 4978], [4978, 5230], [5232, 5559], [5559, 5750], [5750, 5859], [5861, 6217], [6219, 6703], [6705, 7008], [7008, 7125]] / [[5859, 5861], [6217, 6219], [6703, 6705], [7125, 7903]] | ['success', True, 'passed', None] / pending -> received / action=success |

## Provenance lookup

Historical root: `C:\Users\ducva\.codex\worktrees\compact-survey\coliee-case-retrieval`. Per row, use `cache/cm4-runs/<run>/cases/0001-<query-stem>/work/native/session/events.sqlite3` (read-only). Request admission gives `cm_manifest_path` under that session; actual attempt body is `../openrouter_requests/<request-id>/attempt.json` for these zero-retry release attempts. Call ID is the provider call ID from REQUEST_LEDGER.csv, not a source ref. Final wire excerpt aliases resolve through manifest.wire_aliases to immutable manifest.excerpts. Exact canonical refs used for each release follow.
1. `64257c20d04ba0d6d6d410076084b3df8cf3ed83ffacaceab647ec8af175890d`: ["e385224a5a222d99e6ca6b5671fad82e6b55ad15ac09311b0342d2e226e0fe1a", "83eff79b7218e681e482a1ae62217911083d4b7b92be6a0cc5e143a9b7d94073", "24532713f145cd277cd1daa046775164e50385d9a0b39be5bda00a6747ea0eaf", "26bac837ebe4794c10cb7111fe1c235f579817ae801fb25ce453ffe351b08cfa", "1cf30b3d3a15fe6f01b10b606f862f55cc98559d03c444ecb9f47b6607999c04", "77ee63f5f56e1645b79759afe7a0ace66032d329766a0d345e31936494b35e46", "a7d5e586246d8dfbca4037aec2f37e5fa39d6298d79a2b1fc54aa1136d0eff42", "cc9be91f99cdfdb3041c112034671ae1f20acc631c76dfe1775068cdd90e2bbb", "45443735aabc9478248b38783bb9638d870e79fbc8f1afc1bc60d6b70eb99e70", "9f2ede9c22b4578b7bc1eac5ab74358edad71365e2707d426fc71c003fe73701", "5e339f4289e307eb3cdac511203388754a273a12ed4a28632ae6611c24f4626b", "f0913a35a29f4380ce97fb3ec1705661f44b23473f37c8a70adc722f261f4bf1", "236a7258a2f2a7bd2c41641ca8c2a2f36a5ca6b784284aa6f5d79b9d9feeff39", "e7eeaf08c59c627d423e2bfd4ca73284db46d911c83e7d988f966f8234816417", "b7325427e47598022acf7e2ce5babc04c9547fb5858b667d73f551f053c11fe9", "058f2ffb2d62c6c62da7fbb9094be6df2df3b2891831bb6f7588fd8214c32abf", "faa247d68c75c5fb68fb39600a848251b71895b572ae7c200c2b55db84f73188", "63501086be6f2f7cce5ab38ad42b9e06111b418c4bbff9cb003ccdc121f78495", "758d6e91bf652636012602470a6d644c43242b1c32575299499f4365f20fc78c"]; errors=[]; historical finalize menu=[]
2. `0ca17a43165c354f408e728f158818c4683a1ecfefbd27b8b012225d6e263524`: ["2ad93ba3168b4a486d0bf277fb395231cda9b7dd2c9cf8423971659f6f3e3c87", "83eff79b7218e681e482a1ae62217911083d4b7b92be6a0cc5e143a9b7d94073", "24532713f145cd277cd1daa046775164e50385d9a0b39be5bda00a6747ea0eaf", "26bac837ebe4794c10cb7111fe1c235f579817ae801fb25ce453ffe351b08cfa", "1cf30b3d3a15fe6f01b10b606f862f55cc98559d03c444ecb9f47b6607999c04", "77ee63f5f56e1645b79759afe7a0ace66032d329766a0d345e31936494b35e46", "a7d5e586246d8dfbca4037aec2f37e5fa39d6298d79a2b1fc54aa1136d0eff42", "cc9be91f99cdfdb3041c112034671ae1f20acc631c76dfe1775068cdd90e2bbb", "45443735aabc9478248b38783bb9638d870e79fbc8f1afc1bc60d6b70eb99e70", "9f2ede9c22b4578b7bc1eac5ab74358edad71365e2707d426fc71c003fe73701", "5e339f4289e307eb3cdac511203388754a273a12ed4a28632ae6611c24f4626b", "f0913a35a29f4380ce97fb3ec1705661f44b23473f37c8a70adc722f261f4bf1", "236a7258a2f2a7bd2c41641ca8c2a2f36a5ca6b784284aa6f5d79b9d9feeff39", "e7eeaf08c59c627d423e2bfd4ca73284db46d911c83e7d988f966f8234816417", "b7325427e47598022acf7e2ce5babc04c9547fb5858b667d73f551f053c11fe9", "058f2ffb2d62c6c62da7fbb9094be6df2df3b2891831bb6f7588fd8214c32abf", "faa247d68c75c5fb68fb39600a848251b71895b572ae7c200c2b55db84f73188", "63501086be6f2f7cce5ab38ad42b9e06111b418c4bbff9cb003ccdc121f78495", "758d6e91bf652636012602470a6d644c43242b1c32575299499f4365f20fc78c"]; errors=[]; historical finalize menu=[]
3. `0c8f04824ebf886dc004a2f853554609b9ac41ec68179d2319c45d8489609029`: ["49d40def553931be7675575cc004e1a7585cd1e627c567980e76b8ac42e96eaf", "bc464f5ad90b6fff3f3910ce07995d5b9effc94b4d80ad7acb8ffeb089af1748", "9d3b10f41abe00bc4186734627b79f1e79cb02eb4a7038b74f655f7c7549e12b"]; errors=[]; historical finalize menu=[]
4. `ea2bf1a7e24e4143652b1049aaf4dc94d0c62dbc90cae7d7d5e491efe89e7967`: ["7620662ea0246352d65069afa84754122cee087b608e5ed4b22be0564d8745aa", "789883691c6053939dcd08c5177d6be96f0599d19609ca284283e595c1d69f58"]; errors=[]; historical finalize menu=[]
5. `ffe5c1ce85c9a17ddaca9e877fc877150e2bcf259433a2f252da867d16dd1b65`: ["84e85f4aca70166f30f2eeca672fd79125592c21ccaea29a2978c5b6533f00ce", "de8d15e5a7bd184249939ebde4751407bc16f4936e0138a3ef166b7253251f79", "8dede52cd74b157cffaef18d0c39ff103e7ab2c045614bbfc296d611df3809fa"]; errors=[]; historical finalize menu=[]
6. `8c5477766180d03c8694a0b270a4f3b630433c56b280f6e5aafce6e4655c19cc`: ["bd246fe2f043af07adeb513422d49002efa403af2227bf0575180d161f23a7d5", "2a67e407f8c14a2a021f5278070af36a3bdfd05802c976cb04097812a510e670", "2d2445695715d1db0d2c992b0e9094b70eed87ff977b6e53e2085efe068df437"]; errors=[]; historical finalize menu=[]
7. `28a007cb0d00de1ea808e3b964e247a158af19ffa604f09ae5dee110698f9947`: ["16af1f351689aae554020b15ed5303437fddcdb47318ef9116e5b5202feebf1d", "dd59dd03b3803b4362562e47bce8d4340e922c1ab89bde76771b711bd5196375", "b2f03843cdbab33f90995dcadc665df5f0a5025e7493317938e2fdcbd8c529ee"]; errors=[]; historical finalize menu=[]
8. `000241bcf7a57a970be3cf63a7310bde73b6b6ed873b1d4cbf6fe91ca1a51791`: ["c865f04df976495fb10ae66720b8996a37c73564c4b098b3029459cd19366b7b", "dce10cde57225542660e32f271ce2b9df4f727d8c2dc6d761d8a478955cb02fa", "80ff9456edac5966a4cc0fa0b4f479b8dfda266801334d3896d40ba722ac12ab", "01dc608d570ecb7390e57e57c712fef2f72e8f2bba254a694e78d1317eb958a3", "ff441b6996b4bb67e4f5ddd30d34f8f3056041cf771260da776d680e73c3f3e6", "686666bb71e8e514454952d2fc677054c197422b2aa9f7370981c6b07babdee7", "dd9bdfe09bfdd3d895e5e9eaf9a5c5c2d33f3d86307fc63f39b9ff0a52a3acbd", "fcf12001d6cf207dc8df8ae0470e0592ca9d8cfb520728f46eeea1a79d4e2b42", "04374ee521b19ec22ee4ff5b489d853598ba5e0188d299fdcaf99f93f5947f5b", "b0b09f918a129f6f41f7209bccd5f4e313ebdb96df5662d4c091f9d641fb175d"]; errors=[]; historical finalize menu=[]
9. `53c5824d017254bbc724705afbf557fc13f0b43a29ff4e828325d977bf7a60b9`: ["74959ddfef0de54814acc6a933869121f26022a3ea3c9a2afca3fad6f8595da0", "51f62f1196cff28c5af8e79943e8608a9a0224989e9e89b23d402f5f5dffd2d4", "81b0d386590f87959f6395a6f0fcc69e567929c9ad77d725208f90447e2c933c", "0c02020522a09f191d12cf33c8dcab504487c8d582fee083cb8c1dbe5539210f"]; errors=[]; historical finalize menu=[]
10. `e852afb7f3175bb36e0fa19585d7c8323380511eb7dc3d465d9d37a962339c6e`: ["74959ddfef0de54814acc6a933869121f26022a3ea3c9a2afca3fad6f8595da0", "4e6be9ad88b842591ad70f9c751ece179930c9f8a6e7c7d07407e59d9b230898", "81b0d386590f87959f6395a6f0fcc69e567929c9ad77d725208f90447e2c933c", "0c02020522a09f191d12cf33c8dcab504487c8d582fee083cb8c1dbe5539210f"]; errors=[]; historical finalize menu=[]
11. `5cbc1511d35a618345b0b242888ff49a35dacc340e91acc5fd954415beec7aef`: ["019973d1248eed1bb26d21afe92984f59c81604e4d0e9655d4c044ebff4793b6", "dce10cde57225542660e32f271ce2b9df4f727d8c2dc6d761d8a478955cb02fa", "80ff9456edac5966a4cc0fa0b4f479b8dfda266801334d3896d40ba722ac12ab", "01dc608d570ecb7390e57e57c712fef2f72e8f2bba254a694e78d1317eb958a3", "ff441b6996b4bb67e4f5ddd30d34f8f3056041cf771260da776d680e73c3f3e6", "686666bb71e8e514454952d2fc677054c197422b2aa9f7370981c6b07babdee7", "dd9bdfe09bfdd3d895e5e9eaf9a5c5c2d33f3d86307fc63f39b9ff0a52a3acbd", "fcf12001d6cf207dc8df8ae0470e0592ca9d8cfb520728f46eeea1a79d4e2b42", "04374ee521b19ec22ee4ff5b489d853598ba5e0188d299fdcaf99f93f5947f5b", "b0b09f918a129f6f41f7209bccd5f4e313ebdb96df5662d4c091f9d641fb175d"]; errors=[]; historical finalize menu=[]
12. `57669b5f994dc2506225748e785257bfd9eb17ce72cfbf0370c608722bf701be`: ["96f6b394e8b51c4eeb694e7f389e3d868f46f7f2a892789649a82dafe1628ef2", "216933fb38b6104adc8d81748dfaf97abdd93234367e65ca0af00d15ec65129e", "45ec9b1e81f0af93d86f675fae49ebe320e94c9fa55ea89f08327b02231cf638", "76e37fa1c91ffc092df45fd6ef421a8b41efd75b40ff84c78aba369102904799"]; errors=[]; historical finalize menu=[]
13. `80b2be955e887058948ff5922ae9f4edc1bfdfb65641156fc5f12ff83e8ac9bc`: ["96f6b394e8b51c4eeb694e7f389e3d868f46f7f2a892789649a82dafe1628ef2", "eb6c82754db96b641a3f673b6dff4b377657fe5acf0e4653d1bda94142d46512", "45ec9b1e81f0af93d86f675fae49ebe320e94c9fa55ea89f08327b02231cf638", "76e37fa1c91ffc092df45fd6ef421a8b41efd75b40ff84c78aba369102904799"]; errors=[]; historical finalize menu=[]
14. `7706c729965d5d2d1f5e4e3f262b8dc4a8382704179e4ba9052a11cf4267037a`: ["96f6b394e8b51c4eeb694e7f389e3d868f46f7f2a892789649a82dafe1628ef2", "cdb78861d82e7d8a9a6339cf049cb2f35e2206bb49e12717552843cc427f2781", "45ec9b1e81f0af93d86f675fae49ebe320e94c9fa55ea89f08327b02231cf638", "76e37fa1c91ffc092df45fd6ef421a8b41efd75b40ff84c78aba369102904799"]; errors=[]; historical finalize menu=[]
15. `0ce95d1240d5b2d5502b53dd848e79e94be26de02d9899160ac5e46dd432f07a`: ["96f6b394e8b51c4eeb694e7f389e3d868f46f7f2a892789649a82dafe1628ef2", "0b2b56888fdf4ac3660d4b4b690690db80086992de79296469e1550169a0d20e", "45ec9b1e81f0af93d86f675fae49ebe320e94c9fa55ea89f08327b02231cf638", "76e37fa1c91ffc092df45fd6ef421a8b41efd75b40ff84c78aba369102904799"]; errors=[]; historical finalize menu=[]
16. `da269a15e49e5cace9a3c2447d7a10ab9212138464bbf9463f039034afaad75c`: ["9b2234e7a2423db556450a250d9b6fe3b08d9ef8c773a14644e1020c58769957", "2a5f5935b8aa2a629e3ceaf271f0d15c5c9477eace8d878eee990c7877adc701", "3c4ce0247eb9664177d4a6be65c47f130bee95926aadb0f9539dc7a54181c3a7", "f86ef5952e48d3960f0eb5cb9c819bbded473fcbb8b86951594fedbbd42c4cdb"]; errors=[]; historical finalize menu=[]
17. `5f718f630c3ada560fdf792e293d31e159df1782c89ac15e03952dd74a6dbb04`: ["58a5a49f014cb7e088b17d9a4642200ec2518fbfb61b5cfc7a40d017afa3bda3", "d8a2a3e5c21e6c36da2cc01d3d1e2d2f0e28d06e4231c4ab6567bd4e22791a15", "b48aead3d1fb53b1ad31948436b84fe3e5ac3caba590cbda590376b6ddee4d61", "3024eea7decab8982df5fb0af711d5b1929213c67cc324e933f6f052bd262747", "fd109af7423e25707eeb5173198aa0503feb3cf60351d22825845f0bdc0ed608"]; errors=[]; historical finalize menu=[]
18. `292e2feef4fd3509ecf3240fbece1751cf0f5d570e3ba729370f7606603d0286`: ["00d42033fbbe08a9451ccd0582c768c2f10dcd0493cedbed5ac55573b8e5f9f2", "ad57e344013a2400e3373c802a9c258ae7ab9fc0d35d23d4002184b4406f9005", "94b224cc358b56c1647b7c5f1f770a54e70741ec2dfed6da938172f4bd39c6b8", "1322ffdad57ae67076a7e1457c8ced56a190bd4fdd1cd4c5cc5d17a9b3c7026a"]; errors=[]; historical finalize menu=[]
19. `94942bb365aa892dd5af4319bb78d7353a286d349e14c5447966cafa8715b5f6`: ["00d42033fbbe08a9451ccd0582c768c2f10dcd0493cedbed5ac55573b8e5f9f2", "1bdccac2237bbffdb8f6a522ae2c0223fd3bfe81f8de0e0c21ac89d4a6de9133", "ad57e344013a2400e3373c802a9c258ae7ab9fc0d35d23d4002184b4406f9005", "1322ffdad57ae67076a7e1457c8ced56a190bd4fdd1cd4c5cc5d17a9b3c7026a"]; errors=[]; historical finalize menu=[]
20. `7f5a0fa386dc9db268531d0135328517b7ed585e1a83087d19fe25df457ce0d5`: ["78d6b90c6138a226f36a43373aea4232b427b45bf61a8859f1c921956c868187", "fc03bc59681f7324024af6ce7a394479b28a42c0ddc53570cba7efb4ce5ac637", "cb6d97c59fca6154987b025d90132be6fc88076ec88b7c229fd6679b473ba661", "bdccd134af7104b0b48b67e9cf96f2b5dd6dc3405f0bc1c7f758ecbd6a2e8b2c", "e5c58fc12580a366717678480c4bf37835781f879ac98fc6ce6a9a5e3310a7a3", "7e06b414714182e68824be1a232c1ce448232bcdbc34fd39a7ad98741e287b9d", "ff29d3979ab6caf4e7eeda29a0fc4e7d109693b2e0c36bb07ded48e503f8efdb", "a5f65110a287ee246c5e33ab4d2398d876887af94a49f1c8ff1995eb79daefa6", "4a39c720fda9374e2f093e964cbee6cf6bd06eaba225fd2edfaaa447854324fb", "9cc98bddd599e8c8f7c264fc6ab2d51274403c318c567cf8e6ae69041f176253", "a2f960767081be63f25d578fd4f95ac8290e47d3cbff91812cacbb1e3c9c75d5", "5e05b0e62f5aa80d37445c11eb188405ef0b681c6ee9bc9c62df0a93f4fb6606", "1c95a5d8cd46af99988d907adb6102ec591734ff792d8611736f63159d124b31", "82e853d2d345f6c9210b7e5cf5dad29e70b4a75f22fb537716690b13f0515e35", "8f0308be9017443e90382e59f042d5db584ef08beb83a56a26e1c38452e63467", "a53f091034dfed072d2b6847059aa6b70221d4ab1c122b9bf5a9f31630531dd8", "12e252317b1c62082c03348b4216230b6aee51e2bafd6d56ba15d3c55783fd67", "b25ae3b59244c8083ac8cf109cfe41356c2943d9961bc4da66496a48e49e4646", "c6868d167d5aa8ba753c52df0b7e5356ffb7ddb645220f86c2ad5e4d71e9fdc2"]; errors=[]; historical finalize menu=[]
21. `61187cf788f45f7ed8dfad35ee4c5d88ce8ea4029d474775602040a0dbb01bad`: ["b23c76f877f60f1894e90fad44d715a85d6a74df17c59c253cf1312c0f91e8df", "6315a37cc1b334488c3b6fd8861edd8d7ba73beee3e292eb4a2bddb52427567d", "fc03bc59681f7324024af6ce7a394479b28a42c0ddc53570cba7efb4ce5ac637", "cb6d97c59fca6154987b025d90132be6fc88076ec88b7c229fd6679b473ba661", "bdccd134af7104b0b48b67e9cf96f2b5dd6dc3405f0bc1c7f758ecbd6a2e8b2c", "e5c58fc12580a366717678480c4bf37835781f879ac98fc6ce6a9a5e3310a7a3", "7e06b414714182e68824be1a232c1ce448232bcdbc34fd39a7ad98741e287b9d", "ff29d3979ab6caf4e7eeda29a0fc4e7d109693b2e0c36bb07ded48e503f8efdb", "a5f65110a287ee246c5e33ab4d2398d876887af94a49f1c8ff1995eb79daefa6", "4a39c720fda9374e2f093e964cbee6cf6bd06eaba225fd2edfaaa447854324fb", "9cc98bddd599e8c8f7c264fc6ab2d51274403c318c567cf8e6ae69041f176253", "a2f960767081be63f25d578fd4f95ac8290e47d3cbff91812cacbb1e3c9c75d5", "5e05b0e62f5aa80d37445c11eb188405ef0b681c6ee9bc9c62df0a93f4fb6606", "1c95a5d8cd46af99988d907adb6102ec591734ff792d8611736f63159d124b31", "82e853d2d345f6c9210b7e5cf5dad29e70b4a75f22fb537716690b13f0515e35", "8f0308be9017443e90382e59f042d5db584ef08beb83a56a26e1c38452e63467", "a53f091034dfed072d2b6847059aa6b70221d4ab1c122b9bf5a9f31630531dd8", "12e252317b1c62082c03348b4216230b6aee51e2bafd6d56ba15d3c55783fd67", "b25ae3b59244c8083ac8cf109cfe41356c2943d9961bc4da66496a48e49e4646", "c6868d167d5aa8ba753c52df0b7e5356ffb7ddb645220f86c2ad5e4d71e9fdc2"]; errors=[]; historical finalize menu=[]
22. `4e2e353c60d0a31c8663e407380297b3e26c867c8276fb17618e6ed1d74afc15`: ["dbf920c2002014191542dd3afce5f5af2b802ea7d27d7158a9dd119675983ca1", "b88cb4b0b4143243d8d28bb0e5a620d28e19c3caa8dbe420d933c3750481373f", "78ce2eaef597e9fb2d74cae68e5d7422ea6839c4d4bcce7151eba4e49424ba29", "3bd09f97af9451691bf65c4c54c48278575dd276cc2b50383e70ecb9f618505e", "910101b6abca695fe29cac0eb1dbf38eef64eb96c3b372c3c8eb6a31e2483a1c", "4c1a6669de1093503bd8ad2ceab8fc8927754e1943de9f07dd0776a300e609af"]; errors=[]; historical finalize menu=[]
23. `a913a889d6906fd07e86387d5aa6eff8d9ce451424f8ddf9e3babc2443f8b52a`: ["75a968a85b230e4d159cfeabebcf3577c5bf8f97c0f7078ee881c57a9aa97b05", "532a2be97733ec8a6d627099e9c4e2ecfaeca9f3768a5f61db5402bd6ecd7c78", "646cf03ec55c4b1c24a55ba430774533df05b807fed4c383d701360348f2087f", "268070c6139e94efbdbec1fe1b749c3e44ba2111b4152659ee08b0152149a272", "cc25fc45930595002002db5c38af5f265eb514c54f3574571ac5c44a701f8880", "a2118e24ec5a016885f13428c96491e58d532bfa9747c5abb23cdc6a52d78383"]; errors=[]; historical finalize menu=[]
24. `e041e3edebe63ac4f57e5d4caf3e5394257bd66075e014b0e6b69b5d9bc6627f`: ["3ccb71446c60407baef4719df31a4d4eca26e20899308999990571d88530ef47", "af5530089c0f6226a869f51d1808ae4365baa9281fe71576ab39c57a58e8f8fa", "d2198b37af138b862ab71a8ab297a7416e94756afe18b5e772667fa45b313f7d", "1d15db03315dc307ce5534293c8841d8e3c2280e89087f25b99b2fa17d0526ba"]; errors=[]; historical finalize menu=[]
25. `af141c88c6cc5661cbdd4701ae586e937b73f2c5b96b533330817a0e64c54059`: ["5a72cc773831768de486309afe3165134e92ac7f13968a70a7f024950071ac08", "8fadbdfcf6a8a85842abf2064aea6b37c556b5baf42430381c8a11e547685992", "78ec1bd22142dc52bd280348493e0951e4ae43ca8b5aa42198f3388c62e2efca", "75f738155795220ef7ad673a5fd666060d214eccc6905b5756a8b531ef4efb9f", "d1823962b6b08dd4b40e0a7a136334f92b00396e549db088e9c725809c53333c", "775ba7127c4c3b9027b473564378ddfed88883cfa3058c67c5e8c8444886f578"]; errors=[]; historical finalize menu=[]
26. `7f83ce0d458b6738e7db1dc30c3d62611298e7be512c7dac5ea59739413ef25e`: ["be8ab3f34c37e3ab06fb4242ea6d1339b302f664888ae39568f5f56dc5f6a1cb", "ea5f66495b737e8ce2c736efd518ce304834e1411a11b504aa67371367e760ac", "b06db89e3f5d3112937b6209c246c10ed8cfe18071d0a3c6eefcbc434b5e2c5e", "f37e8a113f5e9044fa47a3a7d8a1a720cfe5825291e556ee412c34cb3100169f", "31163260b66ce7cfafefdb0dbd1561a88b71fed5126849929b56b4cc388aca18", "a661ab85d97621788cd71aeb456e7c99c9660b6c882c623978a352f3cefe96f4"]; errors=[]; historical finalize menu=[]
27. `75f5df75e62168dfdc3c5c0475d52cbf33afe2887e1b3e2dd28e6a5b71b17358`: ["0580325a461b95346d4803f4bead9fc56d42ef736329307a3dc295d22799d5f6", "72af655982469f488f40982c332397467cf7a76a2e36394d5bbafd4da34f8a0a", "fc03bc59681f7324024af6ce7a394479b28a42c0ddc53570cba7efb4ce5ac637", "cb6d97c59fca6154987b025d90132be6fc88076ec88b7c229fd6679b473ba661", "bdccd134af7104b0b48b67e9cf96f2b5dd6dc3405f0bc1c7f758ecbd6a2e8b2c", "e5c58fc12580a366717678480c4bf37835781f879ac98fc6ce6a9a5e3310a7a3", "7e06b414714182e68824be1a232c1ce448232bcdbc34fd39a7ad98741e287b9d", "ff29d3979ab6caf4e7eeda29a0fc4e7d109693b2e0c36bb07ded48e503f8efdb", "a5f65110a287ee246c5e33ab4d2398d876887af94a49f1c8ff1995eb79daefa6", "4a39c720fda9374e2f093e964cbee6cf6bd06eaba225fd2edfaaa447854324fb", "9cc98bddd599e8c8f7c264fc6ab2d51274403c318c567cf8e6ae69041f176253", "a2f960767081be63f25d578fd4f95ac8290e47d3cbff91812cacbb1e3c9c75d5", "5e05b0e62f5aa80d37445c11eb188405ef0b681c6ee9bc9c62df0a93f4fb6606", "1c95a5d8cd46af99988d907adb6102ec591734ff792d8611736f63159d124b31", "82e853d2d345f6c9210b7e5cf5dad29e70b4a75f22fb537716690b13f0515e35", "8f0308be9017443e90382e59f042d5db584ef08beb83a56a26e1c38452e63467", "a53f091034dfed072d2b6847059aa6b70221d4ab1c122b9bf5a9f31630531dd8", "12e252317b1c62082c03348b4216230b6aee51e2bafd6d56ba15d3c55783fd67", "b25ae3b59244c8083ac8cf109cfe41356c2943d9961bc4da66496a48e49e4646", "c6868d167d5aa8ba753c52df0b7e5356ffb7ddb645220f86c2ad5e4d71e9fdc2"]; errors=[]; historical finalize menu=[]
28. `3ecde541f3d6812528e4325ec35ddf42ab8a8dd076559ae809bd112344e309df`: ["1b0348f6b34adc83fd017e2bf014563495fe9a035cc44d3f7f2f531710963543", "c75e620377ac6d79b2110a9f7bc38c929ef7b13631bab7b67a6ff1e9f13acd7a", "63d9e21a15ba83c9f01601b69755814e8132b27e242c5bbc80eeb5c5a609bee4", "166aac3f74d777f86982d3b6641e9588fc5246da23381e2b1c89d30f51725a93", "9e305808b2bc24d9a09843205b53584b88be6961f795af4493a291bf77956282", "634a592aa6544bf12b2d2785d53dbe57f160e801be86407e897cdcd19c3a5271"]; errors=[]; historical finalize menu=[]
29. `1486b592335f147d7a50ec30c1e8d844c86bdbfe17232966e73825ab42712a05`: ["332607dd4e2de2aa4846cf7b34be1359fcb141b9dff4bfcb157319a26d82c08c", "15c6ba55d1bfddf8de9d3351b9b31a3503db06b2333eb61041c5d5531df57d7f", "fc03bc59681f7324024af6ce7a394479b28a42c0ddc53570cba7efb4ce5ac637", "cb6d97c59fca6154987b025d90132be6fc88076ec88b7c229fd6679b473ba661", "bdccd134af7104b0b48b67e9cf96f2b5dd6dc3405f0bc1c7f758ecbd6a2e8b2c", "e5c58fc12580a366717678480c4bf37835781f879ac98fc6ce6a9a5e3310a7a3", "7e06b414714182e68824be1a232c1ce448232bcdbc34fd39a7ad98741e287b9d", "ff29d3979ab6caf4e7eeda29a0fc4e7d109693b2e0c36bb07ded48e503f8efdb", "a5f65110a287ee246c5e33ab4d2398d876887af94a49f1c8ff1995eb79daefa6", "4a39c720fda9374e2f093e964cbee6cf6bd06eaba225fd2edfaaa447854324fb", "9cc98bddd599e8c8f7c264fc6ab2d51274403c318c567cf8e6ae69041f176253", "a2f960767081be63f25d578fd4f95ac8290e47d3cbff91812cacbb1e3c9c75d5", "5e05b0e62f5aa80d37445c11eb188405ef0b681c6ee9bc9c62df0a93f4fb6606", "1c95a5d8cd46af99988d907adb6102ec591734ff792d8611736f63159d124b31", "82e853d2d345f6c9210b7e5cf5dad29e70b4a75f22fb537716690b13f0515e35", "8f0308be9017443e90382e59f042d5db584ef08beb83a56a26e1c38452e63467", "a53f091034dfed072d2b6847059aa6b70221d4ab1c122b9bf5a9f31630531dd8", "12e252317b1c62082c03348b4216230b6aee51e2bafd6d56ba15d3c55783fd67", "b25ae3b59244c8083ac8cf109cfe41356c2943d9961bc4da66496a48e49e4646", "c6868d167d5aa8ba753c52df0b7e5356ffb7ddb645220f86c2ad5e4d71e9fdc2"]; errors=[]; historical finalize menu=[]
30. `659d808af2e63e85c753695186db806f0ffb0b4cfa75b6a134403a4e9881ac3e`: ["f38e11e246300af75dbfd940f4b08da0dcf73277355c263474d2c9fc8b1c3140", "10f097ceb04ef28f5b30651595acac4c04b396ab15de662cb29e96e588249446", "2f71f75f7cd40b5bd0145372957e352e5291bafa8471eb6348637aab2ae63f58", "7a0e77dd6dde785b8a7b3ed7b6f2035476a8ac1ed781bbb0649167b5be4dfa4f"]; errors=[]; historical finalize menu=[]
31. `29be8b73902ab65af6d754b18c215e273b7e6c7e4ceb0d6c2e5f0b2533fa1740`: ["332607dd4e2de2aa4846cf7b34be1359fcb141b9dff4bfcb157319a26d82c08c", "77cd7e66139895b0b2be2c1bd0d1cf407c317d20e8ecedb53354c5dc3b98c7ce", "fc03bc59681f7324024af6ce7a394479b28a42c0ddc53570cba7efb4ce5ac637", "cb6d97c59fca6154987b025d90132be6fc88076ec88b7c229fd6679b473ba661", "bdccd134af7104b0b48b67e9cf96f2b5dd6dc3405f0bc1c7f758ecbd6a2e8b2c", "e5c58fc12580a366717678480c4bf37835781f879ac98fc6ce6a9a5e3310a7a3", "7e06b414714182e68824be1a232c1ce448232bcdbc34fd39a7ad98741e287b9d", "ff29d3979ab6caf4e7eeda29a0fc4e7d109693b2e0c36bb07ded48e503f8efdb", "a5f65110a287ee246c5e33ab4d2398d876887af94a49f1c8ff1995eb79daefa6", "4a39c720fda9374e2f093e964cbee6cf6bd06eaba225fd2edfaaa447854324fb", "9cc98bddd599e8c8f7c264fc6ab2d51274403c318c567cf8e6ae69041f176253", "a2f960767081be63f25d578fd4f95ac8290e47d3cbff91812cacbb1e3c9c75d5", "5e05b0e62f5aa80d37445c11eb188405ef0b681c6ee9bc9c62df0a93f4fb6606", "1c95a5d8cd46af99988d907adb6102ec591734ff792d8611736f63159d124b31", "82e853d2d345f6c9210b7e5cf5dad29e70b4a75f22fb537716690b13f0515e35", "8f0308be9017443e90382e59f042d5db584ef08beb83a56a26e1c38452e63467", "a53f091034dfed072d2b6847059aa6b70221d4ab1c122b9bf5a9f31630531dd8", "12e252317b1c62082c03348b4216230b6aee51e2bafd6d56ba15d3c55783fd67", "b25ae3b59244c8083ac8cf109cfe41356c2943d9961bc4da66496a48e49e4646", "c6868d167d5aa8ba753c52df0b7e5356ffb7ddb645220f86c2ad5e4d71e9fdc2"]; errors=[]; historical finalize menu=[]
32. `a4e7a9dc570a44de80cbcd939ed15617caea9df508bf5dce22bde528b5e2c0d1`: ["fc102c24482983acef16dd57a680fee41a435f6c7afd773b6c5b3227cce433a9", "92d403beac8acf28ebc4b6bda7980c5901f7a56a587732e27341918768ed3e12", "1e844dc961e57069939074e5635023a107bac15945e9073a91cd790e4a4eb58a", "b73e2d6a42a8a643ae2635b2ad77a0d6591954322050d27d393a6fa0ef334ef6", "835a9a3189598dd991d427d43fdb48a0668589751d5ca243098a94c51a0d4612", "da340b3fd9b603087f4f95c82dab2017e7cdd8539744565b7b51a3de5658a63d", "166023fe74b8777583d6ea695b2278712a4788c66babd4539ff1c0c5a9719435"]; errors=[]; historical finalize menu=[]
33. `5df660edef2d7b08833ce766f887870667e7a2a57b0ff53dced6223d678dde3f`: ["016ae6519fa258ebecca9af99659eec0aa5610a9a6286dec2d730f2220c37764", "7a630eacbffee5dc08262e27b317ae3eaeaec7a46a2b36f08f09968a4f04a443", "f31cd4bcd3b0490a52e905f7427890f6f51ea003f3fcd91efd4d9c8e367c5c17", "d1d0c00c4e30ba0254f5b9a5765a0217042ca98a0f3e18177808151839ec6d11", "1e5ca2dba71ca3dd2580e7b2af11750f985b6a0ebbe74ed8cb9d5a9e9fc91fe3", "e2c31633e0865c098b338c3d1d0e23f6cdb67b6cefa8f36e40819362b8ca7036"]; errors=[]; historical finalize menu=[]
34. `4022b1b65fa746aeeda2152b130af3628ba11abcedbc5d259d9ed240c35737f4`: ["430f84b89676f4b4eeaeeda45d230fd6dbc505665527a6535223fcf1abc6b02b", "435c39bb290e0b70a7254b0a4fc288849af04ed5339e1823b57599ec3785ba8c", "fcf57e86059c0c711e3741861c1569557657d6f93fea6d4c346be0c35df0ef39"]; errors=[]; historical finalize menu=[]
35. `c469da7fc0dd80900b2b2c8cebc3af854e6efeea273b7e43484df4b7670485bd`: ["14fd43687f88e221783a110c9787967a50fb1c002a145ed9c7790bd51e2b6b98", "96515d3749c97728c688d8baddb8c2dc252c6632f18f1aab2cc512460a0d161a", "a633b346db4596343bbd82ac9fee0b04897202f032932434655c68f986905e4b"]; errors=[]; historical finalize menu=[]
36. `ed74b39fccbc53ff4840d4672d658ad28df5f5fa9306de3e9717fa43ab23ac7c`: ["016ae6519fa258ebecca9af99659eec0aa5610a9a6286dec2d730f2220c37764", "7a630eacbffee5dc08262e27b317ae3eaeaec7a46a2b36f08f09968a4f04a443", "bf75eead40d863c11a689e6b700d712629ad4be25418118047c3d88f0778ec58", "698b1fa3c047d601e207e16479599641d691340f64e6dd5522495f5916a7e11a", "1e5ca2dba71ca3dd2580e7b2af11750f985b6a0ebbe74ed8cb9d5a9e9fc91fe3", "e2c31633e0865c098b338c3d1d0e23f6cdb67b6cefa8f36e40819362b8ca7036"]; errors=[]; historical finalize menu=[]
37. `f79e9e85213638d07501f1dff24e8b81156d64cf98feb4b638ec876deb06cc3d`: ["3ce021fe985ce1948d34f2d20c25d48648ecb3e48d62107d727bf05cbc091217", "f83ef77c11572259e65b16ff763f5b205b2d42662e518525f4bb72078420dd3b", "1ab305a7f0201d2a32d587194e3c4f52fc2609bda4bb6e44e23fe6a9a10cbbc8", "e798498cef2bf4d8ac6abd50bf05aa769a87f750cc8b579907e7a10c47181ef9", "42137c1b6b2104dce2f1a8f10a90119b1da98eaa758a309075ba2dc7629d6282", "93a1582f7dba21d3a6de59be3769ae1ee4aa5ff863ee6e2e8003c8f21899dd10"]; errors=[]; historical finalize menu=[]
38. `10e82178d64f92e68745eebc1076a4b6026868864a62607d99f81bccd997f28a`: ["cfe49abb99910a8f8fdc4c84848eb60b7c732a12e63fbcce60859f58f94de621", "6b852de905399d7fe99e35fb30601dee3f347c6a65f91f2e80ed3594a987c574", "f0688bdd2c2f1ae59111311b626be9428a0affccbe232b69803fb8364fd78210", "7e730c617bc2efe5f652dfaa5a2bdf9073f83261c30bd0a1dc2a185881ad557b", "83f9403487e0af185624456b05d743d7a2b6e6fd37d607d4f12a7fc92964e751", "fb976bee2218e1d27e2fc90453f70e37626ae98360973a27bf1b8468b3a963bb"]; errors=[]; historical finalize menu=[]
39. `4370bb3cfb013dde10cd4eb6c81fce232e2cbbd6cc686595d71d9d72d6a5e4ca`: ["19efe8b10ed5bf5cbd4174086699645efb53c7a929b70bd6a4ecba4a26390aed", "4e72e4a7fbce6c1ef5f8b54381bba3e926c6c3cc8c0fc9ff66a48e0da9e6c4f6", "84cce088dc6fef82d6b95c94d9bd68fb880c4b1b8b50e78c90589d9810825085", "d33704deeb6566d4f0313d04ca003f388e83524983ec484a50a7f6cf78d9c421", "b8cad721f2c962dffbf703656ebdddc69f716b8e8ae16ac38090cbab72c288a3", "f68fb3c5335e2efdb222c05eaaf235424962d1af4fe9f277b94fcf6666537be6", "d4ca39a6ba6707eccfde35863d25c58c0f6562a5c56eec59e989f780029bb67c"]; errors=[]; historical finalize menu=[]
40. `9ce0168502cf584942774659546c4a1585ad1dbbf92e9ca2257fea0dc456267a`: ["aa1fc4204f4e7c2b08b5fc3528c7eb6208fa7740f82f682cbbd7d21a7c991585", "b19f327239e77e735e75a05dcb54388909f50861be855675a2f2ac90e7818bec", "868321c19b858b19c7f43f7837d117259e27fa71d8d2903d40240dd4065c391e", "c7f26cad462c33e3ee258e16e51a9464a7f3d0be863460346449b570abef40a6", "a387e40892c39627e4a94f9969ae08430ce541fea3a80865bbae61a436ed87d4", "5d556903ccbd764af11ce241e0123fd474d57446c0a9cf1e5810c1bf1f40a76a"]; errors=[]; historical finalize menu=[]
41. `32dfad46a34ba121705096b8f7aed246907a1d3cf81b341108ccb183044686e1`: ["f7c14005bdc4abed6423cec8a2af98cbcc89bfccb778fd6cbd659c1312f320c9", "8e418c8dbb0980ded131e5afd5c10eb44401a96382c64da5bea4154af687db11", "f015e497969672bfa0779ce9a2c36928e1dfa40829cbc729f27b26b52a7db5d1", "705373ba618af045e75b77783ab5086c887ff2b58b11e1e036b4f24fef92089e", "32d3383037beb864587c2466f4305833a32632e904e52f1ea6139b10ba5e8fe6", "5f0eb57e75fe159895b51de85d88870ee043a47565ad0f13bbd93d9fec7fc863"]; errors=[]; historical finalize menu=[]
42. `865c5259d6cf8ebeea882cf4cce2b351d7ae33a750cdcc18323d81f3c876f4b6`: ["adb0fec423862328a21fd4cb31810f35c1a8776f2a70a7402101efb353de554f", "ad3f5a21525ab5426c0eba633a108bc05baee557b69ad287225f2c6a37e6aa63", "3abdba5698c8c3cad84a859a9122ec71b5bb8b2f164230f172a5363366c1d512", "069982bfdba32b5ab5c5bb1b5ff49956c9f52711ece5f11cc605b5b91a58842e"]; errors=[]; historical finalize menu=[]
43. `d6c0687c860be9234032fd2d5b735fd5789f5e53a60e78336d5147e7d62b4ad1`: ["ae52e4391a70495f83c9e468c5fbd5ecbbd608009073e15af3cd3aa95c3cbd71", "46bb60a3a6f2437461efb94b76315dc3182390eaac7951c561ccfaec60fed519", "add13a0d74586b616a6ec39fe33022ce32af7b4477de83b5965eb4744e913550"]; errors=[]; historical finalize menu=[]
44. `cb8969eadcc5ff7242ca82e7c69bea87716eb4b098ceb0823435bff163a7f397`: ["bfa94ea28801d349aa303876ebd49a4c4b555f7c4d81e1302ed4baa9ba61c610", "28db66a0b248dba6bb42b1c07df32f939a2a29d79b344d82dd3aa6c50ef969f8", "394743f784cebe0d145351919770f3670e70b1ebbdc95f31440bcad89eed227a", "48733645270fbe9532aa82c69818981b02400d1b1f14f519d1758ddf34ef8468", "69fa392a6364f7602e8967a8ff8f513d9696e96adef280c086b6b9219fa527cd", "5802e5717b725d26c9f5e0cd551f4d14a252dbba95291e6d463ee592a7a02322"]; errors=[]; historical finalize menu=[]
45. `fa1eac86bbbfd9b2d8cce0dc0cb57206b47cc6694bc7c671a708e14f36fdde36`: ["2e987753933a3c95ae52d26d834378f92f6115b7b48b16c84a280623b2c1ff40", "d153e9e04ac4d81d99d3098a0b3e239b2633376f1b66c117541774c3b7b9a33c"]; errors=[]; historical finalize menu=[]
46. `3a9998c166436ea68159ba389aebb5dd454145cb3b9aa6c2205993ba39da3356`: ["8aaf50a49a658a00de65c688d26610952af866aed7c7da8362d2ec7bbb19ed9d", "6a09e15cfa31fb60aa3dd5b7ad1849056e0c6a7ebdc56bfada6f0fc54c712bfd", "5483a8b762d8bc96e6e815b6bf7cececfa2f4e0f2cc55d5e21b394dfcba16428", "40b0e43aed80111847dfc04e94dc0b8c835f9b18e7ca312a67e4a5d70ef3cf87"]; errors=[]; historical finalize menu=[]
47. `04e5676c5088074578f47377dd5b86922c65ec58b7047057c8a5dbf5f550fc85`: ["9270c3b863badb45613adc1394ecfe765c5e7b2fa5fd3baa44fa29a5951c306a", "5efbe9e52e897db3082b4d5df4da9791d69bd039cd48833c87e8d5f5e9b63379", "a4bf3d16eeb794954c8780894915969ed83b968248ac381642a72b5ac5724942", "25e8735544f8fa30c4ce9b8ba42b40d91694bf66fa74c6741bb3fe46209a2996"]; errors=[]; historical finalize menu=[]
48. `2f3ae9f3943f4835e46df009a1f320303c46733e7629d197ed431f6e49f283dd`: ["9270c3b863badb45613adc1394ecfe765c5e7b2fa5fd3baa44fa29a5951c306a", "31fa0fe8b6234765c733cdec00979c0d5ee46d9020641d2cf8b95a84a210f807", "a4bf3d16eeb794954c8780894915969ed83b968248ac381642a72b5ac5724942", "25e8735544f8fa30c4ce9b8ba42b40d91694bf66fa74c6741bb3fe46209a2996"]; errors=[]; historical finalize menu=[]
49. `4434b84737bdf25c1c9d9f88053ccd6b09b56fa3376ef244a1814f96f90536d4`: ["9270c3b863badb45613adc1394ecfe765c5e7b2fa5fd3baa44fa29a5951c306a", "e301a6d0b419b1a4ba109f07ec8317f3a2f1d65be188fe40808f29f2a3cccbe8", "a4bf3d16eeb794954c8780894915969ed83b968248ac381642a72b5ac5724942", "25e8735544f8fa30c4ce9b8ba42b40d91694bf66fa74c6741bb3fe46209a2996"]; errors=[]; historical finalize menu=[]
50. `6ead8c18cdd351b75fb3dfac2f80b8eaa114657dd7c53bf234cc764b97889151`: ["f38e11e246300af75dbfd940f4b08da0dcf73277355c263474d2c9fc8b1c3140", "2f71f75f7cd40b5bd0145372957e352e5291bafa8471eb6348637aab2ae63f58", "6b75cb0ffb20030cca4f36362815d74d0f54040774cfcfec73793ee40ecaedb0", "7a0e77dd6dde785b8a7b3ed7b6f2035476a8ac1ed781bbb0649167b5be4dfa4f"]; errors=[]; historical finalize menu=[]
51. `0cd8fbd955975f894d447a9ff28f1bd60482a9db13cfffda770a24e978024203`: ["509ef44be924f02b1d5cafb8ed2da1206f5f6c0b83e809681f9836cf11b5a08b", "d43a416da477d10030a18128f036f8af5c770954260f618a9f75f05c367831a0", "b3d5165c32c39d609cb09a3641d897316bfc44ce3b3e961fe2d192e504ebeb9d", "176b3d21c0924d1fdab43608b0168f271908620e6e5604850c80b56897c052d9", "7f54148f2b07a31f9f2c319524a1817f2c63af6cf92092f60d54a5ef2292eb6a", "113b91ee22043ab1cfc1bbf98ae6e8a3d76ddea30247a924736b6e663fdb685c", "cc51cbba3cbff22e0136b3d353a48793fd5281951907f6431bf35bfe0420dd35", "060d169c07ee9f6d26bad5c2ad74c41ab36a72e6eccca237810ff19479d6e39d", "7dff0871eb034a6d80ae2e7e3092cda484fe2d17cda0a5d235c661721067e019", "f519cb425b4ec370f2eff6e870833787aa28362c8dfeae92055b5184820b14ad"]; errors=[]; historical finalize menu=[]
52. `298099cdd26eba81f8295625d174f7327b41254bf410268a0443aab663b522a6`: ["ff63abe1b10450ba2ef3045a0b7fc5203fc1ea304dc7d79ff4c866396d50ea2e", "b8c3b433d8ae3fc9cf6c32580544ca189b882c491f1f09cfed8d7fb45c59ed8e", "65e97478705372535e5f0cd3eab1e9bced0230b0febe1024bb180e87b085bcd0", "a31f7d7a7f739415ac6c3cc282f5ad636de9431a02e986181cf8dbc37afe7516"]; errors=[]; historical finalize menu=[]
53. `7fa40c32e7719f15ea5b3eda662c0c452b7571be053b56a942bd79d56c987372`: ["33e023c0636efbf7c6bcf160f2060dadf298cfb9f790f78def4f80bd2ec18686", "15294ca55bdbc9617e4d4e21712df5132dbbebe7e088b8d2a2e9b756fb4d1a47", "bf035f84204d642b50183e2c9289cbd89e961bca4dc3ebd37752e02766a9d05f", "ea2c56f98dd5dff4af953409d72688fb60d71816b37b5096c23f4c5a58a41aea"]; errors=[]; historical finalize menu=[]
54. `4cc3414812a910ce5c38f96228b220f26e13b9b81c0d0d0c0aafd245cd0570ec`: ["604e79e9a9851f11213a111e73687f478344d8370828487524348f59edb08437", "d7eb08ab7f4ecc656b8066537956e5ec7b2a3090a9b23d1d58ad2a5b61b7fc12", "6ec3ca8fd3af59f2b83c8a32d501a42caa15c0cdab58b20cef68504aaec1f714", "a75662460e92aec87a531255bf943f86911727bf85ab467a441204afa3f5e182", "29d7d4085dc80d7b00e6bc7d78882e8923d7d950be2b4e0c25cd5d5517466046", "5965ac19c70bc61c23a54f6d080395ed782ef37c41ed7d173ac6f325f21b32b0"]; errors=[]; historical finalize menu=[]
55. `9bde2b58fb357ef60718e1719a4642269f01e896cb5535b2f69d414bbaed274d`: ["604e79e9a9851f11213a111e73687f478344d8370828487524348f59edb08437", "d7eb08ab7f4ecc656b8066537956e5ec7b2a3090a9b23d1d58ad2a5b61b7fc12", "6ec3ca8fd3af59f2b83c8a32d501a42caa15c0cdab58b20cef68504aaec1f714", "ba04fbfbfe17d0d6fcad7a81de9a9358074df6f635b5a0b5a4ec2f98c04cbbcd", "29d7d4085dc80d7b00e6bc7d78882e8923d7d950be2b4e0c25cd5d5517466046", "5965ac19c70bc61c23a54f6d080395ed782ef37c41ed7d173ac6f325f21b32b0"]; errors=[]; historical finalize menu=[]
56. `fe7b9a775755685bb3c0bba6be508f8ce3620be84c928f05b6c223499e8e4461`: ["604e79e9a9851f11213a111e73687f478344d8370828487524348f59edb08437", "d7eb08ab7f4ecc656b8066537956e5ec7b2a3090a9b23d1d58ad2a5b61b7fc12", "888b5d8af6969be1eb442404919c736c4960f07d00ff192881d5260124e8e790", "6ec3ca8fd3af59f2b83c8a32d501a42caa15c0cdab58b20cef68504aaec1f714", "29d7d4085dc80d7b00e6bc7d78882e8923d7d950be2b4e0c25cd5d5517466046", "5965ac19c70bc61c23a54f6d080395ed782ef37c41ed7d173ac6f325f21b32b0"]; errors=[]; historical finalize menu=[]
57. `e48e50823c9f42e697278cc4a92ca7697181b79643882f06e91068ac28d724d9`: ["604e79e9a9851f11213a111e73687f478344d8370828487524348f59edb08437", "d7eb08ab7f4ecc656b8066537956e5ec7b2a3090a9b23d1d58ad2a5b61b7fc12", "6ec3ca8fd3af59f2b83c8a32d501a42caa15c0cdab58b20cef68504aaec1f714", "303088fba1b0ec8eb02f61424d94b3503672684a17f7c9645ae62847a9ffb132", "29d7d4085dc80d7b00e6bc7d78882e8923d7d950be2b4e0c25cd5d5517466046", "5965ac19c70bc61c23a54f6d080395ed782ef37c41ed7d173ac6f325f21b32b0"]; errors=[]; historical finalize menu=[]
58. `0470713a84110c6c9f6414d53666f0cf32bae504a063a28fdcc28f1bfb7ff943`: ["604e79e9a9851f11213a111e73687f478344d8370828487524348f59edb08437", "d7eb08ab7f4ecc656b8066537956e5ec7b2a3090a9b23d1d58ad2a5b61b7fc12", "6ec3ca8fd3af59f2b83c8a32d501a42caa15c0cdab58b20cef68504aaec1f714", "3850feb20a99459d3e5c292676ce58b570f891b7b550c48cd381343c88b9f92c", "29d7d4085dc80d7b00e6bc7d78882e8923d7d950be2b4e0c25cd5d5517466046", "5965ac19c70bc61c23a54f6d080395ed782ef37c41ed7d173ac6f325f21b32b0"]; errors=[]; historical finalize menu=[]
59. `29e5f9ec808cd129280d17ca294183088b54d40df42deda4579c38b22f255ae0`: ["ca7224a64162a6ccff096fed1af581e6b6d66aac6ab64258b881614cff7fde9b", "9ed14f58ccb16cfb44a8aecfc0f83d5d821c75d63eb0ea2f1f12bd41b8f8c8e5", "916a4c52bca247d5c1a0fe0108cdecbfc82bdfb9ffc1cbebe72e075eff91c356", "9696a99559fa34b722390e4ca5185d76a3a9aa5a62c2721ac7024d197e7492e4"]; errors=[]; historical finalize menu=[]
60. `7c731ffb71a31d4cf2ed78f1cbbc2703b23a1268fdac679a713fbef3be4074f4`: ["e9dd2a1bbf0951caa4e812132a8221e7dcc9d28c28bdd39fd098ab11a708b5ca", "c56663c566453ad59e43f9d8e0f66b11a021ebe4a5d9036fa0a90d59c494698e", "c4ae309e47e04e9f90ad9d94cfb19fdd72ac8d0f2f82b6071344ded25f2ff060", "8c7636056171dd3097293ebe440d4bef44c688b4ca79c4d130122b7c422fae33"]; errors=[]; historical finalize menu=[]
61. `19ae38b5d3a7904e83e111bee447f23d0403fca30dcb7a4ad91afe53d550d1c4`: ["e9dd2a1bbf0951caa4e812132a8221e7dcc9d28c28bdd39fd098ab11a708b5ca", "c56663c566453ad59e43f9d8e0f66b11a021ebe4a5d9036fa0a90d59c494698e", "e3dc2725f6ddd78706ce3dceda362fda84a184c536ec942baa1b11f397fe1abb", "8c7636056171dd3097293ebe440d4bef44c688b4ca79c4d130122b7c422fae33"]; errors=[]; historical finalize menu=[]
62. `e82b093b963046499414db7329984f1afd39a6fab6b0242731509bd0e9bc95d6`: ["8b5c3b190d3f7e39932a46e0b260ebdb704b4e715df567a0c456b51fc18f6b11", "4358e6e681ff6d9eb5ae9b8cc6b2b8df72296b3b214182242629f68dae2ff36c", "2a301209f21a83ff3d98ff0dec2284cb81ae47f6949875fb62c885b6a85827f4", "44dd53786159d912a1e9e67e78d019cd13098b344c120b6e5421a820da69cd99", "3ecd0e6c1e0ba43298fe6e47ca23f9a7016d990b3655b69dcc3971afec931398", "2e22a7ee216eaca66e0c8bbe864b88aac9f66e204b4ea7ffa150a76d7670f73d"]; errors=[]; historical finalize menu=[]
63. `ba2d929a70683347181464073d55b8b59d2b6e3bcf3ebdf3d5916697a2422daa`: ["0c1573e702f4bdb3a62946694f6cb5a0e0a30617d161e71eeb563c29b621af36", "afa34ffec3ad03e2f3bb5f12a7a9d86efebdb9032e67ad2158a2b8ab7220cfec", "1a10fdcb5efb6550118d71c08961f7ad9fa34fa43b62b043e3a75b1d86b2f527", "d8f77a553fd41a7778a866fc83bacb48b3c94b76bb7f1edc4439d7acbebce1f3"]; errors=[]; historical finalize menu=[]
64. `63b4bb5a36cbde2d262ae8cc1841d520bafb92157da4f2c1863a5262fe6a5256`: ["334029fe01878538d7f1caacca49fc108fc706a1edefe92e970d3ae83b047aed", "755f89a8fedf52ba6fd5c57a05738e922e36f1b685407f34fed7f233014db2c2", "d43a416da477d10030a18128f036f8af5c770954260f618a9f75f05c367831a0", "b3d5165c32c39d609cb09a3641d897316bfc44ce3b3e961fe2d192e504ebeb9d", "176b3d21c0924d1fdab43608b0168f271908620e6e5604850c80b56897c052d9", "7f54148f2b07a31f9f2c319524a1817f2c63af6cf92092f60d54a5ef2292eb6a", "113b91ee22043ab1cfc1bbf98ae6e8a3d76ddea30247a924736b6e663fdb685c", "cc51cbba3cbff22e0136b3d353a48793fd5281951907f6431bf35bfe0420dd35", "060d169c07ee9f6d26bad5c2ad74c41ab36a72e6eccca237810ff19479d6e39d", "7dff0871eb034a6d80ae2e7e3092cda484fe2d17cda0a5d235c661721067e019", "f519cb425b4ec370f2eff6e870833787aa28362c8dfeae92055b5184820b14ad"]; errors=[]; historical finalize menu=[]

## Required historical pairs

[
  {
    "query": "053591.txt",
    "candidate": "030760.txt",
    "category": "C",
    "request": "cb8969eadcc5ff7242ca82e7c69bea87716eb4b098ceb0823435bff163a7f397",
    "key": "95cb299ae04cf5dc6ad4",
    "span": [
      8306,
      11517
    ]
  },
  {
    "query": "053591.txt",
    "candidate": "045501.txt",
    "category": "B",
    "request": "4cc3414812a910ce5c38f96228b220f26e13b9b81c0d0d0c0aafd245cd0570ec",
    "key": "bb9d833fed0a3597fbe4",
    "span": [
      22032,
      22188
    ]
  },
  {
    "query": "053591.txt",
    "candidate": "045501.txt",
    "category": "B",
    "request": "9bde2b58fb357ef60718e1719a4642269f01e896cb5535b2f69d414bbaed274d",
    "key": "3c9ae8e12a96b7ad8afe",
    "span": [
      20157,
      21338
    ]
  },
  {
    "query": "053591.txt",
    "candidate": "045501.txt",
    "category": "B",
    "request": "fe7b9a775755685bb3c0bba6be508f8ce3620be84c928f05b6c223499e8e4461",
    "key": "277dc9ffbc76a84f3ffc",
    "span": [
      4660,
      5156
    ]
  },
  {
    "query": "053591.txt",
    "candidate": "045501.txt",
    "category": "B",
    "request": "e48e50823c9f42e697278cc4a92ca7697181b79643882f06e91068ac28d724d9",
    "key": "4eb1a8497af617991e79",
    "span": [
      21340,
      21699
    ]
  },
  {
    "query": "053591.txt",
    "candidate": "045501.txt",
    "category": "B",
    "request": "0470713a84110c6c9f6414d53666f0cf32bae504a063a28fdcc28f1bfb7ff943",
    "key": "b1c25f2d092102ae6bf0",
    "span": [
      19831,
      20155
    ]
  }
]

An empty pair in this list means no release action for that pair in these 64; it is not proof of citation correctness. Nested citation (030760), shared quotation (086229) and missed retrieval (064454) concerns are outside this lifecycle repair.

## Offline comparison and acceptance limits

Production M1 -> M2a is unchanged: measured menu changes=0, newly unblocked cases=0, runtime token delta=0. Full-current-scope B rows above are a proven coverage/menu mismatch, not realized savings. Among 20 C rows, three combine earlier receipt-confirmed bytes with current bytes to complete the scope; 17 retain missing bytes even after that union. Explicit release is one permitted resolution for remaining gaps, not proven mandatory if more reading could satisfy the scope. Potential request savings=UNKNOWN until a safe fix and replay; actual requests saved=0. No counterfactual verdict was synthesized. No whole-campaign replay or source-state mutation was performed. B candidate count counts distinct query case/candidate case, not semantic target pairs.

Provider/helper calls=0, newly charged input/output tokens=0, provider retry/error/unknown attempts=0, new inference cost=0. Existing historical retry/unknown usage is preserved in source audits; no historical cost is removed or re-estimated. Fixture receipts/tokens are synthetic. Wall/token benefit after a fix is UNKNOWN.

## Reproduce the read-only classification

Run the following with `E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B` after replacing MAIN and HIST paths if needed. It reads history only and prints compact counts; no campaign is prepared.

```python

import csv,json,sqlite3,pathlib,hashlib,collections
MAIN=pathlib.Path('E:/Git/coliee-case-retrieval')
HIST=pathlib.Path('C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval')
def fp(v):
 return hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def gaps(span,ranges):
 at,end=span; missing=[]
 for l,r in sorted(ranges):
  if r<=at or l>=end: continue
  if l>at: missing.append([at,min(l,end)])
  at=max(at,r)
 if at<end: missing.append([at,end])
 return missing
ledger=list(csv.DictReader((MAIN/'pipeline_v2/reviews/cm4_review_token_audit_20261215/REQUEST_LEDGER.csv').open(encoding='utf-8')))
selected=[r for r in ledger if r['arm']=='e1' and r['raw_action']=='release_requested_evidence']
out=[]
for run in dict.fromkeys(r['run_name'] for r in selected):
 label='0001-024310' if '2cases' in run else '0001-053591'
 native=HIST/'cache/cm4-runs'/run/'cases'/label/'work/native'
 session=native/'session';conn=sqlite3.connect(f'file:{session}/events.sqlite3?mode=ro',uri=True)
 events=[json.loads(s) for _,s in conn.execute('select seq,record from events order by seq')];conn.close()
 admissions={e['request_id']:e for e in events if e['kind']=='request_admitted'}
 receipts={e['request_id']:e for e in events if e['kind'] in ('request_result','request_reconciled')}
 started={e['request_id']:e for e in events if e['kind']=='action_started'}
 results={e['action_id']:e for e in events if e['kind']=='action_result'}
 coverage=collections.defaultdict(list); prior={}
 for e in events:
  rid=e.get('request_id')
  if e['kind']=='request_admitted': prior[rid]={k:list(v) for k,v in coverage.items()}
  if e['kind'] in ('request_result','request_reconciled') and e.get('received_response') is True:
   adm=admissions[rid]
   for ex in adm['excerpts']:
    if ex['ref'] in adm['current_payload_source_refs']: coverage[(ex['case_id'],ex['source_hash'])].append(ex['span_bytes'])
 for r in [r for r in selected if r['run_name']==run]:
  adm=admissions[r['request_id']];manifest=json.loads((session/adm['cm_manifest_path']).read_bytes());receipt=receipts[r['request_id']]
  packet=manifest['context']['passage_session']['review_evidence']
  key=receipt['action']['args']['request_key']
  req=next(q for q in packet['read_requests'] if q['request_key']==key)
  attempt=json.loads((native/'openrouter_requests'/r['attempt_dir']/'attempt.json').read_bytes())
  content=attempt['body']['messages'][0]['content']
  wire=json.loads(content.split('\n\nM4 payload (JSON):\n',1)[1])
  body=json.loads(adm['payload'])
  aliases=manifest['wire_aliases']; canonical={ex['ref']:ex for ex in manifest['excerpts']}
  errors=[]
  if wire!=body: errors.append('attempt differs from admission')
  if manifest['request_id']!=r['request_id']: errors.append('request mismatch')
  if hashlib.sha256(adm['payload'].encode()).hexdigest()!=manifest['payload_sha256']: errors.append('payload digest')
  if fp(manifest)!=adm['cm_manifest_sha256']: errors.append('manifest digest')
  if fp(adm['excerpts'])!=manifest['excerpts_sha256']: errors.append('excerpts digest')
  visible=[];other=[];proof=[]
  for ex in wire.get('excerpts',[]):
   ref=aliases.get(ex['ref'],ex['ref']);can=canonical.get(ref)
   if not can or any(ex.get(k)!=can.get(k) for k in ('case_id','span_bytes','text')): errors.append('wire/canonical mismatch');continue
   if len(can['text'].encode())!=can['span_bytes'][1]-can['span_bytes'][0] or hashlib.sha256(can['text'].encode()).hexdigest()!=can['text_sha256']: errors.append('text bytes/hash');continue
   if can['case_id']==req['case_id'] and can['source_hash']==req['source_hash']:
    visible.append(can['span_bytes']);proof.append(ref)
   elif ex.get('case_id')==req['case_id']: other.append(can['span_bytes'])
  pending_wire=next((q for q in wire['m6'].get('requested_evidence',[]) if aliases.get(q['request_key'],q['request_key'])==key),None)
  if not pending_wire or any(pending_wire.get(k)!=req[k] for k in ('case_id','requested_span','role','status')): errors.append('scope/role mismatch')
  previous=prior[r['request_id']].get((req['case_id'],req['source_hash']),[])
  relevant=[]
  for a,b in sorted(previous):
   a,b=max(a,req['requested_span'][0]),min(b,req['requested_span'][1])
   if a>=b:continue
   if relevant and a<=relevant[-1][1]: relevant[-1][1]=max(relevant[-1][1],b)
   else:relevant.append([a,b])
  previous=relevant
  post=results[started[r['request_id']]['action_id']]
  after=next((q['status'] for q in post.get('cm_context',{}).get('passage_session',{}).get('review_evidence',{}).get('read_requests',[]) if q['request_key']==key),'UNKNOWN')
  missing=gaps(req['requested_span'],visible)
  canonical_spans=[ex['span_bytes'] for ex in canonical.values() if (ex['case_id'],ex['source_hash'])==(req['case_id'],req['source_hash'])]
  if errors: category='G'
  elif not gaps(req['requested_span'],previous):category='A'
  elif not missing: category='B'
  elif not gaps(req['requested_span'],other):category='D'
  elif not gaps(req['requested_span'],canonical_spans):category='E'
  elif any(max(a,req['requested_span'][0])<min(b,req['requested_span'][1]) for a,b in visible):category='C'
  elif not visible and not previous:category='F'
  else:category='G'
  tools=[t['name'] for t in wire['available_tools']]
  out.append(dict(run=run,query=r['query_id'],candidate=r['candidate_id'],need=r['need_id'],search_query=r['search_query_id'],request=r['request_id'],call=r['call_id'],attempt=r['attempt_index'],key=key,source=req['case_id'],hash=req['source_hash'],span=req['requested_span'],role=req['role'],category=category,prior=previous,visible=visible,gaps=missing,proof=proof,after=after,action_result=post['status'],revision=manifest['context']['revision'],packet_revision=packet['revision'],receipt=[receipt.get(k) for k in ('status','received_response','schema_validation','telemetry_error')],finalize=sorted(set(tools)&{'conclude_candidate','request_identity_check'}),errors=errors,manifest=str(session/adm['cm_manifest_path'])))
print(json.dumps(dict(count=len(out), categories=dict(collections.Counter(x['category'] for x in out)), distinct_candidates=len(set((x['query'],x['candidate']) for x in out if x['category']=='B')))))
combined=[x for x in out if not gaps(x['span'],x['prior']+x['visible'])]
print(json.dumps({'union_complete':len(combined),'remaining_gaps':len(out)-len(combined),'union_candidates':len(set((x['query'],x['candidate']) for x in combined))}))

```

## Prior/current union and actual commit outcome (MEASURED)

{"fully_available_prior_plus_current": 47, "partial_current_but_union_complete": 3, "still_missing": 17, "affected_candidates": 34}

All 44 B rows plus three C rows have complete union coverage using prior receipt bytes + final current payload. Actual historical action_result records show 47 received and 17 released; these are existing compatibility outcomes. Thus current-only analysis confirms 44 lags, and union analysis confirms three additional lags. No scope in A/D/E/F/G was observed. 17 scopes must remain pending until further evidence or explicit release; 0 are artifact-unknown under this method.

| Request | Class | Actual after release action | Union gaps (prior + current) |
|---|---|---|---|
| 64257c20d04ba0d6d6d410076084b3df8cf3ed83ffacaceab647ec8af175890d | B | received | [] |
| 0ca17a43165c354f408e728f158818c4683a1ecfefbd27b8b012225d6e263524 | B | received | [] |
| 0c8f04824ebf886dc004a2f853554609b9ac41ec68179d2319c45d8489609029 | B | received | [] |
| ea2bf1a7e24e4143652b1049aaf4dc94d0c62dbc90cae7d7d5e491efe89e7967 | B | received | [] |
| ffe5c1ce85c9a17ddaca9e877fc877150e2bcf259433a2f252da867d16dd1b65 | B | received | [] |
| 8c5477766180d03c8694a0b270a4f3b630433c56b280f6e5aafce6e4655c19cc | B | received | [] |
| 28a007cb0d00de1ea808e3b964e247a158af19ffa604f09ae5dee110698f9947 | B | received | [] |
| 000241bcf7a57a970be3cf63a7310bde73b6b6ed873b1d4cbf6fe91ca1a51791 | B | received | [] |
| 53c5824d017254bbc724705afbf557fc13f0b43a29ff4e828325d977bf7a60b9 | B | received | [] |
| e852afb7f3175bb36e0fa19585d7c8323380511eb7dc3d465d9d37a962339c6e | B | received | [] |
| 5cbc1511d35a618345b0b242888ff49a35dacc340e91acc5fd954415beec7aef | B | received | [] |
| 57669b5f994dc2506225748e785257bfd9eb17ce72cfbf0370c608722bf701be | B | received | [] |
| 80b2be955e887058948ff5922ae9f4edc1bfdfb65641156fc5f12ff83e8ac9bc | B | received | [] |
| 7706c729965d5d2d1f5e4e3f262b8dc4a8382704179e4ba9052a11cf4267037a | B | received | [] |
| 0ce95d1240d5b2d5502b53dd848e79e94be26de02d9899160ac5e46dd432f07a | B | received | [] |
| da269a15e49e5cace9a3c2447d7a10ab9212138464bbf9463f039034afaad75c | B | received | [] |
| 5f718f630c3ada560fdf792e293d31e159df1782c89ac15e03952dd74a6dbb04 | B | received | [] |
| 292e2feef4fd3509ecf3240fbece1751cf0f5d570e3ba729370f7606603d0286 | B | received | [] |
| 94942bb365aa892dd5af4319bb78d7353a286d349e14c5447966cafa8715b5f6 | B | received | [] |
| 7f5a0fa386dc9db268531d0135328517b7ed585e1a83087d19fe25df457ce0d5 | B | received | [] |
| 61187cf788f45f7ed8dfad35ee4c5d88ce8ea4029d474775602040a0dbb01bad | C | released | [[13105, 13107]] |
| 4e2e353c60d0a31c8663e407380297b3e26c867c8276fb17618e6ed1d74afc15 | B | received | [] |
| a913a889d6906fd07e86387d5aa6eff8d9ce451424f8ddf9e3babc2443f8b52a | C | released | [[22866, 24066]] |
| e041e3edebe63ac4f57e5d4caf3e5394257bd66075e014b0e6b69b5d9bc6627f | C | released | [[9983, 11183]] |
| af141c88c6cc5661cbdd4701ae586e937b73f2c5b96b533330817a0e64c54059 | C | released | [[34600, 35800]] |
| 7f83ce0d458b6738e7db1dc30c3d62611298e7be512c7dac5ea59739413ef25e | C | released | [[9414, 10614]] |
| 75f5df75e62168dfdc3c5c0475d52cbf33afe2887e1b3e2dd28e6a5b71b17358 | C | received | [] |
| 3ecde541f3d6812528e4325ec35ddf42ab8a8dd076559ae809bd112344e309df | C | released | [[8942, 10142]] |
| 1486b592335f147d7a50ec30c1e8d844c86bdbfe17232966e73825ab42712a05 | C | released | [[13176, 13188]] |
| 659d808af2e63e85c753695186db806f0ffb0b4cfa75b6a134403a4e9881ac3e | C | released | [[18009, 19209]] |
| 29be8b73902ab65af6d754b18c215e273b7e6c7e4ceb0d6c2e5f0b2533fa1740 | C | received | [] |
| a4e7a9dc570a44de80cbcd939ed15617caea9df508bf5dce22bde528b5e2c0d1 | C | released | [[13964, 15164]] |
| 5df660edef2d7b08833ce766f887870667e7a2a57b0ff53dced6223d678dde3f | C | released | [[19299, 20499]] |
| 4022b1b65fa746aeeda2152b130af3628ba11abcedbc5d259d9ed240c35737f4 | C | released | [[14645, 15845]] |
| c469da7fc0dd80900b2b2c8cebc3af854e6efeea273b7e43484df4b7670485bd | C | released | [[2936, 4136]] |
| ed74b39fccbc53ff4840d4672d658ad28df5f5fa9306de3e9717fa43ab23ac7c | C | released | [[13753, 14953]] |
| f79e9e85213638d07501f1dff24e8b81156d64cf98feb4b638ec876deb06cc3d | B | received | [] |
| 10e82178d64f92e68745eebc1076a4b6026868864a62607d99f81bccd997f28a | B | received | [] |
| 4370bb3cfb013dde10cd4eb6c81fce232e2cbbd6cc686595d71d9d72d6a5e4ca | C | released | [[32300, 33500]] |
| 9ce0168502cf584942774659546c4a1585ad1dbbf92e9ca2257fea0dc456267a | C | released | [[13280, 14480]] |
| 32dfad46a34ba121705096b8f7aed246907a1d3cf81b341108ccb183044686e1 | B | received | [] |
| 865c5259d6cf8ebeea882cf4cce2b351d7ae33a750cdcc18323d81f3c876f4b6 | B | received | [] |
| d6c0687c860be9234032fd2d5b735fd5789f5e53a60e78336d5147e7d62b4ad1 | B | received | [] |
| cb8969eadcc5ff7242ca82e7c69bea87716eb4b098ceb0823435bff163a7f397 | C | released | [[10317, 11517]] |
| fa1eac86bbbfd9b2d8cce0dc0cb57206b47cc6694bc7c671a708e14f36fdde36 | B | received | [] |
| 3a9998c166436ea68159ba389aebb5dd454145cb3b9aa6c2205993ba39da3356 | B | received | [] |
| 04e5676c5088074578f47377dd5b86922c65ec58b7047057c8a5dbf5f550fc85 | B | received | [] |
| 2f3ae9f3943f4835e46df009a1f320303c46733e7629d197ed431f6e49f283dd | C | released | [[22693, 23893]] |
| 4434b84737bdf25c1c9d9f88053ccd6b09b56fa3376ef244a1814f96f90536d4 | B | received | [] |
| 6ead8c18cdd351b75fb3dfac2f80b8eaa114657dd7c53bf234cc764b97889151 | B | received | [] |
| 0cd8fbd955975f894d447a9ff28f1bd60482a9db13cfffda770a24e978024203 | B | received | [] |
| 298099cdd26eba81f8295625d174f7327b41254bf410268a0443aab663b522a6 | B | received | [] |
| 7fa40c32e7719f15ea5b3eda662c0c452b7571be053b56a942bd79d56c987372 | B | received | [] |
| 4cc3414812a910ce5c38f96228b220f26e13b9b81c0d0d0c0aafd245cd0570ec | B | received | [] |
| 9bde2b58fb357ef60718e1719a4642269f01e896cb5535b2f69d414bbaed274d | B | received | [] |
| fe7b9a775755685bb3c0bba6be508f8ce3620be84c928f05b6c223499e8e4461 | B | received | [] |
| e48e50823c9f42e697278cc4a92ca7697181b79643882f06e91068ac28d724d9 | B | received | [] |
| 0470713a84110c6c9f6414d53666f0cf32bae504a063a28fdcc28f1bfb7ff943 | B | received | [] |
| 29e5f9ec808cd129280d17ca294183088b54d40df42deda4579c38b22f255ae0 | B | received | [] |
| 7c731ffb71a31d4cf2ed78f1cbbc2703b23a1268fdac679a713fbef3be4074f4 | B | received | [] |
| 19ae38b5d3a7904e83e111bee447f23d0403fca30dcb7a4ad91afe53d550d1c4 | B | received | [] |
| e82b093b963046499414db7329984f1afd39a6fab6b0242731509bd0e9bc95d6 | B | received | [] |
| ba2d929a70683347181464073d55b8b59d2b6e3bcf3ebdf3d5916697a2422daa | B | received | [] |
| 63b4bb5a36cbde2d262ae8cc1841d520bafb92157da4f2c1863a5262fe6a5256 | C | received | [] |

Source-hash provenance is verified through sealed canonical records and manifests, not by rehashing every whole original case file in this audit. Role means the unchanged pending scope role matched in the wire request; this does not prove legal relevance or role-specific verdict readiness. Later historical actions must not be removed solely on this coverage finding.

## Test execution, before/after and unmet gates

No production after-fix version exists. All results below test the unchanged M1 runtime plus the new diagnostic module. Main reviewed the final test file; independent tester reran it after Main's final review edits and called the expected-failure method directly. It raises exactly `AssertionError: 'conclude_candidate' not found in ['release_requested_evidence']` after successful setup/projection, not a fixture exception.

- New module: **7 tests, 6 PASS + 1 expected failure**. Byte intervals cover full/missing byte/partial/adjacent/overlap/gaps, UTF-8 offsets; exact case/hash intersection; multiple pending scopes (one complete and one partial); wrong release key/missing/short reason; actual `Engine._fit_review_payload` adverse fitting with a mock policy. The latter retains the optimistic conclusion menu after removing the excerpt and leaves canonical records unchanged. It documents an unsafe proposed approach; it does not pretend this is the real policy's behavior.
- Required combined regression: **94 tests, 3 subtest errors, 5 skips, 1 expected failure**, Main wall time 26.495 s. Existing-only baseline: 87 tests with the same 3 errors and 5 skips. No new assertion regression. The full suite is **not PASS**.
- All three errors are FileNotFoundError in existing `test_real_source_examples_preserve_union_hashes_and_original_provenance`: `pipeline_v2/reviews/cm4_decision_diagnostic_20261126/cases/{Q22_032817,Q49_087624,Q47_018712}/case.json`. Verified these files are absent in main and compact-survey too; no artifacts were fabricated, moved, or skipped to hide the errors.
- Skips: `test_real_pinned_final_request_token_boundary_and_frozen_binding` (pinned local tokenizer assets); `test_aqua_gem_body_quote_is_not_offered_as_candidate_identity` and `test_prothonotary_opening_is_offered_for_identity_check` (original pilot candidate); `test_permit_only_dispatches_the_real_multiline_source_and_scoped_citation` and `test_real_heading_cannot_search_and_negative_covers_only_the_selected_item` (canonical pilot corpus).
- Existing passing fixture tests include admission/unknown not increasing received coverage, unreceived union refs, pure prepare, frozen overflow/thaw, source/role selection, leave/restart/freeze, atomic context restart, recovery tracking and M1 retry/budget/reopen behavior. These are regressions, not acceptance of a new transient current-request grant.

The full M2a acceptance matrix remains outstanding: new-grant role mismatch, request/revision binding, invalid/stale/duplicate receipt, provider error/unknown/retry, crash before/after receipt, checkpoint resume, menu/commit mismatch and no-admissible-action cases must be tested against the **eventual repaired path**. Generic old-runtime tests cannot prove these new invariants. No after-fix replay/token benchmark or semantic quality comparison is claimed.

Reproduce from the isolated checkout (the second command exits nonzero for the missing fixtures):

```powershell
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -c "from pipeline_v2.experiments.context_manager_v2 import action_contract; print(action_contract.__file__)"
E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe -B -m unittest -v pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet pipeline_v2.experiments.context_manager_v2.tests.test_evidence_continuity pipeline_v2.experiments.context_manager_v2.tests.test_passage_review pipeline_v2.experiments.context_manager_v2.tests.test_merged_hardening pipeline_v2.experiments.context_manager_v2.tests.test_recovery_contract_regressions pipeline_v2.experiments.context_manager_v2.tests.test_review_budget_view
```

Main checked embedded inspection-script syntax and Git diff; the source audit reads SQLite in read-only mode. Historical categories were measured from artifacts, adverse fitting was SIMULATED, full M1/M2a behavioral replay was not performed, and potential savings/quality remain UNKNOWN. Operational CLI is unchanged. AG must not use this diagnostic branch as a lifecycle fix, change old pins or resume any campaign based on this report.

Changed files: only the new lifecycle test, this REPORT.md and branch-local CM4_CURRENT.md. Production diff against M1 is empty. The next authorized step would be a narrow post-final-fit Engine.prepare hook and its proof/commit tests, still within M2a; no M2b/M2c/M3 work is opened.

## Exact M1 source locations for scope approval

Root menu gate: action_contract.py:51 (pending_requests), :85 (project); passage_review.py:126 (delivered), :502 (compile_view), :969 (execute). Proposed additional file is only engine.py:3472 (Engine.prepare), with normal final fit at :3606 and frozen-packet fallback final fit at :3629; actual request ID at :3715 and manifest at :3717. Existing commit binding is :4259 (context equality) inside execute_pending (:4114). _fit_review_payload is :2633. These line numbers refer to exact M1/M2a base, not main.

This is the recommended direct insertion point, not a proof that every imaginable in-scope design is impossible. Both implementer and independent reviewer found no verified in-scope design satisfying all required final-fit/request/commit guarantees; fitting inside project alone is insufficient. The explicit user scope gate is why implementation remains blocked.

## M2a offline prepare CPU measurements (MEASURED fixture)

```json
{
  "method": "Actual Engine.prepare M1 frozen method versus M2a, tiny durable fixture plus synthetic in-memory history, actual pinned Qwen tokenizer on JSON payload+schema; no production chat template or provider",
  "repeats": 3,
  "summary": [
    {
      "scenario": "small_partial",
      "mode": "M1",
      "admit": false,
      "fits": 1,
      "serializes": 55,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.05980599999020342,
      "peak_bytes": 555541,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M1",
      "admit": true,
      "fits": 1,
      "serializes": 59,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.07361759999184869,
      "peak_bytes": 556540,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M2a",
      "admit": false,
      "fits": 1,
      "serializes": 55,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.046875,
      "wall_s": 0.057916599995223805,
      "peak_bytes": 558973,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M2a",
      "admit": true,
      "fits": 1,
      "serializes": 59,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.07873350000591017,
      "peak_bytes": 560572,
      "input_tokens": 1734
    },
    {
      "scenario": "large_full",
      "mode": "M1",
      "admit": false,
      "fits": 1,
      "serializes": 63,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.06215179999708198,
      "peak_bytes": 576486,
      "input_tokens": 2082
    },
    {
      "scenario": "large_full",
      "mode": "M1",
      "admit": true,
      "fits": 1,
      "serializes": 67,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.07706980001239572,
      "peak_bytes": 578429,
      "input_tokens": 2082
    },
    {
      "scenario": "large_full",
      "mode": "M2a",
      "admit": false,
      "fits": 2,
      "serializes": 66,
      "tokenizes": 2,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.08510709999245591,
      "peak_bytes": 685041,
      "input_tokens": 2732
    },
    {
      "scenario": "large_full",
      "mode": "M2a",
      "admit": true,
      "fits": 2,
      "serializes": 70,
      "tokenizes": 2,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.125,
      "wall_s": 0.11764520000724588,
      "peak_bytes": 685680,
      "input_tokens": 2732
    },
    {
      "scenario": "long_history_full",
      "mode": "M1",
      "admit": false,
      "fits": 1,
      "serializes": 63,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.06464210001286119,
      "peak_bytes": 587886,
      "input_tokens": 2082
    },
    {
      "scenario": "long_history_full",
      "mode": "M1",
      "admit": true,
      "fits": 1,
      "serializes": 67,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.09672080000746064,
      "peak_bytes": 579101,
      "input_tokens": 2082
    },
    {
      "scenario": "long_history_full",
      "mode": "M2a",
      "admit": false,
      "fits": 2,
      "serializes": 66,
      "tokenizes": 2,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.09156200000143144,
      "peak_bytes": 699089,
      "input_tokens": 2732
    },
    {
      "scenario": "long_history_full",
      "mode": "M2a",
      "admit": true,
      "fits": 2,
      "serializes": 70,
      "tokenizes": 2,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.125,
      "wall_s": 0.12501940000220202,
      "peak_bytes": 689472,
      "input_tokens": 2732
    }
  ],
  "samples": [
    {
      "scenario": "small_partial",
      "mode": "M1",
      "repeat": 0,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 55,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.07459620000736322,
      "peak_bytes": 555541,
      "usage_request_delta": 0,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M1",
      "repeat": 0,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 59,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.046875,
      "wall_s": 0.073275000002468,
      "peak_bytes": 556612,
      "usage_request_delta": 1,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M1",
      "repeat": 1,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 55,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.058128500008024275,
      "peak_bytes": 555549,
      "usage_request_delta": 0,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M1",
      "repeat": 1,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 59,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.08631329999479931,
      "peak_bytes": 556540,
      "usage_request_delta": 1,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M1",
      "repeat": 2,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 55,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.046875,
      "wall_s": 0.05980599999020342,
      "peak_bytes": 552917,
      "usage_request_delta": 0,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M1",
      "repeat": 2,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 59,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.07361759999184869,
      "peak_bytes": 553932,
      "usage_request_delta": 1,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M2a",
      "repeat": 0,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 55,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.046875,
      "wall_s": 0.062312399997608736,
      "peak_bytes": 561669,
      "usage_request_delta": 0,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M2a",
      "repeat": 0,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 59,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.07873350000591017,
      "peak_bytes": 562572,
      "usage_request_delta": 1,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M2a",
      "repeat": 1,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 55,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.046875,
      "wall_s": 0.05698540000594221,
      "peak_bytes": 558973,
      "usage_request_delta": 0,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M2a",
      "repeat": 1,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 59,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.046875,
      "wall_s": 0.07081360000302084,
      "peak_bytes": 560572,
      "usage_request_delta": 1,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M2a",
      "repeat": 2,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 55,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.046875,
      "wall_s": 0.057916599995223805,
      "peak_bytes": 547589,
      "usage_request_delta": 0,
      "input_tokens": 1734
    },
    {
      "scenario": "small_partial",
      "mode": "M2a",
      "repeat": 2,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 59,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.09269269999640528,
      "peak_bytes": 559852,
      "usage_request_delta": 1,
      "input_tokens": 1734
    },
    {
      "scenario": "large_full",
      "mode": "M1",
      "repeat": 0,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 63,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.06317300000227988,
      "peak_bytes": 576486,
      "usage_request_delta": 0,
      "input_tokens": 2082
    },
    {
      "scenario": "large_full",
      "mode": "M1",
      "repeat": 0,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 67,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.07706980001239572,
      "peak_bytes": 578429,
      "usage_request_delta": 1,
      "input_tokens": 2082
    },
    {
      "scenario": "large_full",
      "mode": "M1",
      "repeat": 1,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 63,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.06215179999708198,
      "peak_bytes": 574878,
      "usage_request_delta": 0,
      "input_tokens": 2082
    },
    {
      "scenario": "large_full",
      "mode": "M1",
      "repeat": 1,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 67,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.08682559999579098,
      "peak_bytes": 575453,
      "usage_request_delta": 1,
      "input_tokens": 2082
    },
    {
      "scenario": "large_full",
      "mode": "M1",
      "repeat": 2,
      "admit": false,
      "history_count": 0,
      "fits": 1,
      "serializes": 63,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.06072470000071917,
      "peak_bytes": 577494,
      "usage_request_delta": 0,
      "input_tokens": 2082
    },
    {
      "scenario": "large_full",
      "mode": "M1",
      "repeat": 2,
      "admit": true,
      "history_count": 0,
      "fits": 1,
      "serializes": 67,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.07494059999589808,
      "peak_bytes": 578429,
      "usage_request_delta": 1,
      "input_tokens": 2082
    },
    {
      "scenario": "large_full",
      "mode": "M2a",
      "repeat": 0,
      "admit": false,
      "history_count": 0,
      "fits": 2,
      "serializes": 66,
      "tokenizes": 2,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.08372170000802726,
      "peak_bytes": 688185,
      "usage_request_delta": 0,
      "input_tokens": 2732
    },
    {
      "scenario": "large_full",
      "mode": "M2a",
      "repeat": 0,
      "admit": true,
      "history_count": 0,
      "fits": 2,
      "serializes": 70,
      "tokenizes": 2,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.125,
      "wall_s": 0.136186000003363,
      "peak_bytes": 688800,
      "usage_request_delta": 1,
      "input_tokens": 2732
    },
    {
      "scenario": "large_full",
      "mode": "M2a",
      "repeat": 1,
      "admit": false,
      "history_count": 0,
      "fits": 2,
      "serializes": 66,
      "tokenizes": 2,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.08673179999459535,
      "peak_bytes": 685041,
      "usage_request_delta": 0,
      "input_tokens": 2732
    },
    {
      "scenario": "large_full",
      "mode": "M2a",
      "repeat": 1,
      "admit": true,
      "history_count": 0,
      "fits": 2,
      "serializes": 70,
      "tokenizes": 2,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.125,
      "wall_s": 0.11484780001046602,
      "peak_bytes": 685552,
      "usage_request_delta": 1,
      "input_tokens": 2732
    },
    {
      "scenario": "large_full",
      "mode": "M2a",
      "repeat": 2,
      "admit": false,
      "history_count": 0,
      "fits": 2,
      "serializes": 66,
      "tokenizes": 2,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.08510709999245591,
      "peak_bytes": 667577,
      "usage_request_delta": 0,
      "input_tokens": 2732
    },
    {
      "scenario": "large_full",
      "mode": "M2a",
      "repeat": 2,
      "admit": true,
      "history_count": 0,
      "fits": 2,
      "serializes": 70,
      "tokenizes": 2,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.109375,
      "wall_s": 0.11764520000724588,
      "peak_bytes": 685680,
      "usage_request_delta": 1,
      "input_tokens": 2732
    },
    {
      "scenario": "long_history_full",
      "mode": "M1",
      "repeat": 0,
      "admit": false,
      "history_count": 535,
      "fits": 1,
      "serializes": 63,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.06325620001007337,
      "peak_bytes": 586318,
      "usage_request_delta": 0,
      "input_tokens": 2082
    },
    {
      "scenario": "long_history_full",
      "mode": "M1",
      "repeat": 0,
      "admit": true,
      "history_count": 535,
      "fits": 1,
      "serializes": 67,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.093127000000095,
      "peak_bytes": 579101,
      "usage_request_delta": 1,
      "input_tokens": 2082
    },
    {
      "scenario": "long_history_full",
      "mode": "M1",
      "repeat": 1,
      "admit": false,
      "history_count": 535,
      "fits": 1,
      "serializes": 63,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.06464210001286119,
      "peak_bytes": 587886,
      "usage_request_delta": 0,
      "input_tokens": 2082
    },
    {
      "scenario": "long_history_full",
      "mode": "M1",
      "repeat": 1,
      "admit": true,
      "history_count": 535,
      "fits": 1,
      "serializes": 67,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.09802370000397786,
      "peak_bytes": 579101,
      "usage_request_delta": 1,
      "input_tokens": 2082
    },
    {
      "scenario": "long_history_full",
      "mode": "M1",
      "repeat": 2,
      "admit": false,
      "history_count": 535,
      "fits": 1,
      "serializes": 63,
      "tokenizes": 1,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.0625,
      "wall_s": 0.06817959999898449,
      "peak_bytes": 587886,
      "usage_request_delta": 0,
      "input_tokens": 2082
    },
    {
      "scenario": "long_history_full",
      "mode": "M1",
      "repeat": 2,
      "admit": true,
      "history_count": 535,
      "fits": 1,
      "serializes": 67,
      "tokenizes": 1,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.09672080000746064,
      "peak_bytes": 579101,
      "usage_request_delta": 1,
      "input_tokens": 2082
    },
    {
      "scenario": "long_history_full",
      "mode": "M2a",
      "repeat": 0,
      "admit": false,
      "history_count": 535,
      "fits": 2,
      "serializes": 66,
      "tokenizes": 2,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.09156200000143144,
      "peak_bytes": 699041,
      "usage_request_delta": 0,
      "input_tokens": 2732
    },
    {
      "scenario": "long_history_full",
      "mode": "M2a",
      "repeat": 0,
      "admit": true,
      "history_count": 535,
      "fits": 2,
      "serializes": 70,
      "tokenizes": 2,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.109375,
      "wall_s": 0.12408480000158306,
      "peak_bytes": 689472,
      "usage_request_delta": 1,
      "input_tokens": 2732
    },
    {
      "scenario": "long_history_full",
      "mode": "M2a",
      "repeat": 1,
      "admit": false,
      "history_count": 535,
      "fits": 2,
      "serializes": 66,
      "tokenizes": 2,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.09375,
      "wall_s": 0.09757030000037048,
      "peak_bytes": 699089,
      "usage_request_delta": 0,
      "input_tokens": 2732
    },
    {
      "scenario": "long_history_full",
      "mode": "M2a",
      "repeat": 1,
      "admit": true,
      "history_count": 535,
      "fits": 2,
      "serializes": 70,
      "tokenizes": 2,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.125,
      "wall_s": 0.13095120000070892,
      "peak_bytes": 689472,
      "usage_request_delta": 1,
      "input_tokens": 2732
    },
    {
      "scenario": "long_history_full",
      "mode": "M2a",
      "repeat": 2,
      "admit": false,
      "history_count": 535,
      "fits": 2,
      "serializes": 66,
      "tokenizes": 2,
      "budget_checks": 0,
      "historical_payload_copies": 0,
      "cpu_s": 0.078125,
      "wall_s": 0.08372410001175012,
      "peak_bytes": 699089,
      "usage_request_delta": 0,
      "input_tokens": 2732
    },
    {
      "scenario": "long_history_full",
      "mode": "M2a",
      "repeat": 2,
      "admit": true,
      "history_count": 535,
      "fits": 2,
      "serializes": 70,
      "tokenizes": 2,
      "budget_checks": 2,
      "historical_payload_copies": 0,
      "cpu_s": 0.125,
      "wall_s": 0.12501940000220202,
      "peak_bytes": 689472,
      "usage_request_delta": 1,
      "input_tokens": 2732
    }
  ]
}
```
