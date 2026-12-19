# Review findings đã xử lý bằng fixture

| Finding | Ca tái hiện | Sửa và kiểm lại |
|---|---|---|
| P1 STOP trước send | STOP xuất hiện tại before_transport, code cũ vẫn có 1 transport call rồi dừng ở commit | Fence sát lời gọi send; regression 0 calls, receipt lỗi known-zero và ERROR giữ khi resume |
| P1 code pin khác checkout | Assets root có hash đúng nhưng Python chạy module từ checkout khác; Engine pin subset không đủ bao phủ PLAN code | verify_runtime_code kiểm toàn bộ frozen code tại cả assets và executing root trước tạo transport; dual-root drift regression |
| P2 action suffix lệch receipt | Crash sau native action commit, tiêm corruption vào DB fixture bằng bỏ append-only trigger, sửa args và tính lại self-fingerprint; resume cũ SUCCESS | action_started phải bằng action canonical của request_result; regression chặn corruption. Không phải đường sửa DB hợp lệ của runtime |
| Native preview ID | prepare(admit=False) không có request_id top-level | Dùng manifest.request_id, đối soát ID admitted; kiểm bằng Engine thật |
| OpenRouter raw action | Client chuẩn trả JSON string, guard cũ chỉ chấp nhận dict | Giữ nguyên raw string, dùng parser chuẩn để kiểm allowlist, Engine.reply xử lý schema/aliases; HTTP và raw-string regression |
| Accounting và isolation | Biến thể có thể cùng native ID; known pre-send khác uncertain send | Namespaced attempt/session; ERROR/UNKNOWN riêng, reservation/raw fees giữ nguyên; paired-ID, STOP và timeout tests |

Reviewer chỉ đọc code và chạy fixture. Tester kiểm code cuối độc lập. Không có finding nào được "sửa" bằng đổi source artifacts, header, pins hoặc nới source/permission guard. Không suy chất lượng liên kết viện dẫn từ các kiểm protocol này.
