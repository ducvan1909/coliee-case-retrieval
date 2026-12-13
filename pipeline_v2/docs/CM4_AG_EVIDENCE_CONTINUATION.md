# AG tiếp tục sau event 27

Target đã nghiệm thu là `selected10-evidencefix-20261213`, nguồn `selected10-contextfix-v3-20261212`. AG dùng lệnh trong tài liệu này để tiếp tục.

## Phạm vi và điều kiện

Tiếp tục query case `016438.txt` từ 8 requests, 5 actions và 27 events. Hai query case `024310.txt`, `053591.txt` đã COMPLETE được kế thừa. Tập còn lại theo RUN là `038947.txt`, `028250.txt`, `006926.txt`, `069739.txt`, `004800.txt`, `014383.txt`, `028159.txt`. Giữ các quyết định, raw responses, usage và helper receipts cũ.

AG đọc [quy trình giám sát](CM4_AG_MONITORING.md) và [runbook môi trường](CM4_AG_RUNBOOK.md). Trước resume, kiểm drift và artifact_errors rỗng, hai query case đầu COMPLETE, query case thứ ba có 8 requests/5 actions và không có request/action in-flight. Kiểm CONTEXT_IMPORTED, CONTEXT_REHEARSAL cùng sidecar SHA-256. Qdrant local hoạt động, credentials local sẵn sàng và helper bindings đúng PLAN. Mọi drift hoặc artifact lỗi cần bàn giao Codex.

## Lệnh

```powershell
Set-Location E:\Git\coliee-case-retrieval
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run selected10-evidencefix-20261213
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run resume --run selected10-evidencefix-20261213
```

AG chạy và giám sát xuyên suốt đến khi hoàn tất hoặc gặp điều kiện dừng. Đọc log mỗi 30–60 giây. Mốc đầu là request 9, kiểm ngữ cảnh thực sự được gửi, source hash và spans. Theo dõi canonical need–candidate case, coverage, quyết định hoặc chuyển bước. Action success cần đối chiếu evidence tiến triển.

Guard mode `stop`, cycle limit 3, no-progress limit 6. Khi có cảnh báo, kiểm tối đa hai lượt tiếp theo cùng canonical need–candidate case để xác nhận lặp. Dừng ngay khi có lỗi, unknown outcome, source/model mismatch hoặc nguy cơ gửi trùng. Ba transient attempts liên tiếp cho một request cần pause. Telemetry đứng 120 giây cần kiểm phase và timeout. Mỗi request tối đa 8.500 input / 1.024 output tokens. Tổng request/token/cost và helper allowances là unlimited theo profile hiện hành. Model, chunk và reranker theo PLAN đã seal.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run pause --run selected10-evidencefix-20261213
.\.venv\Scripts\python.exe -B -m pipeline_v2.run evaluate --run selected10-evidencefix-20261213
```

Pause nhắm đúng named run và được xử lý tại boundary. Sau lỗi hoặc pause do lặp, AG giữ artifact rồi bàn giao Codex cùng request/call IDs, checkpoint cuối, spans và evidence lỗi/lặp, request/helper còn in-flight cùng usage/cost. Sau lỗi, việc chạy tiếp cần bàn giao mới của Codex.

## Evidence và đối soát

Thư mục gốc là `cache/cm4-runs/selected10-evidencefix-20261213/`. STATUS.json dẫn tới log hiện hành trong `logs/<query case ID>/`. Query case thứ ba nằm ở `cases/0003-016438/`, có `work/native/trace.jsonl`, `work/native/session/events.sqlite3`, `work/checkpoints.jsonl`, `work/native/openrouter_requests/`, `work/helper-rpc/` và `work/waves/`. AG ghi AG_MONITORING.md và AG_REPORT.md trong target.

Baseline toàn lineage là 635 physical controller requests, 2.592.148 input / 55.914 output tokens, known USD 0,21273831480. Giữ một controller unknown cost với reserved USD 0,0069021696, bảy embedding calls lịch sử và Modal billing unknown. Chi phí request 8 đã nằm trong baseline. Tổng mới cộng inherited receipts đúng một lần, gồm mọi lỗi/retry/unknown. Provider latency thiếu tiếp tục ghi unknown.

Gold chuẩn ở `data/task1_train_files_2026/clean_task1_train_labels_2026.json`, SHA-256 `4051ea64cc65153237fc7837329b994b12ba2e4ad8bf197eb8c4f166dbd914e3`. Đánh giá offline khi dừng/hoàn tất và báo số query case đã chấm. Trạng thái COMPLETE xác nhận workflow, chất lượng viện dẫn cần đọc gold metrics và unresolved evidence.

## Nghiệm thu

PASS ngày 13/12/2026. Prepare exit 0, CONTEXT_IMPORTED và CONTEXT_REHEARSAL đã seal. Kiểm mở lại qua runtime thật ghi `OFFLINE_REOPEN_VALIDATION.json` và sidecar, trạng thái PASS_OFFLINE_REOPEN. Request 9 là `73d9cf4ccebf23e4dcb1989f1e092eef1e4d26fad905aa14d4939f268f268548`. Hai RESULT và PLAN của query case COMPLETE khớp nguồn. Prefix sau header giữ nguyên 26 source events, child có 27 events và usage 8 requests / 3 retries / 5 actions, 44.299 input / 1.897 output. Request/action in-flight đều false. Drift và artifact_errors rỗng. Recovery bypass false, marker recovery cũ đã hết hiệu lực và source_context_unavailable được cung cấp.

Qdrant local đã kiểm đủ 415.693 điểm, truy vấn bằng vector đã lưu trả status ok với một hit và 0 embedding calls. Collection báo grey ở thời điểm kiểm. Provider credentials và khả năng gọi helpers phải kiểm theo môi trường AG trước chạy. Rehearsal và reopen đều không admission request 9 hoặc gọi inference. Provider latency của tám request kế thừa còn unknown.

Code continuation ở commit `a250c88`, bản sửa recovery ở `bba7e2e`. 49 kiểm thử offline PASS, gồm boundary, CLI, recovery contract và journal. Lượt kiểm trong sandbox gặp WinError 5 khi atomic replace ở temp, chạy lại ngoài sandbox PASS. Giao dịch chuẩn bị gặp một lần khóa journal do truy vấn tiến độ đọc BLOB lâu, đã tiếp tục cùng journal và giữ artifact. Các lần chuẩn bị và kiểm local đều có 0 provider/Modal inference calls.
