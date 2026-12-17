# R2.7c — state/resume contract

Thiết kế fixture/mock; không là authorization thực thi thật. Identity measurement khóa bundle/input/mapping/scorer/budget/version/branch/commit/code package và 10 direct source modules được tái sử dụng. Logical arm gồm run, query case, search query, need, variant và query/documents/mapping/scorer digests. Mỗi physical attempt có ID/directory riêng; không dùng cache client lịch sử để tránh send mới.

## Milestones

1. Validate toàn measurement và ngân sách trước client init. Giữ OS advisory lock xuyên suốt send/collect/state update; hai tiến trình dùng cùng canonical run root không cùng gửi. Lock file tồn tại không có nghĩa còn lock; OS giải phóng lock khi process chết.
2. Lưu durable intent/reservation **trước mọi tác động ngoài**, commit SQLite FULL/WAL. Attempt ở INTENT nghĩa là có thể đã gửi; submission artifact/call ID là milestone bổ sung, không thay thế intent.
3. Chỉ typed confirmed-unsent failure được chuyển FAILED_SAFE. Ghi proof; attempt/retry vẫn tính, requests/pairs/batches/tokens của phần chứng minh chưa gửi được giải phóng khỏi outstanding reservation. Không dùng generic TimeoutError/exception như proof chưa gửi.
4. Save raw receipt trước kiểm, kiểm **chính bytes đã lưu** khớp receipt/model/revision/request/call/attempt/index count/tokens và score contract, rồi commit SUCCESS + hash. Receipt và DB không đồng thời atomic: collect phải xử lý cửa sổ crash này mà không gửi lại.
5. Crash/stale INTENT, timeout sau send hoặc outcome không xác định → UNKNOWN/WAITING_RECONCILIATION. Toàn measurement chặn send tiếp; reservations/usage chưa rõ không được0. Dù crash thực sự xảy ra trước send, nếu không chứng minh được vẫn dừng bảo thủ.

## Collect và resume

- Collect dùng raw receipt local hoặc saved call ID của **cùng attempt**. Khi wrapper chưa kịp copy outer submission, kiểm nested client submission/receipt có identity đúng. Không gọi scorer `__call__` để “collect”.
- Mỗi collect attempt có accounting/latency/error riêng append-only. SUCCESS collect lại là idempotent, không thêm send hoặc double-charge tokens.
- Resume chỉ tiếp pending chưa có attempt hoặc FAILED_SAFE với retry explicit và ngân sách còn đủ. UNKNOWN không tự retry; không có `force/reset/clear` để vượt barrier.
- Đối chiếu tất cả DB rows và intent/attempt directories; row mất, orphan intent/admission, missing/changed receipt, binding/state/reservation khác → dừng, không âm thầm tạo attempt mới.
- Existing database thiếu manifest/table không là measurement mới. Không CREATE/repair checkpoint để hợp thức hóa config/budget mới. Source/config/branch/version/code/input drift đều bị từ chối.

## Kết quả và evaluator

Gold chỉ đọc trong evaluator sau khi khóa fingerprint snapshot state/results. Thiếu arm không được tính thắng; báo coverage và UNPAIRED/UNKNOWN, giữ cohort riêng, partial censored. Complete cohort đủ paired evidence có thể đánh giá riêng dù partial thiếu. Không thay score/history để ép baseline khớp. IDENTICAL là control/alias, không là improvement; cache trong measurement chỉ explicit và sau success receipt + exact input/mapping/protocol/batch equality.

## Trust boundary

Không hứa exactly-once backend: scorer hiện không có idempotency key được backend enforce. Khóa bảo vệ các tiến trình dùng chung root; operator không được tạo root khác để né pending/UNKNOWN. Chống corruption/drift không chứng minh chống rollback toàn bộ filesystem/DB/artifacts về backup đồng bộ khi không có trusted monotonic external ledger. Không xóa state hoặc sửa pins để resume run cũ. Các cửa sổ lỗi được fault-inject bằng mock trước bàn giao; phạm vi live chưa kiểm phải ghi riêng trong REPORT/AG_HANDOFF.

Original locators và exported bundle là đầu vào do operator tin cậy, không phải chữ ký chống giả mạo. Real mode từ chối lineage thiếu/sai định dạng hoặc new mapping chưa VERIFIED_PRE_SEND; harness không thể chứng minh tính xác thực của artifact nếu operator thay đồng bộ toàn bộ nguồn/binding/checksum.
