# AG: successor sau configured gate failure — 05/12/2026

Chỉ chạy gói này; không chạy lại `cm4_qwen38_case_053591_20261205.run_ag` hoặc xóa owner/grant để chạy fresh khác.

Từ `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_case_recovery_20261205.run_ag --dry-run
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_case_recovery_20261205.run_ag
```

Chạy lệnh thật sau dry-run exit0. Lệnh thật kiểm exact terminal/pre-provider proof, giữ nguyên owner cũ, deploy CPU mới, bind actual target IDs, upload overlay/spec/reference nhỏ, submit đúng một successor CPU call rồi collect saved call và xuất terminal review. Không xóa global owner hoặc thay predecessor grants. Không redeploy controller/embedding/reranker, đổi model/caps/corpus/top-k, tăng allowance hoặc mở paired E1/E2.

Run `cpu-qwen38-053591-gatefix-20261205-01`; query case053591.txt; cap1109controller/46embedding/24reranker, predecessor đã dùng0provider. Mọi failed/invalid/unknown/retry vẫn tính vào allowance/chi phí. Không cấp thêm retry ngoài bounded runtime đã seal.

Base archive dùng lại từ upload đã kiểm trên cùng account. Worker có thể cần restore Qdrant thêm một lần vì run cũ chưa lưu snapshot; sau verify sẽ lưu/commit snapshot trước provider. Quan sát progress phase logs, không dùng ETA cố định hoặc diễn giải pending CPU thành survey/model đang chạy.

Nếu mất kết nối sau khi có saved call ID:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_case_recovery_20261205.run_ag --collect-only
```

Không có call ID sau admission: dừng, giữ fence/journal. Có predecessor/task/state/hash/owner mismatch hoặc successor đã admit ở máy khác: không sửa proof/pins/JSON, không clear owner, không tự tạo run khác.

Trả lại full log/exitcode, CPU deploy log/receipt, bound plan/launch, upload/admission/submission/call IDs, result/raw/terminal-review và snapshot verified receipt nếu có. Báo extract/restore/snapshot/provider phase timings riêng; requests/tokens/latency theo model/helper gồm cả lỗi. Giữ failed CPU prefix cũ khoảng41m36s, 0modeltokens nhưng billing/CPU cost unknown; cộng delta mới riêng một lần. Partial/unknown không phải complete. Sau cùng kiểm app scale-down chỉ đọc; không gọi GPU inspect thêm.
