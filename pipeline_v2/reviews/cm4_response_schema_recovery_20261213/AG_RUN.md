# AG tiếp quản phần vận hành còn lại

Người dùng giao phần còn lại cho AG ngày 14/12/2026. AG nhận theo dõi prepare đang chạy, nghiệm thu offline và tiếp tục inference **chỉ sau toàn bộ gates bên dưới PASS**. Codex không chạy inference/deploy. Không sửa code, policy, caps, pins, model hoặc artifact đã seal. Đọc [CM4 hiện hành](../../docs/CM4_CURRENT.md), [monitoring bắt buộc](../../docs/CM4_AG_MONITORING.md), [runbook môi trường](../../docs/CM4_AG_RUNBOOK.md) và [checkpoint report](REPORT.md).

**Cập nhật sau prepare:** progress ghi `ready` lúc **00:50:57 ngày 14/12/2026 giờ Việt Nam**. Codex đã đọc sealed READY/PREPARED: `PASS_OFFLINE_READY`/`PREPARED_CONTINUATION`, source prefix 1.464, recovered head 1.465, hai preview cùng ID `7ffa1b4cf662056550c9cbb137b079ac6f15a7a36e05e887f2f9e6520f49cd5a`, 0 provider/helper calls. **ACCEPTANCE.json chưa có. AG bắt đầu từ bước 2 sau khi xác nhận process prepare đã kết thúc/nhả khóa; không chạy lại prepare.** Bước 1 và các PID bên dưới là snapshot lịch sử để đối chiếu, không phải lệnh khởi chạy lại.

## Trạng thái lúc bàn giao

- Checkout `E:\Git\coliee-case-retrieval`, code đã push `fcd2e0f`. Giữ đúng bytes runtime đã pin; các commit tài liệu sau đó không thay runtime.
- Source: `cache/cm4-runs/selected10-evidencefix-20261213`. Target duy nhất đang chuẩn bị: `cache/cm4-runs/continue-c74bfd5566f396690c56a784`.
- Active query case `038947.txt`, `cases/0004-038947`. Ba query case COMPLETE kế thừa: `024310.txt`, `053591.txt`, `016438.txt`; sáu query case còn lại theo RUN đã seal, không thay thứ tự/cohort.
- Lúc kiểm 00:25 ngày 14/12 giờ Việt Nam: phase `append_recovery`, 1.901 files / 378.824.841 bytes work đã copy. **Chưa READY, chưa PREPARED.json, chưa nghiệm thu target thật.** Không xem code/tests PASS là quyền resume.
- Prepare hiện có hai PID `27432` (launcher), `27920` (worker), cùng tạo khoảng `2026-12-14T00:04:59+07:00`. PID có thể hết hạn/tái sử dụng: luôn đối chiếu CreationDate và đúng module/path trước khi thao tác.
- Target lỗi trước `continue-4d5619d4b80f4730e8c2a985` giữ unready để đối chiếu. Không resume hoặc sửa nó; không dùng các handoff source lịch sử để chạy lại.
- Đã kiểm độc lập: 28/28 adapter + RuntimeSnapshot, sau header fix 18/18 header/boundary. Actual prepare/reopen còn phải hoàn tất.

## 1. Theo dõi đúng prepare hiện có, không khởi chạy lần hai

```powershell
Set-Location E:\Git\coliee-case-retrieval
$target = 'continue-c74bfd5566f396690c56a784'
$audit = 'cache/cm4-response-schema-audit-20261213'
$progress = "cache/cm4-prepare-transactions/$target/progress.json"
Get-Content $progress | ConvertFrom-Json | Select-Object phase,query_id,copy_files,copy_bytes,updated_at_utc
Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
  Where-Object { $_.CommandLine -like '*pipeline_v2.reviews.cm4_response_schema_recovery_20261213.prepare*' } |
  Select-Object ProcessId,CreationDate,ReadTransferCount,WriteTransferCount,KernelModeTime,UserModeTime
```

Kiểm mỗi 30–60 giây và ghi `cache/cm4-response-schema-audit-20261213/AG_MONITORING.md`. Chỉ đọc progress nhỏ, không quét BLOB journal. Phase import/validation/reopen có thể lâu vì đọc ledger/ancestry/corpus; phase đứng không tự chứng minh treo. Sau 120 giây không telemetry mới, kiểm CPU/I/O của đúng process; nếu vẫn tăng thì ghi nhận và tiếp tục theo dõi. Nếu không có tiến triển ở cả telemetry và CPU/I/O qua hai lượt kiểm 60 giây, thu evidence và báo blocker, không restart chồng.

Prepare allowance **0 controller/helper inference, 0 deployment, 0 admission mới**. Nó chỉ import/replay/preview. Chờ process kết thúc và hai artifact sealed cùng sidecars:

- `cache/cm4-runs/<target>/MIGRATION_READY.json`
- `cache/cm4-response-schema-audit-20261213/PREPARED.json`

Process exit/biến mất mà thiếu artifact, có exception, seal lỗi hoặc target khác: **dừng, giữ artifact và báo Codex**, không tự rerun/repair/reset. Không chạy thêm migrate khi process còn sống. Stdout prepare ban đầu thuộc phiên Codex; nếu không truy được stdout, ghi rõ giới hạn và thu progress/marker/journal paths, không đoán exit success.

Đường pause CLI bên dưới là cho inference, **không bảo đảm dừng prepare offline**. Nếu cần dừng prepare vì lỗi/treo đã xác nhận, chỉ dừng worker đúng task sau đối chiếu PID/CreationDate/module; không dừng Python, Docker hoặc workload khác hàng loạt. Báo PID, thời điểm và mọi artifact còn dang dở; không tự chạy lại sau lỗi.

## 2. Nghiệm thu offline sau khi prepare đã nhả writer lock

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_response_schema_recovery_20261213.verify 2>&1 |
  Tee-Object -FilePath "$audit/AG_ACCEPTANCE.log"
```

Phải exit 0, `PASS_LOCAL_RECOVERY_ACCEPTANCE`, có `ACCEPTANCE.json` và SHA-256 sidecar. Script giữ target writer lock; kiểm source hashes, fence/target identity, cohort/order, ba COMPLETE, raw SQL prefix sau header, marker/recovered head, cold replay, usage/cost/helper accounting và context. Nó dùng full validation đã chạy trong prepare; không lặp toàn bộ ancestor scan trong script nghiệm thu. Runtime status/resume vẫn tự full-validate từ process độc lập.

Điều kiện cụ thể:

- Source 1.464 events giữ nguyên, child 1.465 events gồm nguyên terminal gốc và đúng một `host_terminal_reopened`; source PLAN/RESULT/SQLite hashes bằng baseline đã seal.
- State child final=None, không request/action in-flight hoặc pending action; không có RESULT cũ ở vị trí RESULT hoạt động của child.
- Native usage vẫn 366 logical requests / 365 actions / 1.437.360 input / 36.244 output tokens; physical attempts 367. Known controller USD `0.12939964064`, unknown cost requests 1/reserved USD `0.0069021696`; 366 provider latencies unknown vẫn là unknown.
- Hai preview request IDs bằng nhau và đúng ordinal logical tiếp theo **367**, khác rejected request `1f32c61da575aefc30c3656a799206c340adfcba5ea759981163f0e113e7e64a`. Lấy ID thật từ READY/ACCEPTANCE; không resend request cũ. Authorization chưa bị tiêu thụ.
- Ba query case COMPLETE giữ PLAN/RESULT/ledger; evidence/context, một search query và hai candidate pair còn pending của active case không được bỏ mất. Các query case sau chưa bắt đầu.

Bất kỳ assert/exit khác 0: dừng và gửi log đầy đủ cho Codex; không sửa script/code hoặc seals để vượt gate. Nếu prepare đã READY nhưng PREPARED.json thiếu/hỏng thì báo Codex, không suy success từ READY riêng lẻ.

## 3. Resume và giám sát sau toàn bộ gate PASS

Kiểm Docker/Qdrant local, corpus/tokenizer và credentials local theo runbook; tuyệt đối không in `.env`. Helper bindings/model/endpoint phải khớp PLAN, không deploy lại hoặc đổi bindings. Chạy status, chỉ đi tiếp khi drift và artifact_errors rỗng, ba query case đầu COMPLETE và không in-flight/unknown cần đối soát:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run status --run $target 2>&1 |
  Tee-Object -FilePath "$audit/AG_STATUS_BEFORE_RESUME.log"
.\.venv\Scripts\python.exe -u -B -m pipeline_v2.run resume --run $target 2>&1 |
  Tee-Object -FilePath "$audit/AG_RESUME.log"
```

`status` có thể full-validate lâu; không khởi chạy một status/resume thứ hai chỉ vì chưa có output. Chỉ chạy lệnh resume sau khi đã đọc và xác nhận status PASS gates; hai dòng trên là hai bước tuần tự, không paste bỏ qua kết quả status. Không fresh lại cohort/query case hoặc resume source.

Guard mode `stop`, cycle 3, no-progress 6 theo profile hiện hành; đối chiếu lại với PREPARED/PLAN thực trước inference. Sau ngưỡng, kiểm tối đa hai lượt controller tiếp theo trên cùng canonical need–candidate case để xác nhận lặp theo monitoring. Action success hoặc alias đổi không đủ chứng minh tiến triển. Dừng ngay với lỗi, unknown outcome, source/model/target mismatch hoặc duplicate risk. Ba transient attempts liên tiếp cho một request cần pause; telemetry đứng 120 giây cần kiểm phase/timeout. Không để retry/cooldown vô hạn.

Per request tối đa 8.500 input / 1.024 output tokens. Tổng requests/tokens/cost và helper allowances là **unlimited theo profile đã pin**, không tự tăng cap hoặc đổi model. Đọc caps/guard thực trong PREPARED/PLAN; khác bàn giao thì dừng đối soát. Ghi mọi lỗi/retry/unknown và helper latency/billing; accounting_scope tự động chỉ là selected named run receipts, không bỏ chi phí campaign lịch sử giữ riêng ngoài RUN.

Mốc đầu: xác minh request ordinal 367 dùng ID từ acceptance, evidence/query case/candidate case đúng và không gửi lại request bị reject. Quyền recovery tiêu thụ tại admission; nếu response sai tiếp thì phải pause lại, không tự dùng adapter hoặc migrate tiếp.

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.run pause --run $target
.\.venv\Scripts\python.exe -B -m pipeline_v2.run evaluate --run $target 2>&1 |
  Tee-Object -FilePath "$audit/AG_EVALUATION.log"
```

Pause được xử lý tại boundary và không chứng minh request/helper đã gửi được hủy. Khi dừng/hoàn tất, lưu AG_REPORT.md, evaluate và báo số query case được chấm; COMPLETE workflow không tự chứng minh citation quality.

## Evidence và điều kiện kết thúc bàn giao

Target: `cache/cm4-runs/continue-c74bfd5566f396690c56a784/`. Root STATUS dẫn log `logs/<query-case-id>/`. Active case: `cases/0004-038947/work/checkpoints.jsonl`, `work/native/trace.jsonl`, `work/native/session/events.sqlite3`, `work/native/openrouter_requests/`, `work/helper-rpc/`, `work/waves/`.

Đối chiếu RUN/PLAN/PREFLIGHT, MIGRATION_IMPORTED, MIGRATION_READY, RESPONSE_SCHEMA_RECOVERY_AUDIT cùng sidecars; journal/progress ở `cache/cm4-prepare-transactions/<target>/`. Baseline/PREPARED/ACCEPTANCE và log bàn giao ở `$audit`. Giữ source/ancestors/reference owners, failed target và mọi ledger/receipt; không dọn cache để giảm dung lượng báo cáo.

AG theo dõi đến COMPLETE/COMPLETE_WITH_PARTIAL hoặc điều kiện dừng. Khi lỗi/dừng: báo phase/thời điểm, query case/candidate case/canonical need, request/call IDs, checkpoint cuối, evidence mới/lặp, source/target pins và marker, in-flight controller/helpers, toàn usage/cost/latency kể cả unknown. Không tự sửa code, đổi caps/model, reset/fresh hoặc chạy lại sau lỗi. Gửi blocker/evidence về Codex.
