# AG chạy một lần retry từ B gen412 — 02/12/2026

> **Dừng dùng runbook này cho lượt mới.** Retry692 đã chạy tới paid checkpoint142 rồi terminal sau preemption. Điều kiện target chưa có state bên dưới là thông tin lịch sử. Tiếp tục bằng [AG_RUN_ADOPT](../cm4_attempt_identity_20261202/AG_RUN_ADOPT.md); không lặp submit692 hoặc xóa fences. Nội dung còn lại giữ để audit lần chạy cũ.

User giao “làm đi để chạy”. Dùng **gói mới có runtime fix** và stage retry có kiểm predecessor; không chạy lại old submit hoặc xóa old fence. AG/user thực hiện deploy/upload/submit; Codex đã chuẩn bị và kiểm local/read-only.

| Mục | Giá trị |
|---|---|
| Package | `G:\Git\coliee-case-retrieval\cache\cm4-prepared\d70f011579431138b3a0f56b-887cc9818145` |
| Bundle | `6920525583f690949cdc44a9` |
| Manifest SHA | `6920525583f690949cdc44a9fe045517d99e10922f1359d14e00cbc8e402460c` |
| Stage | `live-checkpoint-retry` |
| Target | `cpu-survey-053591-B-continue-20261202-01` |
| Source | B-resume gen412,95 admissions94 actions; helper18+18 |
| Trần lượt mới | 1.014 controller /5 embedding /6 reranker |
| Upload |5 files,23.223.476 byte; overlay1.372.160 byte; không upload lại base12.428.840.960 byte |
| Predecessor đã thất bại | `fc-01M8TQHZE99JFWHC7FEZ6AZ0HD` |

Target ID giữ nguyên vì đã xác minh target state chưa tồn tại. Retry dùng once fence mới cố định theo predecessor call, giữ nguyên cả5 source owner/grants và2 old successor fences. Không reset quota/cache/cost hoặc chạy lại survey. Unknown/reservation generation95 vẫn giữ.

## 1. Kiểm gate và gói

```powershell
Set-Location 'G:\Git\coliee-case-retrieval'
$ErrorActionPreference = 'Stop'
$env:MODAL_PROFILE = 'vanmmm400'
$env:MODAL_ENVIRONMENT = 'main'
$packagePath = 'G:\Git\coliee-case-retrieval\cache\cm4-prepared\d70f011579431138b3a0f56b-887cc9818145'

$gatePath = 'G:\Git\coliee-case-retrieval\pipeline_v2\reviews\cm4_live_continuation_20261202\actual_approved_prefix_6920525583f6.json'
$gate = Get-Content -LiteralPath $gatePath -Raw | ConvertFrom-Json
if ($gate.status -ne 'PASS_APPROVED_ACTUAL_PREFIX_REAL_WORKER' -or $gate.manifest_sha256 -ne '6920525583f690949cdc44a9fe045517d99e10922f1359d14e00cbc8e402460c' -or $gate.new_provider_calls -ne 0 -or $gate.local_admission_ordinal -ne 96) { throw 'Actual-prefix gate chưa đạt hoặc không đúng bundle; không chạy cloud.' }

.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff inspect --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; stop.' }
```

Gate dùng Engine/tokenizer/cache/source thật và delta restore; request96 chỉ admitted trong thư mục tạm, không gửi provider. Không đưa state test đó lên Volume. Child cloud tự nhập source hợp lệ. Không cần chạy lại gate nếu artifact/hash còn khớp.

## 2. Preflight chỉ đọc

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff preflight --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; preserve all owner/grants and stop.' }
```

Preflight kiểm predecessor call terminal đúng source-audit failure, taskchain đã finished, old grants còn đúng, target path thực sự vắng, retry fence chưa dùng, CPU idle và account/environment/function ID đúng. Codex đã kiểm read-only PASS ở thời điểm chuẩn bị; AG vẫn chạy lại bước này vì trạng thái có thể đổi.

## 3. Deploy đúng module, upload đúng inventory

```powershell
.\.venv\Scripts\modal.exe deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU deploy failed; do not submit.' }

.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff upload --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Upload failed; preserve receipts and stop.' }
```

Chỉ CPU runtime. Không đổi model/helper deployment, reranker, corpus/snapshot/caps. Không dùng file-path deploy `.../app.py` hoặc bundle9f37 vì thiếu bản sửa runtime. File remote đã có phải khớp hash; không force overwrite.

## 4. Submit đúng một lần

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff submit --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Submission may be unknown; preserve admission and never submit again.' }
```

Server kiểm lại predecessor/target trước và sau claim. `execution/admission.json` lưu trước spawn; saved call ở `execution/submission.json`. Nếu có admission nhưng thiếu call ID, không tự gửi lại. Code đổi hoặc bundle khác cũng không được thêm lượt retry qua cùng fixed once fence.

## 5. Collect chính saved call mới

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff collect --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Collect failed; retain receipt and inspect the same saved call. Do not resubmit.' }
```

Không collect old terminal call để chờ nó chạy lại. Nếu worker mới preempt, same-input restart phục hồi checkpoint mới và original baseline95; không chuyển sang input khác. Chỉ báo khi chuyển pha đáng kể, lỗi hoặc kết quả cuối; không cần nhịp10phút cố định. Không đặt host deadline tổng cho cùng call.

## Đầu ra AG cần báo

Call mới và submission/result path; status/error; `retry_lineage` gắn predecessor đúng; source usage95/94, helpers đã carry18+18, remaining allowance và unknown95 vẫn giữ. Phân biệt campaign known floor với new delta, báo cả failure/unknown/retry và CPU/provider/transport latency khi có, không tính missing usage thành0.

Giữ mọi old grants/fences và retry grant sau run. Owner vẫn có thể giữ để audit vì cost95 unknown; không tự clear. Nếu có lỗi, trả đầy đủ receipt/traceback/phase và bounded contract diff paths nếu được ghi, không đổi code/run ID/caps hoặc thực hiện thêm án. Chỉ evaluate/compare khi có kết quả thật; test protocol không chứng minh chất lượng COLIEE.

[Báo cáo chuẩn bị và evidence](REPORT_RETRY.md).
