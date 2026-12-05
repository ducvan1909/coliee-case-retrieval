# AG: chạy tiếp G1 với schema đã sửa — 05/12/2026

Chỉ chạy successor G1, không dùng lại lệnh G1 cũ. Không deploy lại, reset/xóa journal/owners/fences, upload data, gọi embedding/reranker hay chạy case/E1/E2. Profile `ducvan122006`, environment `main`; wrapper đọc `.env` local và kiểm snapshot, không in credential.

Từ `G:\Git\coliee-case-retrieval`:

```powershell
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_g1_recovery_20261205.run_ag --dry-run
.\.venv\Scripts\python.exe -B -m pipeline_v2.reviews.cm4_qwen38_g1_recovery_20261205.run_ag
```

Chỉ chạy lệnh thứ hai khi dry-run exit0. Cap mới 1 inspect +5 generate, tối đa18,119input/5,120output,0automatic retry. Run `g1-qwen38-ducvan122006-20261205-02`; journal `cache/cm4-g1-executions/g1-qwen38-ducvan122006-20261205-02/`. Chạy lại wrapper với cùng journal chỉ collect/revalidate saved calls; invalid/unknown không cấp quyền gửi thay thế.

Wrapper cần toàn bộ original review/journal cùng frozen files và current config. Missing/hash mismatch/old remote grant hoặc fence sai/global CPU owner còn active: dừng và báo; không tự sửa để vượt gate. Không chạy lại `prepare.py` để đổi proof theo trạng thái khác.

Thu nhận và báo:

- Exit code, full log, call IDs/task IDs nếu có, runtime pins/startup/VRAM; xác nhận app scale-down sau kết thúc bằng thao tác chỉ đọc, không gọi inspect thêm.
- Mọi admission/submission/raw/receipt/summary và `G1_ACCEPTED.json` mới nếu có. Bảng năm probe, input/output/provider latency cả lỗi; unknown usage phải để unknown.
- Giữ prefix cũ 21,960input/647output/79.6394s generation và1invalid, cộng delta một lần. Startup/runtime/idle/billing báo riêng; không mặc định giá tiền0.
- Khi fail: giữ nguyên call ID/grants/fences/journal và log; không retry probe, đổi model/GPU/caps, tạo run thứ ba hoặc chuyển E1/E2.

PASS chỉ là decoder/protocol coverage 7probe cũ +5probe mới, không chứng minh chất lượng nhận diện viện dẫn. E1/E2 vẫn chưa được cấp quyền trong gói này.
