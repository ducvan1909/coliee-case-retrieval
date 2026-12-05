# AG — P1 bổ sung evidence, giữ prompt v2

**Run này đã dừng ở 10/37: 9 success + 1 duplicate-ref invalid. Không chạy lại lệnh `run` trên namespace này.** Đã chuẩn bị [continuation chỉ 27 ca chưa gửi](../cm4_citation_p1_recovery_20261126/AG_RUN.md), policy định dạng mới, giữ raw invalid cũ và không retry10. Phần dưới là protocol/lệnh lịch sử.

Checkpoint smoke đã xong: [4/4 protocol PASS](SMOKE4.md). Tiếp tục **33 calls còn lại** bằng lệnh `run` không `--limit` trên cùng `$p1Run`; không cần prepare lại hay gửi lại bốn success. Native vẫn giữ chưa chạy. Phần pre-run/smoke dưới đây giữ để truy vết.

Chỉ chạy package P1 mới, **chưa chạy native 290 pairs**. [Chính sách](../../docs/plan/CM4_CITATION_P1_EVIDENCE_20261126.md), [report](REPORT.md). Namespace đã prepare: `cache/cm4-citation-p1-context-20261126`, 37 initial calls mới, không generate lại 111 calls cũ. Codex chỉ kiểm local; inference/deploy vẫn do AG/người dùng.

## Kiểm pin và smoke

Đối chiếu profile/deployment/model/revision/vLLM với `plan.json` trước run. Nếu không khớp, dừng xử lý pin; không tự đổi model, cap, prompt hoặc sửa seal. Loader vẫn kiểm `generate.hydrate().object_id` theo function ID trong plan.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -c "from pipeline_v2.agent_harness.modal_qwen import _load_qwen, MODAL_FUNCTION_ID; _load_qwen(); print(MODAL_FUNCTION_ID)"

$p1Run = 'cache/cm4-citation-p1-context-20261126'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli inspect --run-dir $p1Run
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli run --run-dir $p1Run --limit 4
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli inspect --run-dir $p1Run
```

Expect trước run: 37 planned, 0 finished/unresolved admissions, `context_unfit=[]`, code binding khớp. Bốn calls đầu là bốn packet P1 theo thứ tự đã freeze, gồm packet input lớn nhất; không phải bốn cặp hai arm. Kiểm receipt/model pin, raw JSON, schema/refs, finish_reason, exact input-token parity và usage/latency. Không dùng truncated JSON để chốt.

Nếu smoke hợp lệ, chạy 33 calls còn lại; bốn success được bỏ qua:

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli run --run-dir $p1Run
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli inspect --run-dir $p1Run
```

Runner dừng khi invalid/failure/unknown và giữ admission/result/receipt/raw reply. Không tự retry, không xóa admission để gửi lại. Pending tiếp tục poll cùng Modal call, `wait_seconds=None`; không thêm host deadline hoặc deploy lại worker. Nếu đã có admission chưa result, kiểm call gốc thay vì resend.

## Đối chiếu P1 với P0 v2

```powershell
$p1Report = 'pipeline_v2/reviews/cm4_citation_p1_20261126/result-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff') + '.json'
.venv/Scripts/python.exe pipeline_v2/reviews/cm4_citation_p1_20261126/analyze_results.py --run-dir $p1Run --out $p1Report
```

Script kiểm seals/protocol và tổng hợp costs/label shifts, **không tự chấm semantic**. Gold/annotations chỉ được đọc ở analysis này, không được cấp vào payload model. So từng case với P0 v2 cũ cùng prompt; instructions/model/cap không đổi, schema enum refs tăng theo evidence mới.

- Báo factual/attribution có căn cứ từ refs nào, nhất là Q19/Q52/Q56 và Q08/Q57/Q21. Đọc `evidence.json` để phân biệt original vs bổ sung, và biết phần chưa tìm thấy/chưa mở.
- Q58 `cites_other` và `unresolved` đều not_select ở binary; vẫn giữ uncertainty/partial riêng. Không ép unresolved thành different.
- Bốn strong links và 32 ca chưa adjudicate binary tiếp tục giữ null; số positives giảm không tự chứng minh cải thiện F1.
- `missing_native_required_B_refs` là check riêng. Ngay cả khi danh sách này rỗng, bound scope/readiness chưa được đánh giá; không import raw P1 outputs thành native edges hoặc tự nới validator.
- So lỗi trên phần evidence **đã thực sự được giao ở P1**. B trích C không tự loại B; cần xác định A đang dẫn nguồn nào. Nếu context đủ mà model vẫn nối sai, ghi thất bại suy luận thay vì viết prompt v3 trong arm đã pin.

Input P1 dự kiến **179.480 token**, tăng **85.123** so với P0 v2. Output mẫu tối đa 371 token nhưng đây không phải output model. Báo chi phí mới và 111 calls cũ (252.583 input/20.989 output) riêng; gồm mọi failure/unknown/repair nếu có, không gọi dừng sớm là tiết kiệm. Chưa có authorization tự chạy multi-query, đổi model hay mở native sau khi một output tốt.

## Prepare namespace mới nếu binding đổi

```powershell
$p1Run = 'cache/cm4-citation-p1-context-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_p1.cli prepare --run-dir $p1Run --reference-run cache/cm4-citation-p0-v2-20261126
```

Giữ policy ±1200 và cả cohort. Context_unfit thì không chạy; không bỏ ca, cắt evidence hay nâng cap trong arm. Namespace/reference/raw sources đã khóa không sửa tay. Không fake historical received/exposure: P1 là offline evidence ablation, không kiểm native tự chọn/đọc đúng nguồn.
