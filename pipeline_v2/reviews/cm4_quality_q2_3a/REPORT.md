# Q2.3a · Compact Case Profile Offline Prototype

**17/12/2026 · OFFLINE PROTOTYPE ACCEPTED WITH HISTORICAL BINDING LIMITS.** Tiếp tục `codex/review-quality` từ `a89a952fb66a2045fb3dcb345a3c6030d338efaa`. Authorization bổ sung từ yêu cầu đính kèm của người dùng được hash trong [AUTHORIZATION.json](AUTHORIZATION.json). Đã đọc AGENTS/main current/terminology/quality plans cùng báo cáo Q2.1, Q2.2, Q2.2b và extension audit. Không merge main/retrieval-quality, không đọc tập reference hoặc kết quả độc lập mới của AG, không sửa extractor Q2.2b.

## Kết quả và phạm vi

Prototype gồm projection allowlist, eligibility riêng selection, renderer, request/source-bound visibility và offline adapter. **Không có production integration.** Code mới chỉ ở thư mục review này; ngoài ra chỉ cập nhật `CM4_CURRENT.md` trên nhánh. [PRODUCTION_DIGESTS.json](PRODUCTION_DIGESTS.json) đối chiếu 12 module kiến trúc với Git base: extractor, rules, source index, model view, engine, prompts, action contracts, recovery, compaction, transport đều không đổi. M2c.2 vẫn OFF; không đổi model/chunk/reranker/cache production/config/pins/campaign/runtime, không inference/retrieval/deploy.

Đây là thí nghiệm dữ kiện định hướng. Không có receipt, delivery, coverage, Source Gate, citation relation hoặc verdict mới do profile tạo. Không thêm model request. Không có precision/F1 của Review hoặc savings live được chứng minh.

## Thiết kế đã kiểm

[MODEL_VIEW_AUDIT.md](MODEL_VIEW_AUDIT.md) lập trước benchmark, lần đường actual model view, query review, prompt phase/action contracts, M2b.1 shared candidate text, final fitting, frozen verifier/provider formatter, tokenizer và recovery/continuation. [HOST_MODEL_FIELD_MATRIX.csv](HOST_MODEL_FIELD_MATRIX.csv) có 28 hàng: 7 P0 ứng viên PROVISIONAL, 6 P1 không eligible và 15 nhóm metadata chỉ ở host.

`prototype.py` dựng object mới bằng allowlist, không dump host rồi xóa key. Public object chỉ có role, field name, bounded text, certainty và conflict; có notice giới hạn authority. Không phát hành short refs hoặc case ID mới. Source hash/version/offset/ref/method/check level/cache/debug đều ở host. Không xóa metadata contract legacy cần cho M2b.1 hoặc evidence validation.

`PROFILE_NONE`, `PROFILE_EXPLICIT`, `PROFILE_UNCERTAINTY`, `PROFILE_SELECTIVE` được định nghĩa đầy đủ trong [PROFILE_VARIANTS.md](PROFILE_VARIANTS.md). Policy là `Q2.3a-PROVISIONAL-v1`, không tự phê duyệt P0 cho production. P1 unchecked không vào DTO. EXPLICIT không bỏ inferred/suppressed opposition để làm field trông chắc chắn: loại cả field. UNCERTAINTY giữ qualifiers/conflicts. SELECTIVE chọn nguyên field theo need, không match value/gold/verdict; thiếu signals fallback explicit. Bỏ year khi có full date; dedup exact values. Bounds 256 chars/value, 2.048 chars/profile; vượt giới hạn loại toàn profile, không cắt một phía conflict hoặc khôi phục ký tự che.

`offline_adapter.py` nhận bản copy wire đã fit, thêm compact section rồi gọi real InputPolicy/frozen verification/`OpenRouterQwenTransport._request_body`. Sau bỏ section phải khôi phục chính xác baseline payload; schema, instructions, output cap và provider envelope giữ nguyên. Hỏng binding/budget/fit → NONE với baseline body. Nếu ngay frozen baseline không tương thích thì báo UNKNOWN/exception, không sửa spec. Visibility chỉ bỏ field khi đúng source/role/request/revision/version, nguyên source line đã hiện và mọi value explicit; inferred/suppressed vẫn giữ. Không coi bare value substring hoặc canonical row chưa hiện là đủ.

Review đã bắt và sửa hai lỗ hổng prototype trước nghiệm thu: source binding ban đầu chưa kiểm đủ request/revision/current candidate cho mọi variant; và fully-seen ban đầu chỉ dựa value span. Bản cuối kiểm trước/sau fitting và yêu cầu full line/version. Không sửa guard production để đạt kết quả.

## Kiểm thử độc lập

Implementer chỉ viết `prototype.py`/`offline_adapter.py`; tester chỉ viết fixture/test. Main quản lý audit/helper benchmark và nghiệm thu. Tester đầu hết quota; tester thay thế tiếp tục từ checkpoint, không đổi model âm thầm. **26/26 prototype tests PASS, 93/93 regression PASS, 0 skip/failure.** Các bổ sung cuối chỉ sửa test; regression đã kiểm cùng hashes prototype/adapter. [TEST_RESULTS.json](TEST_RESULTS.json) ghi lệnh, toàn bộ test names và hashes; [LEAKAGE_TESTS.json](LEAKAGE_TESTS.json) ghi phạm vi ma trận.

Sentinel thật được tiêm vào host profile/field/value, reason lồng, unknown attrs, provenance/cache/timestamps/confidence/debug/internal ID mapping; test xác minh canary có mặt trước projection. Mutation source/hash/version/raw/span/ref/method/check level invalid phải fallback. Quét unique key **và value** trên full provider body, detached wire, instructions, schema/frozen spec, gồm tools/descriptions/source observations/feedback. Có bốn frame tool repair, progress warning, batch recovery, generation repair, cùng retry/continuation/candidate-change/stale-proof negatives. Đây là local mock frames, không phải resume run thật.

Literal source control `HOST_LITERAL_SOURCE_CANARY_5C8E` vẫn còn trong raw bytes, DTO và provider body; không sửa nguyên văn để vượt scan. UTF-8 Émile được kiểm bằng bytes/codepoints, không nhầm lỗi terminal rendering. Existing legacy `span_bytes` vẫn được giữ; chỉ metadata mới của profile bị cấm. Một harness ban đầu tạo dirty dict nhưng không truyền vào projection đã được sửa bằng poison actual object, không dùng kết quả vacuous làm nghiệm thu.

Kiểm thêm empty host profile, valid duplicate observations có ref riêng nhưng một model value, suppressed P0, conflicting/inferred serialization, wrong role/source/ref/version, long profile và sát cap. Fitter bị giả lập cắt mandatory excerpt hoặc đổi host sau fit đều trả exact baseline NONE. Actual pending Engine fixture gọi `prepare(admit=False)`, không đổi context/usage/seq/menu/coverage hoặc tạo admission; positive insertion dùng synthetic modern proof rõ ràng không phải receipt.

Code cuối: projection SHA `2a18bf9732e955d0b77a26fa4c202374ad441a4e17400bff3fba4cf282e14832`; adapter SHA `144b35e7373e3d87d81ad98b3d8e1dc3e90da4a291a933dcea0fac0b6cae90f0`; test SHA được ghi từ file thật trong TEST_RESULTS.json. Không gọi provider hoặc GPU.

## 704 attempts: đo được gì và UNKNOWN gì

Locator cố định từ Q1: E1_053591 **538** + E1_024310 **166** = **704 physical attempts / 701 logical requests**. Có đủ 704 attempt files và manifests. Giữ **3 HTTP lỗi (2×502, 1×503), 3 retry và 3 usage unknown**, không gán usage lỗi bằng 0. [HISTORICAL_ATTEMPTS.csv](HISTORICAL_ATTEMPTS.csv) giữ request/call IDs, đường nguồn và SHA từng file. Không chọn cohort/query case mới.

**REPLAYED TOKEN COUNTERFACTUAL:** 704/704 frozen messages có literal payload/instructions/schema binding hợp lệ và local input-token count khớp frozen spec. Tokenizer/controller hiện hành dùng assets đã pin: tokenizer `0997f410…29b9f3`, chat template `af16f654…f6375`, local tokenizer fingerprint `a5172a82…e9343`. Dùng real Qwen/HF chat template, không synthetic tokenizer; không download asset. Có 147 source/role profile cache entries; 428 attempts có ít nhất một raw/hash-bound source, 276 không đủ bound source để thêm hint.

**UNKNOWN STRICT REPLAY:** cả 704 attempts thiếu modern visibility proof và bị frozen verifier hiện hành từ chối ở **`transport_fingerprint`**. [EVIDENCE_PRESERVATION.csv](EVIDENCE_PRESERVATION.csv) có 2.816 rows = 704 × 4 variants, tất cả UNKNOWN_FROZEN_BINDING; không phải 2.816 requests mới hay preservation passes. Không rewrite fingerprint/pins, không tái dựng current Engine state từ lịch sử cho bằng được. Nguyên nhân/tương thích transport ngoài Q2.3a được bàn giao như giới hạn.

Phép đo token dưới đây **tách riêng**: append-only hint vào copy literal frozen wire, giữ nguyên instructions/schema/excerpts/envelope và kiểm stripped wire bằng baseline. Không gọi strict adapter đó là thành công, không resume campaign, không suy verdict mới. Bảng token có 32 cells theo cohort/variant/format, mỗi cell giữ attempts, measured/UNKNOWN, p50/p95/max/tổng, profile-only và total input delta, instructions/schema diagnostic, short-ref overhead, CPU/wall. Chi tiết per-attempt JSONL tạo local và không commit.

## Token, repetition và retry/recovery

| Variant | JSON: tổng input delta /704 | Labelled text | Single-line | Shared query context | Rendered NONE |
|---|---:|---:|---:|---:|---:|
| PROFILE_NONE | 0 | 0 | 0 | 0 | đường baseline, không phải fallback |
| PROFILE_EXPLICIT | +45.186 | +26.452 | +25.365 | +45.186 | 359 |
| PROFILE_UNCERTAINTY | +60.616 | +37.477 | +35.345 | +60.616 | 356 |
| PROFILE_SELECTIVE | +45.186 | +26.452 | +25.365 | +45.186 | 359 |

Rendered NONE gồm thiếu raw binding và thiếu field đủ eligibility/bounds, không tính là tiết kiệm inference. SELECTIVE lịch sử chỉ thử safe explicit fallback vì runner không tự chế need-selection signals; active field selection/seen omission được kiểm bằng fixture riêng. Shared query format hiện bằng JSON vì request chỉ có current candidate; không có claims tiết kiệm multi-candidate hoặc context xuyên request.

E1_053591 explicit JSON total-input delta p50/p95/max **95/148/331**, tổng +44.469; labelled **60/80/205**, tổng +25.967; single-line **58/76/198**, tổng +24.894. E1_024310 explicit p50/p95 bằng 0 vì phần lớn không có profile; max JSON/labelled/summary **203/136/131**, tổng +717/+485/+471. [TOKEN_BENCHMARK.csv](TOKEN_BENCHMARK.csv) có toàn bộ phân bố và profile-only tokens; không lấy profile-only thay total input delta.

Đây là **thêm context**, không phải token savings so NONE. Labelled/summary ít token hơn JSON trong mẫu này, nhưng chưa chứng minh model hiểu đúng hơn. Instructions/schema mới không đổi; notice tính vào profile tokens. External response-schema grammar được đếm standalone diagnostic, không tự cộng vào local prompt count hoặc giả định provider billing. Short-ref overhead 0 vì chưa phát hành refs.

[REPETITION.csv](REPETITION.csv) ghi 834 source-scope observations, proxy **7.900 repeated literal tokens** trong physical excerpts/shared blocks. Đây là lexical repetition, không chứng minh cùng chủ thể hoặc có thể xóa khỏi evidence; không expand M2b.1 rồi giả làm text gửi lặp. Query/candidate profile chỉ một bản mỗi role/request; copies được ghi trong FIELD_UTILITY. Không share query qua các request.

[RETRY_OVERHEAD.csv](RETRY_OVERHEAD.csv) giữ 3 additional physical retries và **18.340 baseline local input tokens** của chúng, kèm counterfactual delta từng variant/format; chúng vẫn nằm trong tổng 704. [RECOVERY_OVERHEAD.csv](RECOVERY_OVERHEAD.csv) ghi **45 progress-warning frames**, không có tool/generation/batch repair trong lịch sử này. Feedback contextual token diagnostic tổng 5.491; phần instruction supplement lịch sử không tách được ghi UNKNOWN, không giả lập điều khiển recovery đã xảy ra. Bốn repair types vẫn được test bằng local fixtures.

## Utility và tài nguyên local

8 fixture độc lập bao phủ cùng tên khác năm, cùng năm khác court, cùng judge khác án, nested citation/decision under review, masked name, hearing khác decision date, conflict và hai candidate case gần giống có counterevidence. `utility_inputs.py` chỉ là source/need adapter; expected cues của tester chỉ dùng **sau projection**. Hash khóa trước chấm trong FIXTURE_FREEZE.json. Year-only source không được bịa tháng/ngày để extractor lấy được.

[FIELD_UTILITY.csv](FIELD_UTILITY.csv) có 256 rows: 8 fixtures × 4 variants × 2 candidate slots × 4 formats. Ba non-NONE variants cung cấp **19/20 distinguishing-field opportunities** ở compact JSON; một trường date thiếu đúng vì candidate chỉ có hearing date. Conflict neutral citations và court counterevidence được giữ; lexical candidate observation sets khác nhau không phải identity decision. Citation attribution, masked-name expansion và shared-judge ambiguity vẫn cần actual evidence. Không gọi 19/20 là precision, recall hoặc F1 của Review. [RENDER_EXAMPLES.json](RENDER_EXAMPLES.json) cho phép đọc các format trên nguồn tự tạo; không có model clarity score.

[PERFORMANCE.csv](PERFORMANCE.csv) đo 20 samples/cell, warmup, p50/p95/max/tổng CPU và wall cho projection/tokenizer/fit+provider; peak Python memory ở pass riêng, không trộn tracemalloc vào timing. Source indexing/extraction không tính là projection CPU. Windows CPU timer coarse; CPU median 0 không phải miễn phí. Rust/native allocations và whole-process RSS chưa đo.

| Variant | Fit+provider wall p50/p95 ms | Peak Python bytes |
|---|---:|---:|
| PROFILE_NONE | 2.127 / 2.463 | 44.249 |
| PROFILE_EXPLICIT | 11.081 / 13.221 | 98.462 |
| PROFILE_UNCERTAINTY | 11.896 / 13.951 | 95.150 |
| PROFILE_SELECTIVE | 4.149 / 4.419 | 44.249 |

Đây là một synthetic prepared wire, không provider latency/SLA. Selective nhanh ở fixture này vì mọi explicit field đã visible và section bị bỏ, không được suy nhanh hơn mọi request. [FIXTURE_EVIDENCE_PRESERVATION.csv](FIXTURE_EVIDENCE_PRESERVATION.csv): explicit/uncertainty selected khi đủ budget, tight cap giữ baseline NONE; selective fully-seen → empty. Final mandatory evidence changes **0**, profile-created receipts/requests **0** trong local tests; lịch sử strict replay vẫn UNKNOWN, không nhập vào mẫu số pass này.

## Tái hiện và nghiệm thu phạm vi

Chạy từ checkout nhánh `codex/review-quality`. `<PYTHON>` là repo `.venv/Scripts/python.exe`, `<MAIN_ROOT>` là checkout chứa đúng asset/corpus lịch sử đã kiểm. Đây chỉ là lệnh local read-only/fixture, không dùng campaign CLI hoặc default tới provider. Giữ thứ tự để accounting được bổ sung hashes/UNKNOWN đúng. Không sửa frozen spec để chạy qua verifier.

```powershell
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_3a/verify_delivery.py
& <PYTHON> -B -m unittest pipeline_v2.reviews.cm4_quality_q2_3a.test_prototype -v
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_3a/historical_benchmark.py --main-root <MAIN_ROOT>
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_3a/legacy_adapter_probe.py --main-root <MAIN_ROOT>
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_3a/recovery_diagnostics.py --main-root <MAIN_ROOT>
& <PYTHON> -B pipeline_v2/reviews/cm4_quality_q2_3a/utility_benchmark.py --main-root <MAIN_ROOT>
```

Thay placeholder bằng đường dẫn trích dẫn đúng PowerShell. Regression gồm sáu modules có prefix `pipeline_v2.experiments.context_manager_v2.tests.` trong TEST_RESULTS.json, dùng cùng `-B -m unittest`. Verify delivery phải chạy trước khi tạo lại timing khác; hashes kiểm đúng bytes, không chứng minh quality. Raw history/body/corpus và per-attempt token detail không commit; giữ source locators/hashes để tái hiện.

Main đã review diff và giới hạn dữ liệu, kiểm production digests/base, sentinel/lifecycle tests, benchmark và cập nhật CM4_CURRENT. Không có blocker code/test local. **Blocker của full historical replay là frozen transport binding; production utility/field approval và model quality vẫn chưa đánh giá.** [Q2_3B_INTEGRATION_PROPOSAL.md](Q2_3B_INTEGRATION_PROPOSAL.md) nêu cụ thể file production có thể phải sửa, rủi ro và gates khi có nhiệm vụ riêng. Không triển khai Q2.3b. **Dừng sau Q2.3a.**
