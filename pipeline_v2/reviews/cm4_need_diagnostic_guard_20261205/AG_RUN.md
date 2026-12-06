# AG: đối soát blocker rồi dùng wrapper guard

## Trước hết: giữ run full-case và evidence

Theo báo cáo AG, CPU call đã cancelled nhưng checkpoint cuối là provider_submitted. Không xóa global-cpu-owner vì tasks0, không resubmit full-case hoặc đổi run ID, không tăng quota. Giữ grants/checkpoints/receipts cũ.

Nếu cần thu lại kết quả CPU call đã lưu, lệnh sau chỉ collect, không deploy/inference mới:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_case_recovery_20261205.run_ag --collect-only
```

Nếu vẫn RemoteError cancelled, lưu log rồi dừng đường collect đó. Lệnh này không tự thu GPU effect cuối hoặc giải phóng owner; không lặp để mong kết quả khác.

Đối soát read-only và trả Codex: exact checkpoint2055 descriptor/head/hash, failure InputCancellation, các blob work/effects/000588-9d65b15b86477354/{attempt,admission,submission,raw,receipt} thực sự tồn tại (tên file có thể khác; dùng descriptor, không đoán blob path), provider call ID của effect cuối và terminal/raw/usage nếu có; liệt kê các effect khác còn pending/uncertain. Không chỉ thu CPU call ID. Không gọi generate/encode/score hoặc sửa remote để lấy proof.

Chưa có bằng chứng và quyết định xử lý run cũ thì không nhả owner. Wrapper guard không tự xử lý blocker đó.

## Diagnostic sau khi slot được giải phóng hợp lệ

Từ G:\Git\coliee-case-retrieval, kiểm local0RPC:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_need_diagnostic_guard_20261205.run_ag --dry-run
```

Chạy diagnostic bằng wrapper mới, thay lệnh wrapper cũ:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_need_diagnostic_guard_20261205.run_ag
```

Giữ nguyên run `needdiag-qwen38-053591-20261205-01`, Qwen3.8,32controller+1inspection+56embedding cap,0retry/reranker và sealed PLAN gốc. Guard đọc owner trước corpus scan; owner còn giữ thì dừng không tạo execution journal hoặc paid effect. Không tạo owner store nếu thiếu. Auth/owner read là read-only RPC; dry-run không RPC.

Collect diagnostic đã admit:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_need_diagnostic_guard_20261205.run_ag --collect-only
```

Không xóa errors trong execution journal. Guard lưu lỗi trước admission ở namespace preflight riêng; sau admission giữ nguyên journal và once-effect fences. Nếu phát hiện journal cũ đã chứa error-only từ wrapper cũ, trả evidence để xử lý riêng, không tự xóa.

Các tiêu chí/outputs/rubric còn lại giữ [gói diagnostic gốc](../cm4_need_diagnostic_20261205/AG_RUN.md). Trả logs, guard READY hash, owner snapshot chỉ-đọc, terminal/admission/call artifacts; chưa chạy được vẫn báo0new model calls thay vì complete.
