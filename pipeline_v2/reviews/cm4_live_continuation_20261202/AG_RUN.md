# AG chạy tiếp pipeline thật từ B gen412

**Cập nhật sau collect:** AG báo call `fc-01M8TQHZE99JFWHC7FEZ6AZ0HD` đã terminal failure ở source contract audit trước provider; `collect-failure-0001.json` giữ nguyên. Không collect lại như call pending, không submit lại gói này. Runtime audit đã được sửa thứ tự đọc helper; xem [hậu kiểm mới](../cm4_source_contract_order_20261202/REPORT.md). Hai successor fences theo AG đã claim, cần giữ nguyên. Gói9f37 không chứa runtime fix mới.

**DỪNG CHẠY LẠI RUNBOOK NÀY:** gói9f37 đã admitted dưới call `fc-01M8TQHZE99JFWHC7FEZ6AZ0HD`; AG báo CPU startup crash-loop vì lệnh deploy file ở bước3 đăng ký sai module `app`. Lệnh đúng cho deployment package là `modal deploy -m pipeline_v2.deployments.modal_cm4_runtime.app`. Không sửa sealed package/admission hoặc submit lần nữa. Các bước bên dưới lưu lịch sử lệnh đã giao; xem [hậu kiểm và hướng xử lý](../cm4_deploy_module_incident_20261202/REPORT.md) trước mọi deploy/cancel/replacement. Quyền bỏ generation95 không tự cấp quyền hủy/thay CPU call này.

User đã trả lời **“Cho luot moi”**: bỏ nhận kết quả generation95, cho generation mới trong allowance còn lại; giữ unknown/reservation/chi phí95, không replay action đã hoàn tất. Codex chuẩn bị và kiểm local; **AG/user thực hiện các lệnh cloud dưới đây**.

| Mục | Giá trị |
|---|---|
| Package | `G:\Git\coliee-case-retrieval\cache\cm4-prepared\a2c06ca12d4870c03e123e63-652d3e13ec68` |
| Bundle | `9f37d217d486b4e9791a5a5a` |
| Manifest SHA | `9f37d217d486b4e9791a5a5ace7bf769910597e48a479d1e726dc9e47e1e58f0` |
| Stage / child | `live-checkpoint` / `cpu-survey-053591-B-continue-20261202-01` |
| Lượt mới tối đa | 1.014 controller / 5 embedding / 6 reranker, giữ cumulative caps |
| Upload | 5 file, 21.223.135 byte; overlay 1.351.680 byte; base12.428.840.960 byte dùng bản remote có sẵn |
| Account | profile/workspace `vanmmm400`, environment `main` |

Không dùng bundle3563 trước sửa binding, gói5bde CPU rehearsal hoặc old `sbr2` submit. Không đổi namespace để vượt grant hoặc chỉnh sealed package. Code thay đổi sau prepare sẽ làm inspect từ chối. Các lệnh dưới đây dừng ngay khi native command lỗi.

## 1. Kiểm local và gate trên đúng bundle

```powershell
Set-Location 'G:\Git\coliee-case-retrieval'
$ErrorActionPreference = 'Stop'
$env:MODAL_PROFILE = 'vanmmm400'
$env:MODAL_ENVIRONMENT = 'main'
$packagePath = 'G:\Git\coliee-case-retrieval\cache\cm4-prepared\a2c06ca12d4870c03e123e63-652d3e13ec68'

$gatePath = 'G:\Git\coliee-case-retrieval\pipeline_v2\reviews\cm4_live_continuation_20261202\actual_approved_prefix_9f37d217d486.json'
$gate = Get-Content -LiteralPath $gatePath -Raw | ConvertFrom-Json
if ($gate.status -ne 'PASS_APPROVED_ACTUAL_PREFIX_REAL_WORKER' -or $gate.manifest_sha256 -ne '9f37d217d486b4e9791a5a5ace7bf769910597e48a479d1e726dc9e47e1e58f0' -or $gate.new_provider_calls -ne 0 -or $gate.local_admission_ordinal -ne 96) { throw 'Actual-prefix gate không khớp gói; không chạy cloud.' }

.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff inspect --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; stop.' }
```

Gate local dùng source thật, real Engine/tokenizer/cache và delta restore. Request96 chỉ admitted trong thư mục tạm, **không gửi provider hoặc dùng làm cloud state**. Child cloud tự nhập source đã pin và chạy bootstrap hợp lệ. Không cần AG chạy lại bài gate nếu artifact/hash vẫn khớp.

## 2. Preflight chỉ đọc

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff preflight --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Remote preflight failed; preserve owner/grants and stop.' }
```

Phải đúng retained global owner B và cả năm giá trị owner/grant/fence nguồn, child run chưa có state, successor grant mới chưa dùng, CPU idle và function ID đúng. Không clear/reset owner hoặc grant để vượt preflight. CPU service kiểm source tip/contract sau restore trước mở provider gate.

## 3. Deploy CPU rồi upload inventory

```powershell
.\.venv\Scripts\modal.exe deploy pipeline_v2/deployments/modal_cm4_runtime/app.py
if ($LASTEXITCODE -ne 0) { throw 'CPU deploy failed; do not submit.' }

.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff upload --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Upload failed; preserve execution journal and stop.' }
```

Chỉ CPU runtime; giữ model/GPU/helper deployments, snapshot/corpus/reranker và limits. Upload không force overwrite và không upload lại base tar; file remote đã có phải khớp hash/bytes.

## 4. Submit đúng một lần

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff submit --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Submission may be unknown; preserve admission. Never submit again.' }
```

`execution/admission.json` được lưu trước spawn; `execution/submission.json` giữ call ID nếu nhận được. Admission tồn tại mà thiếu call ID vẫn là unknown. Quyền bỏ generation95 **không** cho tự abandon/resend bất kỳ generation hoặc CPU submit mới nào khác.

## 5. Collect cùng saved call

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff collect --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Collect failed; retain receipt and inspect this same call. Do not resubmit.' }
```

Giữ polling cùng call, không đặt deadline host tổng hoặc tạo call thay thế. Worker Modal restart dùng same input và checkpoint/baseline ban đầu. Saved terminal result được trả lại mà không chạy model lại. Owner vẫn giữ vì cost95 còn unknown; không tự giải phóng sau collect.

## Báo cáo sau run

Trả `execution/submission.json`, `execution/result.json` và mọi `collect-failure-*.json`; báo call ID, status/error, semantic completion/prediction và remaining allowance. Kiểm `live_checkpoint.source_usage` vẫn95/94, helpers carry18+18, request95 không có action, `historical_unknowns_preserved=true`, reservation và mọi retry/failure costs giữ. Báo `campaign_known_cost_floor` tích lũy và `new_delta`/`new_known_cost_floor` phát sinh riêng; tổng cost vẫn có thể unknown do95.

Chỉ evaluate/compare khi có kết quả thật. Protocol PASS hoặc interrupted/partial không chứng minh cải thiện COLIEE. Không tự đổi code/model/allowance, tạo run khác hoặc thực hiện thêm án trong lần giao này. [Báo cáo chuẩn bị](REPORT_APPROVED.md), [runbook chung](../../docs/CM4_AG_RUNBOOK.md).
