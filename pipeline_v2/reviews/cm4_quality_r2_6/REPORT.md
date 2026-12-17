# R2.6 — Candidate Fusion Offline Prototype

**Kỹ thuật PASS; quality gate KHÔNG ĐẠT. Giữ B0 và dừng sau R2.6.** Ba biến thể không tăng gold duy nhất trong pool ở nhóm hoàn chỉnh. Không có đề xuất rerank tiếp từ gate này, không sửa production hoặc thay Top 10 passage. Các pool mới là mô phỏng trên lịch sử, không phải kết quả retrieval/rerank mới.

Base **`18327772dac28fac2de27b23b2d8fc40961dd132`**, branch `codex/retrieval-quality`, worktree `C:/Users/ducva/.codex/worktrees/retrieval-quality/coliee-case-retrieval`. Tài liệu đọc từ main **`376df57543b5ec1f3213cf2d5eb870411d07e0f2`**: R2.6 plan, quality plan mục2–3/6–8, AGENTS, CM4_CURRENT, CASE_TERMINOLOGY. Đọc đầy đủ R2.5, đối chiếu R1/R2.4 và runtime imports từ worktree này. Không merge main/Review Quality, không đọc gói chấm mù R2.7a hay profile set mới. Main giữ evaluator/báo cáo; implementer viết adapter/fusion/freeze/tests; tester_advanced thiết kế và kiểm độc lập, read-only theo vai trò runtime.

## Baseline: đúng kiến trúc và đúng phạm vi chứng minh

Pipeline **đã dùng RRF**. Runtime `pipeline_v2/full_search/hybrid.py:51 _best_cases`, `pipeline_v2/m6_hybrid.py:118 fuse_m6_channels`: từng channel khử trùng candidate case theo first occurrence, đánh lại rank từ1, tối đa100 cases/channel. Từng branch cộng `math.fsum(1/(60+rank))`, tie candidate case ID, cap50. `m6_hybrid.py:414 observation` chuyển lead thành open_ref thực. Raw lexical case và passage là hai channel của cùng lexical family, không thêm lại lexical receipt như một vote khác.

`pipeline_v2/experiments/context_manager_v2/dual_search.py:85 _prepare_branches`: dual dùng **ordinary ordered `+= 1/(60+enumerated_branch_rank)`**, tie candidate case ID. Không thay bằng `fsum` hoặc cộng raw BM25/dense scores khác thang đo. Giữ thứ tự branch rồi channel (`case_bm25`, `passage_bm25`, `dense_passage`) khi tạo leads. Dedup lead theo `(candidate case,source_hash,span_bytes)`/hit_ref, giữ origins; cùng text khác nguồn không hợp nhất. Fallback chỉ reuse evidence fallback lịch sử nếu có, không gọi local retrieval mới hoặc tạo passage mới. Pool50 cases có thể chứa hơn50 scorer documents. Top10 vẫn tính trên passages rồi mới candidate dedup trong `finish`.

[BASELINE_DIFF.csv](BASELINE_DIFF.csv): **86/86** đúng ordered branch outputs, dual union, exact dual scores, pool, ordered leads/origins/hash/span/ref, missing list và documents. Đã tìm và kiểm fingerprint của original `work/waves/.../prepared.json`, không chỉ tạo synthetic preparation để khớp Top10. B0 downstream reconstructed finish khớp toàn native observation/candidates86/86: Production **473pairs/510hits**, E1 **203/210**, partial **124/140**. Preparation replay/receipt không là campaign authorization hoặc live equivalence của runtime mới.

**Ranh giới raw evidence:**171 branch executions cho86 search queries; một search query có một branch thực. [RAW_CHANNEL_AUDIT.csv](RAW_CHANNEL_AUDIT.csv) kiểm342 separate lexical-channel projections từ `lexical.json` qua `_best_cases` khớp `hybrid.json.channels`. Dense chỉ kiểm được **recorded dense channel case lists trong hybrid receipt**. `vector.json` là embedding helper receipt, không phải toàn bộ Qdrant point list/4096-point scan. Không tuyên bố tái hiện toàn bộ ANN/exhaustive scan hoặc corpus retrieval trước các recorded caps. Vòng chính giữ nguyên các branch outputs nên toàn86 so được ở đúng tầng can thiệp; không dùng một subset để duyệt gate.

## Ba biến thể cố định và isolation

[DESIGN.md](DESIGN.md), [FUSION_CONFIG.json](FUSION_CONFIG.json), [EVALUATION_PROTOCOL.md](EVALUATION_PROTOCOL.md) chốt trước R2.6 gold join:

| Biến thể | Công thức và fallback cố định | Lý do trước chấm |
|---|---|---|
| `rrf_k20` | Chỉ dual `1/(20+rank)` thay60; tie ID; branch outputs giữ nguyên | Nhấn mạnh đầu danh sách hơn, một giá trị duy nhất, không grid search |
| `quota10` | Union top10 mỗi branch; sắp nhóm bảo vệ theo baseline position; lấp phần còn lại bằng baseline order | Bảo đảm tối đa20/50 slots trước overlap, trả duplicate/shortfall về baseline |
| `protect5_agreement` | Union top5 mỗi branch, baseline order trong nhóm bảo vệ; phần còn lại theo số index families rồi baseline position | Tách head protection khỏi agreement ở phần đuôi |

Families chỉ có **lexical** (case+passage BM25, gộp cả hai branches) và **dense**. Không tính hai truy vấn cùng index là nguồn độc lập mới; đây là index-family agreement, **không độc lập thống kê**. Case-level lexical vote có thể tồn tại mà không cung cấp span; vì vậy evaluator tách selector-source-family count khỏi actual passage-lead-source diversity. Không cộng score thô, không ID exception. Empty/single branch dùng cùng công thức; fill đến `min(50,union_size)`, không vượt50. Input sai kiểu score/bool/NaN/inf, rank/span/source binding hoặc keys lạ bị từ chối, không loại âm thầm.

R2.5 pack chứa gold/verdict nên **Main** xuất strict allowlist bridge bằng `prepare_inputs.py`; adapter process chỉ nhận `RESULTS/BLINDED_R25_OBSERVATIONS.json`, từ chối labelled pack. Bridge giữ locators và native search observation để audit baseline; selector thuần chỉ nhận projected retrieval branch rows, không cohort/gold/verdict/cost hoặc reranker scores. Full open_ref evidence nằm ngoài input của selector. Recursive key guard phân biệt nhãn metadata với nguyên văn nguồn. Historical labels đã được xem ở R2.5: đây là tập phát triển đã biết, không giả là held-out/blind evaluation.

[SELECTION_LOCK.json](SELECTION_LOCK.json) ghi code/config/bridge/source-pack/scoped-input và ordered selections **trước evaluator mở nhãn**. Frozen selection fingerprint `5da4687c990d4edd6d467c4fb357602f42f054c073eb88f2fbbeaa82d91cac9c`; frozen file SHA256 `f8d372015ec86dfe1b1b579a5bc24a56bddb136401b124f5ad1df5d3f97bcf61`. Main evaluator không gọi selector, kiểm lock trước đọc source pack. Sau chấm không đổi selector/config hoặc thêm biến thể; validator chỉ replay cùng công thức để kiểm checksum/determinism.

## Kết quả pool — tách cohort và query case

Mọi search query giữ50 distinct candidate cases. Bảng dưới là **unique gold union theo query case**, không đếm lặp paths thành thêm gold.

| Cohort | Query case | Search queries | B0 pool gold | Cả ba biến thể |
|---|---|---:|---:|---:|
| Production | 024310 | 4 | 2/2 | 2/2 |
| Production | 053591 | 13 | 4/4 | 4/4 |
| Production | 016438 | 6 | 4/4 | 4/4 |
| Production | 038947 | 15 | 1/1 | 1/1 |
| Production | 028250 | 13 | 1/1 | 1/1 |
| E1 paired | 024310 | 6 | 2/2 | 2/2 |
| E1 paired | 053591 | 15 | 3/4 | 3/4 |
| Partial | 006926 | 14 | 7/7 | 7/7 |

Production cả4modes **12/12**, E1 **5/6**, partial **7/7**. Pool recall micro tương ứng1/.833333/1, macro theo query case1/.875/1; không cộng cohort chồng lấn. Partial censored, không final TP/FN/F1. Production đã ở ceiling pool gold, chỉ E1 còn một unique pool gold thiếu trong nhóm hoàn chỉnh. Không dùng số paths tăng ở partial để vượt gate.

| Cohort | Mode | SQ đổi membership / tổng | SQ đổi ordered pool | Added = displaced case occurrences | Gold paths + / − |
|---|---|---:|---:|---:|---:|
| Production | k20 | 0/51 | 46 | 0 | 0 / 0 |
| Production | quota10 | 0/51 | 37 | 0 | 0 / 0 |
| Production | protect5 | 45/51 | 51 | 276 | 0 / 2 |
| E1 | k20 | 0/21 | 20 | 0 | 0 / 0 |
| E1 | quota10 | 0/21 | 19 | 0 | 0 / 0 |
| E1 | protect5 | 18/21 | 21 | 95 | 0 / 2 |
| Partial | k20 | 0/14 | 14 | 0 | 0 / 0 |
| Partial | quota10 | 0/14 | 13 | 0 | 0 / 0 |
| Partial | protect5 | 14/14 | 14 | 86 | 2 / 1 |

K20 và quota10 trùng **membership** baseline trên lịch sử này, nhưng không trùng ordered selection. Đổi `case_rank` có thể đổi tie-break downstream; không gọi chúng byte-identical với B0. Protect5 thêm/bỏ457 case occurrences qua tất cả scopes (chỉ là accounting, không mẫu độc lập), không tăng complete unique gold. [POOL_DELTA.csv](POOL_DELTA.csv) giữ thứ tự/membership/ranks/evidence từng search query; [DISPLACED_CASES.csv](DISPLACED_CASES.csv) giữ cả added/displaced, branch ranks, votes, refs, provenance và historical risk flags. Không ép gán một added case cụ thể là “nguyên nhân” đẩy ra một case cụ thể khi đổi thứ tự toàn pool.

## Mỗi gold path mất/được và E1 036378

Tất cả thay đổi gold paths dưới đây chỉ thuộc `protect5_agreement`; các gold này đều còn path khác trong cùng query case. Full IDs ở [GOLD_PATHS.csv](GOLD_PATHS.csv),1128rows (282historical gold×SQ×4modes).

| Cohort | Search query prefix | Gold | Change | Baseline dual rank; branch rank | Giải thích fixed policy |
|---|---|---|---|---|---|
| Production053591 | `16992395` | 036378 | LOST | 43; retrieval_query22 | Ngoài protected5; lexical-only nhường chỗ cho2families |
| Production053591 | `288d9c89` | 030760 | LOST | 35; source14 | Ngoài protected5; lexical-only |
| E1053591 | `2e639706` | 030760 | LOST | 47; retrieval_query32 | Ngoài protected5; lexical-only |
| E1053591 | `57c6efde` | 030760 | LOST | 32; source14 | Ngoài protected5; lexical-only |
| Partial006926 | `22787020` | 077882 | LOST | 8; retrieval_query8/source15 | Hai query branches cùng lexical family vẫn chỉ1vote; không protected5 |
| Partial006926 | `ea98a191` | 014217 | GAINED | 53; retrieval_query35 | Agreement ưu tiên phần đuôi đưa thêm path, không thêm unique gold |
| Partial006926 | `0162bf75` | 021974 | GAINED | 57; retrieval_query29 | Tương tự; không dùng partial qua gate |

Không path gold bị đẩy ra nào nằm trong B0 Top10 của chính search query đó; không displaced path nào mang historical `cites_B` hoặc thuộc candidate case historical gold TP. Điều này **không chứng minh an toàn downstream**: protect5 làm mất20/4/7 B0 Top10 refs theo Production/E1/partial (các refs khác), và601 documents chưa chấm có thể cạnh tranh với TP cũ nếu thực sự rerank.

E1 `053591 → 036378.txt`, query **`afbeae1c7e969c0199729c4ee44d8b2c66e7a5f35bbc1d19a5af5b98b8571465`**: source hybrid37, dual union61, ngoài pool50. Raw source caseBM2516/passageBM2534 không thành hai families; không có dense agreement, không thuộc quota10/protected5. **Cả ba biến thể vẫn ngoài pool.** Query `57c6efde1a8a96d399f3a5ecec88b0702b2d9371a25d5b94ab0c17245fdb9f56` chỉ có raw caseBM2542 rồi mất trước branch hybrid, nên đổi dual fusion không thể khôi phục path đó. Không đổi quota thành37, không tune theo ví dụ đã biết, không mở branch caps để làm đẹp kết quả.

## Passage/evidence và chi phí reranking tiềm năng

[PASSAGE_COST.csv](PASSAGE_COST.csv) có344rows, mỗi SQ/mode. Mọi retained candidate case giữ **đúng ordered refs, hashes/spans, open_refs và origins**; chỉ case_rank/overall document order có thể đổi. Mọi added lead lấy từ actual branch evidence và xác minh source bytes, không dùng baseline-only fallback để lấp missing lead. Missing records0, missing source documents0. Tester kiểm độc lập **25.531 document instances trên1.972 nguồn**, gồm bốn modes; không coi đó là25.531 calls hoặc nguồn độc lập về thống kê.

| Cohort | B0 scorer documents | K20 / quota10 | Protect5 documents | Added / removed documents | Unscored new documents | Added source bytes |
|---|---:|---:|---:|---:|---:|---:|
| Production | 3847 | 3847 / 3847 | 3924 (+77) | 371 / 294 | 371 | 266854 |
| E1 | 1572 | 1572 / 1572 | 1593 (+21) | 123 / 102 | 123 | 81312 |
| Partial | 935 | 935 / 935 | 952 (+17) | 107 / 90 | 107 | 87743 |

Pool50 **không cố định số scorer documents**. Protect5 thay457case occurrences, thêm601documents và bỏ486documents, net+115; số cặp mới cần chấm không phải chỉ115. Không dùng net để che phần compute mới hoặc phần evidence đã bỏ. K20/quota không thêm docs nhưng có thể đổi ordering/padding/tie behavior; không khẳng định chi phí hoặc output thực sẽ hoàn toàn giống.

**Mọi601new documents chưa có same-search-query reranker score đều UNKNOWN.** Không gán0, không mượn score của search query/candidate case khác. Token lookup chỉ reuse actual `pair_tokens` khi exact document text SHA trong cùng search query đã có receipt, không cần ánh xạ score/ref nếu trùng input có cùng token length. Trong kết quả này không new document nào có exact same-SQ token receipt: **601 token lengths UNKNOWN**. Máy local không có pinned Qwen3-Reranker0.6B tokenizer trong HF cache; không tải tokenizer/model, không dùng chars/4 làm token measurement. Added bytes/chars là MEASURED source lengths, không là token estimate. Removed tokens nếu đủ exact input receipt được lưu riêng, không gọi là tiền tiết kiệm.

Giữ13helper ordered score/ref mappings chưa rõ từ R2.5; prepared replay không tự được dùng để nâng trạng thái helper mapping khi chưa adjudicate liên kết đó. B0 materialization kiểm từ native ref-scores đủ86, không tuyên bố tái tạo original helper mapping của13calls. Top10 passage limit vẫn10; **không suy Top10, Review verdict, F1, latency, dollar cost hoặc savings của pool mới**. Rủi ro mất đường tới TP cũ gồm cạnh tranh với unscored cases, case_rank tie-break, ordering/batching và thay đổi future Review/search queries; không chỉ là có đẩy TP ra pool hay không.

R2.2 historical request ledger giữ nguyên4retry thiếu usage (2Production+2E1). Không cộng missing usage thành0 hoặc phân bổ thành savings. R2.6 có **0retrieval/0rerank/0provider/0deploy**, pipeline input/output tokens mới0, runtime monetary cost mới0. Chat/agent usage không tính là pipeline inference. Freeze local wall24.6487s/CPU21.875s; evaluator cuối wall6.9886s/CPU6.90625s. Đây là từng lần chạy local, không end-to-end provider latency; tổng mọi draft/interactive reads UNKNOWN. Draft adapter đã sửa trước freeze (thiếu open_ref khi projection và channel insertion order), không xóa failed work khỏi tài nguyên hoặc coi missing evidence là tiết kiệm. Không có inference lỗi/retry mới.

## Nghiệm thu và gate

- **16/16 R2.6 fixtures PASS**: empty/single branch,49/50 và union51/cap, duplicate IDs, same-text khác nguồn/span, ties/determinism/immutability, invalid scores/rank/hash/span, wrong binding, missing data/schema và nested label/verdict/usage leakage.
- **11/11 R2.5 regression +31/31 DualSearch/shortlist policy/evidence PASS**. Không chạy full-repo suite không liên quan.
- Tester_advanced độc lập:300random sterile inputs×4selectors; lock/code/config/scoped-input checksums;86preparations/receipts và344selection replays;342lexical projections;25531source document instances;1128gold paths/344cost rows/12cohort summaries đều PASS.
- [VALIDATION.json](VALIDATION.json) và `validate.py` kiểm lại lock/raw receipts, scope, source evidence constraints và frozen outputs. Các giá trị MEASURED/REPLAYED/SIMULATED không thay thế semantic quality evaluation.

Gate từng mode yêu cầu ít nhất một complete cohort tăng unique pool gold, không complete query case mất goldB0, cap50 đúng và giải trình các displaced gold paths. Cả ba mode đều giữ unique gold nhưng **không tăng**, nên **không đạt gate**, không đề xuất chạy rerank tiếp theo từ R2.6. Protect5 còn mất5gold paths trong khi chỉ thêm2paths partial. Không mở R3, không tune tham số sau chấm, không chờ hoặc tích hợp đầu ra AG R2.7a.

## Artifact, lệnh đã chạy và cách kiểm lại

Commit chỉ gồm thư mục R2.6 và CM4_CURRENT. Frozen branch/evidence/selection JSON lớn nằm local trong `RESULTS/` được ignore, không commit corpus/cache/ledger/model/credential. CSV giữ compact IDs/ref/provenance thay vì full corpus text. Absolute historical locators và corpus path `E:/Git/coliee-case-retrieval/data/task1_train_files_2026/cases` yêu cầu máy có đúng tài sản đã kiểm; adapter không là portable runtime API và không sửa pins để chuyển máy.

Lệnh selection dưới đây **đã chạy trước khi evaluator đọc nhãn**; freeze từ chối ghi đè lock. Sau khi chấm chỉ kiểm frozen selectors bằng validator, không xóa lock để thử lại tham số.

```powershell
$py = 'E:/Git/coliee-case-retrieval/.venv/Scripts/python.exe'
$audit = 'pipeline_v2/reviews/cm4_quality_r2_6'
$sourcePack = 'pipeline_v2/reviews/cm4_quality_r2_5/RESULTS/final/RESULTS/evidence_pack.json'
& $py -B "$audit/prepare_inputs.py" --source-pack $sourcePack --source-manifest pipeline_v2/reviews/cm4_quality_r2_5/DATA_MANIFEST.json --output "$audit/RESULTS/BLINDED_R25_OBSERVATIONS.json"
& $py -B "$audit/freeze_selection.py" --pack "$audit/RESULTS/BLINDED_R25_OBSERVATIONS.json"
# Chỉ sau selection lock và tester xác nhận:
& $py -B "$audit/evaluate.py" --source-pack $sourcePack --artifact-root E:/Git/coliee-case-retrieval
```

Kiểm lại trên artifact hiện có (không chạy retrieval/rerank):

```powershell
& $py -B "$audit/validate.py"
& $py -B -m unittest discover -s "$audit/tests" -v
& $py -B -m unittest discover -s pipeline_v2/reviews/cm4_quality_r2_5/tests -v
& $py -B -m unittest pipeline_v2.experiments.context_manager_v2.tests.test_dual_search pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_policy pipeline_v2.experiments.context_manager_v2.tests.test_shortlist_evidence -q
```

`evaluate.py` có thể tái tạo các CSV từ đúng locked selections; selector/config không đổi. MEASURED=historical/source bytes, REPLAYED=baseline reconstruction, SIMULATED=frozen pool variants, MANUALLY_VERIFIED=independent source/rank checks, INFERRED=downstream risk, UNKNOWN=chưa có score/token/decision proof. Mẫu nhỏ đã được xem nhiều lần, dense full-scan chưa đủ evidence,13mapping/4retry usage còn UNKNOWN; không gọi kết quả này là held-out gain, final citation recall/F1 hoặc production acceptance. **B0 mặc định giữ nguyên; dừng sau R2.6.**
