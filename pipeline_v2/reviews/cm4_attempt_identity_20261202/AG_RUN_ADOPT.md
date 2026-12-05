# AG chạy tiếp từ checkpoint142 — 02/12/2026

Phạm vi: deploy CPU runtime đã sửa, upload gói điều phối mới, submit **một lần** rồi collect saved call. Dùng lại phần pipeline đã chạy và kết quả GPU đã trả về. Codex chuẩn bị code, kiểm local và RPC chỉ đọc; AG/user thực hiện deploy/upload/submit/inference theo phân công hiện hành.

| Mục | Giá trị |
|---|---|
| Package | `G:\Git\coliee-case-retrieval\cache\cm4-prepared\8f4baea773dfe2c99997fba6-1033aadb6851` |
| Control bundle | `696b5e6b7328ac4480567c2d` |
| Control manifest SHA | `696b5e6b7328ac4480567c2d31747f12fb430e5ef64bc5925fed0705a9f47ae6` |
| Stage | `paid-run-adopt` |
| Target run | `cpu-survey-053591-B-continue-20261202-01` |
| Execution bundle giữ nguyên | `6920525583f690949cdc44a9` |
| Checkpoint nguồn | gen142, SHA `0bc54049e7c0693324eb59f31f51d9414dfb92c508cf1bc7945f04f6e3b48743` |
| CPU call cũ đã terminal | `fc-01M8TXPTT6X3YX76TCZ5HWPTCS` |
| GPU call đã trả kết quả | `fc-01M8TYQVXFN6WXT4GFC0TSMAD4` — 6.778 input /116 output tokens |
| Trần lượt mới | 968 controller /5 embedding /6 reranker |
| Upload | 5 files,26.661.741 byte; overlay1.392.640 byte; archive upload0 |

Đây là gói control mới để tiếp quản run đã có paid state. Execution692, cloud spec/profile/header, baseline95, helpers18+18 và toàn bộ old grants/fences giữ nguyên. Không chạy lại survey hoặc nhập lại checkpoint95. Không chạy `AG_RUN_RETRY.md`: điều kiện target chưa có state trong runbook đó đã hết hiệu lực.

## 1. Kiểm gate và gói

```powershell
Set-Location 'G:\Git\coliee-case-retrieval'
$ErrorActionPreference = 'Stop'
$env:MODAL_PROFILE = 'vanmmm400'
$env:MODAL_ENVIRONMENT = 'main'
$packagePath = 'G:\Git\coliee-case-retrieval\cache\cm4-prepared\8f4baea773dfe2c99997fba6-1033aadb6851'

$gatePath = 'G:\Git\coliee-case-retrieval\pipeline_v2\reviews\cm4_attempt_identity_20261202\actual_paid_recovery.json'
$gate = Get-Content -LiteralPath $gatePath -Raw | ConvertFrom-Json
if ($gate.status -ne 'PASS_ACTUAL_PAID_RECEIPT_REAL_ENGINE' -or $gate.source_tip.ordinal -ne 142 -or $gate.source_tip.sha256 -ne '0bc54049e7c0693324eb59f31f51d9414dfb92c508cf1bc7945f04f6e3b48743' -or $gate.same_call_id -ne 'fc-01M8TYQVXFN6WXT4GFC0TSMAD4' -or $gate.new_model_calls -ne 0 -or -not $gate.action_executed_once -or -not $gate.historical_unknown95_preserved) { throw 'Paid-receipt gate differs; stop.' }
$plan = Get-Content -LiteralPath (Join-Path $packagePath 'plan.json') -Raw | ConvertFrom-Json
if ($plan.manifest_sha256 -ne '696b5e6b7328ac4480567c2d31747f12fb430e5ef64bc5925fed0705a9f47ae6' -or $plan.stage -ne 'paid-run-adopt' -or $plan.max_new_controller_calls -ne 968) { throw 'Wrong package; stop.' }

.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff inspect --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Inspect failed; stop.' }
```

Actual gate dùng checkpoint thật, real Engine/tokenizer và raw đã tải từ saved GPU call. Sau settle,141 requests/140 actions; prefix563 events giữ nguyên; recovery lại không thực thi action lần hai. Đây là kiểm local, chưa chứng minh full cloud runtime hoặc chất lượng COLIEE.

## 2. Preflight chỉ đọc

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff preflight --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed; preserve grants and stop.' }
```

Kiểm exact gen142/seal, old CPU call terminal và taskchain finished, CPU idle, old owner/grants nguyên vẹn, adoption fence chưa dùng; đọc saved GPU result và so cả nội dung/hash. Không tạo inference mới. Chạy lại preflight ngay trước deploy vì remote state có thể đổi. Nếu fence đã có, kiểm saved submission/call; không tự clear fence hoặc submit thêm.

## 3. Deploy CPU đúng module và upload

```powershell
.\.venv\Scripts\modal.exe deploy -m pipeline_v2.deployments.modal_cm4_runtime.app
if ($LASTEXITCODE -ne 0) { throw 'CPU deploy failed; do not submit.' }

.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff upload --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Upload failed; preserve receipts and stop.' }
```

Không dùng file-path deploy. Gói control upload5 files theo inventory; reuse base archive12.428.840.960 byte và old execution692 đã có trên Volume. File remote có sẵn phải khớp hash; không force overwrite. Giữ model, helper deployments, corpus, snapshot và caps.

## 4. Submit đúng một lần

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff submit --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Admission may exist; do not resubmit. Inspect saved receipts.' }
```

Admission được lưu trước spawn; call mới ở `execution/submission.json` của package này. Có admission nhưng thiếu call ID thì không gửi lại. Server xác minh predecessor trước/sau claim; fixed adoption fence theo run ngăn gói hoặc input khác tiếp quản thêm lần nữa. Giữ toàn bộ old locks.

Runtime mới restore execution692 tại original paths, dùng ledger/spec/baseline95 cũ và append checkpoint binding692. Worker nhận lại đúng GPU request141 trước khi chuẩn bị lượt mới. Input restart với hậu tố attempt hợp lệ được so theo base cùng call/config; vẫn kiểm predecessor terminal cùng app và giữ raw IDs.

## 5. Collect saved call mới

```powershell
.\.venv\Scripts\python.exe -m pipeline_v2.experiments.cm4_modal_runtime.handoff collect --package $packagePath
if ($LASTEXITCODE -ne 0) { throw 'Collect failed; inspect the same saved call and retain receipts. Do not resubmit.' }
```

Không collect CPU call cũ để chờ hồi sinh. Nếu local collect bị ngắt, chạy lại **collect** trên package này; không lặp submit. Không đặt deadline tổng cho saved call. Same-input CPU restart được tiếp tục tip mới của adoption; saved terminal result được trả lại mà không chạy native runtime lần hai.

## Kết quả AG cần trả

- Deployment version/module, saved CPU call mới, admission/submission/result paths và phase/status hoặc traceback.
- Control bundle696b, execution bundle692, `adoption_lineage`, checkpoint tip và thông tin recover GPU141. Phân biệt token đã generate trước adoption với provider admission mới.
- Cumulative usage từ đầu; `native_new_delta_scope` vẫn tính từ baseline95; `adoption_delta` tính từ snapshot141 admissions trước settle. Giữ unknown95/reserve1.904 input+1.024 output, không coi missing usage hoặc lần fail là tiết kiệm. Chỉ còn968 controller admissions,5 embedding,6 reranker; execution scope1014 là phạm vi cũ tính từ95, không phải1014 lượt mới.
- Báo cả token/request/CPU-provider-transport latency của failure và retry nếu biết; tách phần unknown. Chỉ đánh giá chất lượng retrieval khi có kết quả thật.

Không đổi run ID/bundle/caps/old state, tạo abandonment mới hoặc mở thêm case. Khi lỗi, giữ nguyên receipt/checkpoint/fences và báo evidence để xử lý tiếp.

[Báo cáo và kiểm thử](REPORT.md).
