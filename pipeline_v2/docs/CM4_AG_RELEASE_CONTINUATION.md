# Tiếp tục sau lỗi reason ở request 74

Run nguồn `selected10-schemafix-20261211` dừng tại receipt 293 của request 74, query case `024310.txt`, candidate case `098353.txt`. Reason dài 160 ký tự có dấu cách cuối, qua schema provider và bị kiểm định dạng host từ chối. Bản sửa cho phép khoảng trắng đầu/cuối khi nội dung sau trim còn ít nhất 4 ký tự và raw reason dài tối đa 160. Nội dung raw được giữ trong receipts.

## Điều kiện chạy

Đã chuẩn bị offline thành công và seal PASS_OFFLINE_READY. Request 75 có ID `5d29c838ff21d69e6414be4daf1bb977f691de2aff25f2555d13445e8f3c4d6b`. Rehearsal giữ 74 requests / 72 actions, cost USD 0,02232611312, drift rỗng, 0 controller/Modal calls mới.

Chỉ dùng run con `selected10-releasefix-20261212` sau khi Codex xác nhận import và rehearsal. Kiểm drift/artifact_errors rỗng, 293 events, 74 controller requests, 72 actions, 12 helper receipts thành công, không còn request/action in-flight. SCHEMA_REHEARSAL phải PASS_OFFLINE_READY với request 75. Qdrant phải hoạt động, credentials local sẵn sàng và checkout khớp source pins. Chín query case sau chưa chạy.

```powershell
Set-Location E:\Git\coliee-case-retrieval
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run selected10-releasefix-20261212
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run resume --run selected10-releasefix-20261212
```

## Giám sát và dừng

Theo dõi log mỗi 30–60 giây theo [quy trình giám sát AG](CM4_AG_MONITORING.md) và [runbook](CM4_AG_RUNBOOK.md). Xác nhận request mới là ordinal 75, không thực thi lại response đã rejected. Theo dõi release pending evidence, kết luận candidate case, đóng search query có unresolved và terminal của query case đầu trước khi tiếp tục các query case sau theo manifest.

Guard stop, cycle 3, no-progress 6. Sau ngưỡng, kiểm tối đa hai lượt controller cùng canonical need–candidate case để xác nhận tiến triển evidence. Mỗi request giới hạn 8.500 input và 1.024 output tokens. Tổng request/token/cost và helper allowances hiện unlimited. Ba transient physical attempts liên tiếp cho một request cần pause. Telemetry đứng 120 giây cần kiểm phase và timeout. Lỗi, unknown, mismatch, nguy cơ gửi trùng hoặc lặp vô nghĩa đã xác nhận cần dừng và bàn giao Codex. Resume sau lỗi cần điều tra evidence trước.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run pause --run selected10-releasefix-20261212
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run selected10-releasefix-20261212
.\.venv\Scripts\python.exe -B -m pipeline_v2.run evaluate --run selected10-releasefix-20261212
```

Run nằm tại `cache/cm4-runs/selected10-releasefix-20261212/`. STATUS.json dẫn tới log trong `logs/<query-id>/`. Mỗi query case có PLAN/PREFLIGHT/RESULT, `work/native/trace.jsonl`, `work/native/session/events.sqlite3`, `work/native/openrouter_requests/`, `work/checkpoints.jsonl`, `work/helper-rpc/` và `work/waves/`. AG lưu AG_MONITORING.md và AG_REPORT.md trong run.

Khi dừng, báo thời điểm, phase, query case/candidate case, request/call IDs, checkpoint cuối, in-flight, usage/cost gồm lỗi/retry/unknown. Baseline run kế thừa là 74 requests, 325.419 input / 6.339 output, known USD 0,02232611312. Baseline toàn lineage là 87 controller requests, 399.439 input / 8.918 output, known USD 0,02806654312. Tính inherited receipts một lần. Helpers có 8 embedding và 4 reranker đã thành công trong nhánh hiện hành, 7 embedding calls lịch sử chưa collect và Modal billing unknown.

Gold train phủ đủ 10/10 query case. Dùng evaluate để báo precision/recall/F1, số scored, COMPLETE và ACCEPTED_PARTIAL. Metrics null khi chưa có terminal result đủ điều kiện chấm.
