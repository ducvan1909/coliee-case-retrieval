# AG chạy mới 10 query case đã chọn

Người dùng cho phép chạy mới cả 10 query case sau khi được báo phần controller lịch sử có 13 requests, 74.020 input tokens, 2.579 output tokens, known cost $0.005740430 và 8 embedding calls. Billing Modal cũ chưa xác định, bảy call ID cũ chưa collect. Authorization này cho phép chạy lại query case 024310 trong run mới. Ledger, raw responses, call IDs và chi phí của hai campaign cũ tiếp tục được giữ riêng. Tổng chi phí toàn công việc phải cộng lịch sử và run mới đúng một lần.

AG chạy inference và giám sát xuyên suốt. Codex đã kiểm dry-run đủ 10 query case trên main f152a44, không có provider/helper calls mới. Tên run `selected10-fresh-20261211` chưa tồn tại lúc bàn giao. Commit tài liệu kế tiếp chỉ thêm hướng dẫn, runtime giữ nguyên.

## Kiểm và chạy

Tại E:\Git\coliee-case-retrieval, kiểm working tree sạch và commit runtime chứa f152a44. Kiểm Docker Qdrant đang hoạt động, .venv, corpus/M3/tokenizer và cache/HELPER_BINDINGS.json sẵn có. Credentials chỉ đọc từ .env local. Các gate plan, source/hash, Qdrant, model và helpers được runner kiểm trước inference.

```powershell
Set-Location E:\Git\coliee-case-retrieval
git status --short --branch
git rev-parse HEAD
$agRun = 'selected10-fresh-20261211'
$agQueries = @('024310','053591','016438','038947','028250','006926','069739','004800','014383','028159')
.\.venv\Scripts\python.exe -B -m pipeline_v2.run train --queries @agQueries --name $agRun --dry-run
if ($LASTEXITCODE -ne 0) { throw 'Dry-run failed' }
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run train --queries @agQueries --name $agRun
$agExit = $LASTEXITCODE
Write-Output "run_exit=$agExit"
```

Chỉ chạy lệnh train một lần cho tên này. Tên đã tồn tại cần kiểm status, ledger và request/helper receipts. Resume chỉ dùng sau pause chủ động và đã biết trạng thái request. Nếu lỗi, unknown, lặp hoặc drift thì báo Codex trước mọi resume.

## Giám sát

Mở terminal riêng và kiểm full log mỗi 30–60 giây. Đọc STATUS.json để lấy run_relative/log đang hoạt động. Các đường trong cache/cm4-runs/selected10-fresh-20261211 gồm RUN.json, STATUS.json, RUN_RESULT.json, logs/<query-id>/*.log và cases/<ordinal>-<query-id>/. Trong mỗi case có PLAN/PREFLIGHT/RESULT, work/native/trace.jsonl, work/native/session/events.sqlite3, work/native/openrouter_requests/, work/checkpoints.jsonl, work/helper-rpc/ và work/waves/. Lưu AG_MONITORING.md và AG_REPORT.md trong thư mục run.

Guard mode stop, cycle 3/no-progress 6. Per-request controller cap 8500 input / 1024 output tokens, model qwen/qwen3.8-27b qua Chutes, helpers embedding/reranker theo bindings đã pin. Tổng requests/tokens/cost và helper allowances đang unlimited. Theo dõi cả retry và unknown. Sau ngưỡng guard, kiểm tối đa hai lượt controller trên cùng canonical need–candidate case/source revision để xác nhận tiến triển evidence. Lặp vô nghĩa đã xác nhận cần pause. Ba transient physical attempts liên tiếp cho cùng request cần pause. Telemetry không đổi 120 giây cần kiểm phase/timeout/helper, unknown cần dừng báo cáo.

```powershell
Set-Location E:\Git\coliee-case-retrieval
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run selected10-fresh-20261211
.\.venv\Scripts\python.exe -B -m pipeline_v2.run pause --run selected10-fresh-20261211
```

Pause đặt marker ở run và case hoạt động. HTTP/helper đã gửi có thể vẫn chạy. Đối soát đúng saved call ID, giữ chi phí chưa biết. Tránh kill app/container hoặc sửa pins/checkpoint. AG tuân thủ đầy đủ [quy trình giám sát](CM4_AG_MONITORING.md).

Sau pause chủ động đã đối soát sạch và không có lỗi cần điều tra, tiếp tục bằng lệnh sau. Resume gỡ marker pause dưới writer lock và giữ usage đã phát sinh.

```powershell
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run resume --run selected10-fresh-20261211
```

## Báo cáo khi dừng hoặc hoàn tất

Báo từng query case complete/partial/pending/not started, phase và nguyên nhân/thời điểm, request/call IDs, checkpoint/log, attempted/admitted/submitted/returned/accepted/executed, logical/physical requests/retries, tokens, known/unknown cost, transport/provider latency và wall time. COMPLETE_WITH_PARTIAL cần ghi rõ các phần bị hoãn. Gold train hiện thiếu nên evaluator có thể báo metrics unknown.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run evaluate --run selected10-fresh-20261211
```

Lịch sử cũ tham chiếu cache/cm4-fresh-10cases/AG_REPORT.md và cache/cm4-spanfix-10cases-20261210/AG_REPORT.md. Phần baseline ba requests đã nằm trong tổng 13 requests của campaign con, tránh cộng trùng. Bảy helper call cũ còn chưa thu kết quả phải được nêu riêng khi báo tổng chi phí, tránh nhận định chúng bằng không.
