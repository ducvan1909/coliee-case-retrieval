# AG: replay reranker 4B/8B cho query case 016438

## Phạm vi và điều kiện

Người dùng yêu cầu chuẩn bị kiểm tra liệu 4B/8B có đưa các candidate case gold bị mất vào shortlist hay không. Codex chuẩn bị và kiểm local; AG/người dùng chạy inference. Gói độc lập với campaign đang vận hành; không resume, sửa pins hoặc ghi vào `selected10-evidencefix-20261213`.

Đọc [CM4 hiện hành](../../docs/CM4_CURRENT.md), [runbook](../../docs/CM4_AG_RUNBOOK.md) để đối chiếu môi trường, và bắt buộc thực hiện [quy trình giám sát AG](../../docs/CM4_AG_MONITORING.md). Lệnh inference duy nhất của gói là `cm4_reranker_targeted.cli run` dưới đây. Không chạy các lệnh campaign/controller trong runbook cho gói này.

Nguồn: `cache/cm4-runs/selected10-evidencefix-20261213/cases/0003-016438/`. Giữ exact query/documents/order, hash, offsets, provenance của ba prepared items trong wave `53e41acf61fa82b5c9df0f3add4e6f07a8fb6453d99241875ea94106796ad1cd`:

| Query case context | Item | Passages | Gold ranks 0.6B sau rerank |
|---|---|---:|---|
| [7] | `9dc081ddd437c8a8` | 53 | `097343.txt`: 14 |
| [9] | `1cac6a61a4bcf13a` | 108 | `033345.txt`: 1; `026334.txt`: 16 |
| [11] | `2b176d24bf1cd63a` | 71 | `033345.txt`: 15; `073772.txt`: 23; `026334.txt`: 27 |

232 passages mỗi model, giữ top-10 passages rồi deduplicate candidate cases theo production policy. Baseline 0.6B dùng scores đã lưu; gold chỉ vào evaluator. Đây là diagnostic đã chọn theo lỗi, không đại diện toàn tập COLIEE và không đo final citation F1.

Tái sử dụng hai deployment comparison hiện có trên `ducvan122006/main`:

- `coliee-cm4-reranker-compare-4b-20261206`: `TokenInspector`, `Replay4B`; revision `22e683669bc0f0bd69640a1354a6d0aebcfeede5`.
- `coliee-cm4-reranker-compare-8b-20261206`: `TokenInspector`, `Replay8B`; revision `77d193c791ed757ca307ee72715aa132723da912`.

Không deploy lại trong gói này. Nếu thiếu deployment, function/pin/model mismatch, báo Codex và dừng. Local worker source pins phải khớp remote receipts; không sửa worker lịch sử để vượt kiểm tra.

## Preflight và chạy

```powershell
Set-Location E:\Git\coliee-case-retrieval
if ($env:MODAL_TOKEN_ID -or $env:MODAL_TOKEN_SECRET) { throw 'Ambient credential override; stop' }
$env:MODAL_PROFILE = 'ducvan122006'
$env:MODAL_ENVIRONMENT = 'main'
./.venv/Scripts/python.exe -B -m pipeline_v2.reviews.cm4_reranker_targeted_016438_20261213.verify_ready
if ($LASTEXITCODE -ne 0) { throw 'Release pins failed' }
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.cli validate
if ($LASTEXITCODE -ne 0) { throw 'Local validation failed' }
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.cli status
./.venv/Scripts/python.exe -m modal profile current
if ($LASTEXITCODE -ne 0) { throw 'Profile failed' }
./.venv/Scripts/python.exe -m modal app list --json
if ($LASTEXITCODE -ne 0) { throw 'App metadata unavailable' }
```

Đối chiếu actual profile/environment và hai apps; không suy deployment còn tồn tại chỉ từ tài liệu lịch sử. Nếu metadata không trả trong 60 giây, hủy đúng tiến trình kiểm metadata và dừng preflight. Codex đã thử lệnh app list nhưng không nhận output và hủy; chưa xác nhận live deployment trong đợt này.

Canonical directory: `cache/cm4-reranker-targeted-016438-20261213/`. Input đã prepare offline. Kiểm không có execution/admission/owner từ operator khác trước run; không xóa hoặc đổi canonical directory để chạy lại. Mở hai terminal stream logs trước khi chạy:

```powershell
./.venv/Scripts/python.exe -m modal app logs coliee-cm4-reranker-compare-4b-20261206 --follow --timestamps --show-function-id --show-function-call-id --show-container-id 2>&1 | Tee-Object -FilePath cache/cm4-reranker-targeted-016438-20261213/ag-4b.log
```

```powershell
./.venv/Scripts/python.exe -m modal app logs coliee-cm4-reranker-compare-8b-20261206 --follow --timestamps --show-function-id --show-function-call-id --show-container-id 2>&1 | Tee-Object -FilePath cache/cm4-reranker-targeted-016438-20261213/ag-8b.log
```

Trong terminal vận hành cùng profile/environment:

```powershell
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.cli run 2>&1 | Tee-Object -FilePath cache/cm4-reranker-targeted-016438-20261213/ag-console.log
if ($LASTEXITCODE -ne 0) { throw 'Stopped; inspect artifacts, never rerun submissions' }
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.cli evaluate
if ($LASTEXITCODE -ne 0) { throw 'Comparison incomplete or invalid' }
```

## Allowance và giám sát

Tối đa **8 remote calls**: một tokenizer inspect + ba scoring calls cho mỗi model. 0 baseline inference, 0 controller/embedding/retrieval calls, **0 retry**. BF16, batch 1, L4, mỗi pair tối đa 8192 tokens, không truncate; tối đa 464 scored pairs / 3.801.088 input tokens theo cap bảo thủ. Token thực lấy receipts và phải khớp inspections. Hai inspector calls không phải controller generation. Không tự đổi batch/model/GPU hoặc mở rộng số search queries.

Không có hard USD cap: API này không cung cấp admission theo USD; số calls/pairs/tokens và timeout là giới hạn thực. Chi phí USD giữ unknown đến khi có billing; tính startup/idle, failed/unknown/cancel, không coi chúng bằng 0. Báo score time, client wait, load time và billing riêng; không cộng load time lặp trên receipts như nhiều cold loads.

Guard mode fixed-work, từng cell chỉ admit một lần; lặp cùng cell là stop ngay. Không có controller cycle/no-progress loop nên ngưỡng 3/6 của campaign không áp dụng. Worker timeout lịch sử: startup 900s, inspect 300s, scoring 600s. Theo dõi log liên tục; khi scoring không có tiến triển 120s, đọc call status/logs ngay. OOM, source/model/pin mismatch, outcome unknown hoặc nghi gửi trùng: dừng admission tiếp, giữ artifact và bàn giao. Không đợi terminal mới đọc log.

Client poll mỗi 10s, tổng chờ mỗi call tối đa 1200s; hết ngưỡng giữ unknown và dừng. Pause tại boundary và ngừng client wait bằng lệnh sau:

```powershell
New-Item -ItemType File -Path cache/cm4-reranker-targeted-016438-20261213/PAUSE -ErrorAction Stop
```

Pause không hủy call đã gửi. Khi cần dừng in-flight, chỉ cancel saved Modal call ID đã đối chiếu admission/submission thuộc gói này; không stop app vì app có thể phục vụ workload khác. Có thể dùng `modal.FunctionCall.from_id(call_id).cancel()` trong môi trường AG. Giữ receipts/usage unknown nếu cancel không trả usage. Không xóa PAUSE/owner để tự resume. Collect cần đọc call đã gửi; khi PAUSE còn tồn tại, client không wait thêm. Muốn thu kết quả đã hoàn tất sau pause, báo Codex để đối soát và hướng dẫn collect; không tự xóa marker.

Khi mất kết nối, chỉ collect các saved call IDs; không chạy lại `run`:

```powershell
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.cli collect
./.venv/Scripts/python.exe -B -m pipeline_v2.experiments.cm4_reranker_targeted.cli status
```

Nếu admission thiếu submission/call ID: outcome unknown, không resend. Collect không submit cell còn thiếu. Sau lỗi hoặc pause, Codex phải đối soát trước khi cấp continuation mới.

## Bàn giao kết quả

Giữ toàn bộ input, execution manifest/plan, admissions, submissions, receipts/errors/client timing, evaluation và ba full logs trong canonical directory. Báo từng request/item, gold rank trước/sau, unique candidate cases trong top-10 passages, gold được thêm/mất và union recall /4 cho từng model. Không so absolute score giữa models. Baseline union là `033345.txt` (1/4); gold đã có trong pool không chứng minh positive citation đúng ở từng source target.

Báo attempted/admitted/submitted/returned/accepted riêng, request/call IDs, bytes/hash binding, tokens/latency/VRAM/billing và unknown gồm lỗi. Chỉ tuyên bố complete comparison khi đủ và hợp lệ cả hai arms. Không dùng kết quả thử này để tự promote reranker hoặc replay citation/controller production.
