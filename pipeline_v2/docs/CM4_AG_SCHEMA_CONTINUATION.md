# AG vận hành continuation sau receipt 171

Run nguồn là `selected10-fresh-20261211`. Query case `024310.txt` có 43 requests, 42 actions và receipt cuối từ chối action. Chín query case còn lại chưa bắt đầu. Dùng hướng dẫn này sau khi Codex xác nhận nghiệm thu run con `selected10-schemafix-20261211`.

## Kiểm trước khi chạy

Từ checkout `E:\Git\coliee-case-retrieval`, kiểm run con theo lệnh dưới. Yêu cầu có SCHEMA_IMPORTED và SCHEMA_REHEARSAL đã seal, rehearsal PASS_OFFLINE_READY, 43 requests, 42 actions, 12 helper receipts đã settle, drift rỗng và artifact_errors rỗng. SCHEMA_CONTINUATION_TARGET ở run nguồn phải trỏ đến đúng run con. Đối chiếu PLAN, PREFLIGHT, provider credentials tại máy AG và Qdrant theo [runbook](CM4_AG_RUNBOOK.md). Nếu thiếu điều kiện, giữ artifact và báo Codex.

```powershell
$run = 'selected10-schemafix-20261211'
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run $run
```

## Chạy và giám sát

```powershell
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run resume --run $run
```

Mốc đầu là ordinal 44. Đối chiếu schema, admission và receipt trong ledger, xác nhận wave cũ được dùng lại đúng binding. Theo dõi tới lần đóng search query có candidate case unresolved và kết quả terminal của query case đầu. Sau đó AG tiếp tục các query case theo RUN đã seal. Guard stop, cycle 3, no-progress 6. Mỗi controller request tối đa 8.500 input và 1.024 output tokens. Tổng requests/tokens/cost và helper allowances theo profile hiện tại là unlimited. Kiểm tiến triển evidence theo canonical need và candidate case. Khi đạt ngưỡng guard, kiểm tối đa hai lượt theo [quy trình giám sát AG](CM4_AG_MONITORING.md). Ba transient attempts liên tiếp cho một request cần pause. Sau 120 giây telemetry đứng, đối chiếu phase, timeout và helper. Gặp unknown, drift, lỗi schema hoặc nguy cơ gửi trùng thì dừng và bàn giao.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run pause --run $run
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run $run
.\.venv\Scripts\python.exe -B -m pipeline_v2.run evaluate --run $run
```

Trong `cache/cm4-runs/<run>/`, đọc STATUS.json để lấy log trong `logs/<query-id>/`. Trong thư mục từng query case, đối chiếu `work/checkpoints.jsonl`, `work/native/trace.jsonl`, `work/native/session/events.sqlite3`, `work/native/openrouter_requests/`, `work/helper-rpc/` và `work/waves/`. Khi dừng, ghi giờ, IDs, phase, request/helper còn in-flight, usage và cost kể cả retry/unknown. Baseline toàn lineage là 56 controller requests, 268.495 input, 6.986 output, known USD 0,01782285832. Receipt nhập từ cha chỉ tính một lần. Bảy embedding calls lịch sử chưa collect, Modal billing unknown. Báo riêng số COMPLETE, ACCEPTED_PARTIAL, số có gold và số được chấm.
