# AG — P0 prompt citation_v2, giữ native

**Checkpoint mới: P0 v2 đã complete 37/37; không chạy lại các lệnh dưới hoặc mở native.** Xem [audit kết quả và đề xuất P1](../cm4_citation_v2_results_20261126/REPORT.md). Hiện chưa có namespace/lệnh inference P1 mới. Phần dưới lưu để truy vết protocol đã dùng.

V1 đã complete 74 responses; native chưa chạy vì semantic acceptance chưa đạt. [Report](REPORT.md). Không sửa namespace `cache/cm4-citation-p0-loaderfix-20261126`; không chạy tiếp native v1. V2 chỉ là prompt thử nghiệm, không thay contract/native runtime.

Namespace mới: `cache/cm4-citation-p0-v2-20261126`. 37 new calls, mỗi historical decision một call; dùng lại 74 sealed responses v1/legacy để đối chiếu, không resend comparator. Gold/annotations/old responses không cấp vào payload model. Những ca disputed giữ chưa xác định.

## Kiểm pin rồi smoke

AG đã xác minh profile aitestvip1 và deployment trước P0 v1. Kiểm metadata vẫn khớp controller function ID/model/revision/vLLM trong plan mới; không đổi model/cap/deploy. Không dùng GPU inference như cách kiểm pin.

```powershell
Set-Location G:\Git\coliee-case-retrieval
.venv/Scripts/python.exe -m modal profile current
.venv/Scripts/python.exe -c "from pipeline_v2.agent_harness.modal_qwen import _load_qwen, MODAL_FUNCTION_ID; _load_qwen(); print(MODAL_FUNCTION_ID)"

$probeRun = 'cache/cm4-citation-p0-v2-20261126'
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli inspect --run-dir $probeRun
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli run --run-dir $probeRun --limit 4
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli inspect --run-dir $probeRun
```

Bốn calls đầu là bốn ca v2, không phải hai cặp baseline/v2. Kiểm full JSON, refs, finish_reason, receipt/model pin, input token parity, output usage/latency. Nếu hợp lệ, chạy 33 calls còn lại; runner bỏ qua success đã có:

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli run --run-dir $probeRun
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli inspect --run-dir $probeRun
```

Invalid/failure/unknown dừng trước call tiếp; giữ admission/receipt/raw reply, không xóa để gửi lại. Pending Modal tiếp tục poll cùng call, không cố định deadline host. Không thay prompt/cap trong arm đã pin.

## Đối chiếu sau run

Đọc comparator lịch sử bằng chế độ chỉ đọc, không resume bằng code mới:

```powershell
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli inspect --run-dir cache/cm4-citation-p0-loaderfix-20261126 --allow-code-drift
```

So từng case v2 với v1/legacy theo case ID + evidence/schema hashes. Báo labels/refs/reason, schema/token/call/latency cả lỗi và unknown; chi phí comparator đã tiêu 158.226 input + 14.641 output token tách 37 calls mới. Không gọi positive-count shift là false-positive metric.

- 5 Q58: negative controls đã adjudicate; báo kết quả riêng, đúng source scope.
- Q52: không khẳng định B [78] chứa nội dung A khi excerpt không có.
- Q47/Q19: không bịa Mosley/reporter từ ngoài B excerpt.
- Q22 và quote chains/Q49: phân biệt nguồn C mà B dẫn với B itself; không cấm B chỉ vì có quote C.
- Q19_059569, Q34_008851, Q38_020605, Q40_008851: theo dõi strong links và khả năng abstain; binary labels vẫn null.

Giữ báo cáo semantic/factual reasoning tách khỏi benchmark gold cấp case. Chưa có adjudicated positives thì ghi thiếu positive acceptance, không suy thắng từ việc ít chọn hơn. Không tự mở native 290 pairs hoặc sửa runtime sau khi nhìn một output đẹp; lưu kết quả để quyết định bước kế theo gate của kế hoạch.

## Nếu phải prepare mới

Code binding/pin/path khác thì namespace mới, không sửa plan seal. Comparator phải complete, hợp lệ và cùng pin:

```powershell
$probeRun = 'cache/cm4-citation-p0-v2-' + (Get-Date -Format 'yyyyMMdd-HHmmssfff')
.venv/Scripts/python.exe -m pipeline_v2.experiments.cm4_citation_probe.cli prepare --run-dir $probeRun --citation-prompt citation_v2 --reference-run cache/cm4-citation-p0-loaderfix-20261126
```

Nếu controller pin khác, không tự đổi sang model/deployment khác để tiếp tục phép so; xử lý binding trước prepare. Không sửa gold, sources hay results đã seal.
