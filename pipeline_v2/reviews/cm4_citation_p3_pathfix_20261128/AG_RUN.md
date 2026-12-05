# AG — chạy P3 sau sửa MAX_PATH, 28/11/2026

> **Đã thực thi: `cache/p3c3` terminal failure tại controller68 (`finish_reason=length`), không chạy lại lệnh run bên dưới.** Tokenizer/encoding/MAX_PATH đã qua, actual embedding/reranker và 5 citation decisions đã chạy. [Audit actual và bước tiếp](../cm4_citation_p3_actual_20261128/REPORT.md). Chưa có namespace/lệnh provider mới; không recover/resend run này.

Chạy namespace **`cache/p3c3`**, đã prepare và execution-ready: một job `065831.txt`, chỉ `citation_native_v2`, hiện 0 admissions. Không prepare lại namespace này. Hai namespace dài trước đã lỗi: giữ nguyên receipts, không run/recover/resend chúng. [Report](REPORT.md), [pre-run validation](validation.json).

Run mới **bắt đầu survey lại**, không import checkpoint cũ. Còn 132 controller requests/actions, 15 embedding requests, 8 reranker batches; retry 0. Tổng usage hai lần trước + trần mới không tăng cap request/token ban đầu. Nếu hết cap thì báo partial, không nâng cap hoặc tạo thêm run. P2 reasoning risk đã được chấp nhận; không sửa prompt/model/semantic hoặc chạy baseline/full cohort.

## Kiểm read-only trước khi gửi

Tại `G:\Git\coliee-case-retrieval`, dùng profile `aitestvip1`; kiểm deployment/pins còn khớp spec đã seal: controller `fu-sCh7xIUzGXV26SRHi0gRBi`, reranker `fu-iyM7JdEhLXeZ7H2d7LqDN9`, embedder `fu-kux9tS4zahyx6OgQXrhfN5`; Qdrant collection `coliee_m3_full_ef2f4d6950a5b9fd` ready. Không deploy/đổi pin khi mismatch. Giữ checkout/path hiện tại; guard sẽ chặn nếu di chuyển vào root quá dài.

```powershell
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.reviews.cm4_citation_p3_pathfix_20261128.validate
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/p3c3
```

Validator chỉ dùng **trước run đầu**, có assertion 0 admissions. Sau khi chạy, dùng inspect/receipts, không coi assertion này là lỗi model.

## Gọi provider một job

```powershell
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli run --run-dir cache/p3c3 --limit 1
.venv/Scripts/python.exe -X utf8 -m pipeline_v2.experiments.cm4_citation_p3.cli inspect --run-dir cache/p3c3
```

Chờ cùng process/call, không fixed host GPU deadline, không kill rồi resend. Có thể chạy nền như trước; inspect khi process kết thúc. Failure/unknown/partial giữ nguyên admissions/results và báo lại; không tự retry, recover terminal hoặc mở namespace khác.

## Báo kết quả

- Request/action/status/stop detail; survey byte coverage, prediction/unresolved/citation decisions và native final/safe-to-resume. Không coi partial hoặc prediction rỗng là full completion.
- Controller schema/parity/finish và cả malformed usage; embedding/reranker admission/submission/results; xác nhận diagnostic và reservation thực ghi được. Reranker GPU thật chưa được kiểm trong local test.
- Token/provider/transport latency, unknown counters và call IDs theo component cho cả run lỗi. Tổng lịch sử hiện có **68 controller + 1 embedding + 0 reranker**, **376.718 input / 13.809 output**, latency controller-provider + embedding-client-RPC **1.971.926,445710 ms**. Cộng run mới vào số này, không bỏ các lần fail và không dedup theo request ID giữa namespaces.
- Giữ source/hash/offsets, không sửa frozen snapshot hoặc historical receipts. Không inference/deploy thêm ngoài job/caps đã giao.
