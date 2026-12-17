# R2.7c — ngân sách và accounting

Không tự chọn ngân sách. Số trong fixture chỉ là **SIMULATED**, không là allowance hoặc dự toán campaign thật. STOP_RULES AG phần A là proposal, không default/authorization.

## Admission controls

Mọi budget key khai báo tường minh: requests, document pairs, batches, padded tokens, physical attempts, retries, in-flight. Sequential executor giữ tối đa một send in-flight; không biến cap cấu hình thành bằng chứng parallel execution. Trước mỗi send cộng committed spend + outstanding uncertain reservations + request sắp gửi, kiểm từng cap, rồi mới durable intent/client init.

Batch8/cap8192 cố định theo protocol0.6B. Tokens reservation dùng `sum(max(pair_lengths_in_batch) * batch_size_actual)`; báo riêng raw input token sum và padded work, không cộng hai chỉ tiêu thành token bill mới. Không dự toán bằng chars/4. Real execution phải dùng exact pinned local tokenizer/template, không tin pair_tokens caller tự khai. Fake token lengths chỉ mode mock; không được dùng receipt mock làm live proof.

## Capability không hỗ trợ

Client hiện hành không cưỡng chế hard USD, GPU/startup/queue/idle time hoặc remote deadline. Finite bound cho các capability này **chặn trước client init**. Muốn cấu hình scope tương lai không có hard bound đó phải đặt null và acknowledgment explicit; null là unsupported/unbounded, không phải0 hoặc miễn phí. Operator vẫn cần authorization riêng. Harness không tự nâng giá trị hoặc copy số từ run cũ. Boundary elapsed check không là hard remote cancellation.

## Attempts và receipts

| Trạng thái | Requests/pairs/batches/tokens | Attempts/retries | Accounting |
|---|---|---|---|
| Pending | Chưa reserve | Chưa tính | Không suy thành tiết kiệm |
| INTENT/UNKNOWN | Giữ worst-case reservation | Tính đủ | Có thể đã gửi; usage/cost còn thiếu giữ UNKNOWN, in-flight vẫn theo dõi |
| FAILED_SAFE | Chỉ giải phóng phần có proof chưa gửi | Giữ attempt/retry | Không xóa lỗi hoặc thay thành success |
| SUCCESS | Actual validated usage, reservation được đối soát | Giữ đủ | Receipt nguyên vẹn + elapsed; không charge lại khi collect/status |
| Within-measurement cache hit explicit | Không physical send mới | Không tạo fake physical attempt | Logical comparison/cache hit riêng, tham chiếu receipt gốc cùng input/mapping/scorer |

Collect là tác vụ riêng: lưu mọi attempt lỗi/retry/latency; không tính collect như lần chấm model mới. Startup/inference/transport/queue/idle/cost chỉ ghi số khi receipt/backend có bằng chứng; trường thiếu là UNKNOWN, không dùng0 mặc định. Không cộng các latency song song thành wall. Preserve raw receipt và failure metadata nhưng không log credential hoặc nội dung corpus không cần thiết.

## Mẫu số báo cáo

Tách logical arms/comparisons, physical attempts, submitted calls, accepted receipts, failures, UNKNOWN/in-flight và cache hits. Giữ all error/retry work. Historical4retry thiếu usage của R2.5 không bị tái tính hoặc bỏ; harness không dùng historical score/cache mặc định. Mọi chi phí/Recall/MRR trong mock là fixture mechanics, không chất lượng hay giá live.
