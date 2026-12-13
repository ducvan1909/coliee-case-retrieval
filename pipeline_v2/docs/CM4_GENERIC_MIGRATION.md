# Chuẩn bị continuation offline cho named run

Đọc [CM4 hiện hành](CM4_CURRENT.md) để chọn đúng run; không lấy tên từ bàn giao lịch sử. Codex chuẩn bị và kiểm local; AG chạy inference theo [quy trình giám sát](CM4_AG_MONITORING.md) và [runbook](CM4_AG_RUNBOOK.md). `migrate` không gọi provider hoặc helper.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run migrate --run <source-name>
.\.venv\Scripts\python.exe -B -m pipeline_v2.run migrate --run <source-name> --storage-mode reference
```

Pins khớp thì kết quả `RESUME_COMPATIBLE` đưa lệnh resume cùng run. Terminal hoàn tất thì trả kết quả đã có. Khi đổi runtime, policy `pipeline_v2/configs/runtime/continuation-compatibility.json` phải review đúng cặp digest cũ/mới; không cho phép thay model, corpus, config, helper identity hoặc diễn giải lỗi mới bằng một allowlist tên file. Có thể chỉ định policy riêng bằng `--compatibility <path>`. Checkpoint settled khác nhau và tập query case khác nhau dùng cùng logic, không thêm ID vào source code.

Kết quả `PREPARED_CONTINUATION` đưa tên target thật, `resume_command`, `pause_command`, `evaluate_command`, rehearsal baseline và vị trí hiện tại. Chạy lại cùng lệnh sau crash để hoàn tất giao dịch; không tự xóa target/journal/fence. Khi target đã có request mới, lệnh nhận diện target đó và không import lại lịch sử. Source có fence legacy khác thì phải dùng hoặc điều tra target đã được ghi, không vượt fence để tạo một target cạnh tranh.

`accounting_scope=selected_named_run_durable_receipts` giới hạn baseline tự động ở receipts của named run đã chọn. Lỗi/retry/unknown trong phạm vi đó được giữ. Chi phí của các campaign lịch sử được giữ riêng ngoài RUN phải tiếp tục báo theo handoff gốc; không diễn giải phần ngoài scope hoặc billing chưa biết thành 0. Output tổng hợp dẫn tới receipt directory thay vì in mọi row.

Trước inference, AG kiểm STATUS, drift/artifact_errors, `MIGRATION_IMPORTED.json`, `MIGRATION_READY.json` và các sidecar. Nếu checkpoint đang ở query case chưa bắt đầu, import marker cho active case có thể không tồn tại; READY gắn descriptor toàn run vẫn bắt buộc. Kiểm Qdrant, credentials local và helper bindings theo PLAN. Dùng đúng lệnh từ kết quả migrate, không đoán tên target. Mọi unknown outcome, helper/action chưa settle, artifact sai hoặc terminal incomplete phải dừng để Codex điều tra.

Evidence nằm tại `cache/cm4-runs/<target>/`: `RUN.json`, `STATUS.json`, `MIGRATION_IMPORTED.json`, `MIGRATION_READY.json`, `logs/<query-case-id>/`, và `cases/<ordinal>-<query-case-id>/work/` gồm checkpoint, native trace/ledger/controller requests và helper journal. Giao dịch tại `cache/cm4-prepare-transactions/<target>/intents.sqlite3`. Không quét payload journal khi writer hoạt động. Giữ nguyên source, target, ancestor và usage/cost lỗi/retry/unknown.

Guard và caps phải đọc từ PLAN đã seal của workload. Profile full-case hiện hành dùng guard `stop`, cycle 3, no-progress 6; tối đa hai lượt kiểm chứng tiến triển sau ngưỡng, ba transient attempts liên tiếp cần pause, telemetry đứng 120 giây cần kiểm phase/timeout. Per-request tối đa 8.500 input / 1.024 output tokens; tổng requests/tokens/cost và helper allowances unlimited. Các con số này không override PLAN khác. AG đọc log mỗi 30–60 giây, theo canonical need–candidate case và evidence; khi dừng báo request/call IDs, phase, checkpoint, in-flight và toàn usage/cost/latency gồm phần unknown.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run <target-name>
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run resume --run <target-name>
.\.venv\Scripts\python.exe -B -m pipeline_v2.run pause --run <target-name>
.\.venv\Scripts\python.exe -B -m pipeline_v2.run evaluate --run <target-name>
```

## Lưu trữ và sao lưu

Mặc định `copy` giữ bản vật lý đầy đủ. Chế độ `reference` giữ tham chiếu đến các query case terminal đã kiểm, gồm PLAN, RESULT, ledger và inventory gốc. Query case đang xử lý giữ work/ledger/trace/checkpoint riêng; các file mà caller cần đường dẫn vật lý vẫn dùng copy. Chế độ lưu trữ nằm trong descriptor và target identity, không sửa descriptor đã seal để đổi chế độ. Chọn chế độ trước lần migrate đầu; nếu nguồn đã fence sang target, chạy lại lệnh sẽ trả target đã được chọn.

Tham chiếu dùng đường tương đối trong kho named runs và hash manifest của owner, không dùng symlink. Khi nguồn thiếu hoặc sai hash, status/evaluate/resume phải báo lỗi; không tự coi query case là chưa chạy rồi khởi tạo lại. Các run lịch sử có bản sao vẫn giữ nguyên, không xóa để làm phép đo giảm dung lượng tốt hơn.

Trước dọn cache, xác định cả `source_directory` trong lineage và các `completed_references[*].source_run` của mọi run cần giữ. Sao lưu/chuyển máy phải giữ toàn bộ dependency closure, corpus/index/tokenizer/helper bindings cần thiết và journal giao dịch chưa hoàn tất. Không chỉ chép thư mục run con. Manifest hiện hành vẫn có root tuyệt đối; việc đổi root hoặc drive cần quy trình phục hồi riêng, không tự sửa pins/locators rồi resume. Kiểm lại từ tiến trình mới sau phục hồi.

Kết quả xác minh chỉ được tái sử dụng trong phiên còn giữ writer lock của đúng target và identity. Ra khỏi phiên, đổi target/pins/fence/prefix hoặc mở tiến trình mới phải kiểm lại. Đây không phải cache xác minh bền qua các lần resume.

Đây là quy trình cho checkpoint đã nghiệm thu, chưa cấp quyền resume lỗi terminal hiện có tại `038947.txt`. Target rehearsal có trạng thái `PASS_OFFLINE_REHEARSAL_UNFENCED` thiếu READY, không được vận hành. Xem [báo cáo nghiệm thu](../reviews/cm4_generic_migration_20261213/REPORT.md).
