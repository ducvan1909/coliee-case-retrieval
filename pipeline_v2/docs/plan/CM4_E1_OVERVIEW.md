# Phase 1 sẽ tìm nhu cầu viện dẫn như thế nào?

**Đề xuất ngày 14/12/2026 · Chưa áp dụng cho campaign đang chạy.**

Phase 1 đọc **query case** để xác định những chỗ cần tìm án được viện dẫn hoặc sử dụng. Mỗi nhu cầu phải gắn với nguyên văn để bước sau có thể tìm và đối chiếu **candidate case**.

## Người đọc sẽ thấy thay đổi gì?

Hiện tại model đánh giá từng vùng nhỏ qua nhiều lượt. Mỗi lượt lại mang theo hướng dẫn, danh sách công cụ và trạng thái. Với **E1-Compact**, hệ thống đánh số câu và gửi nhiều câu liền nhau trong một lượt. Model vẫn đọc đủ phần văn bản mà Phase 1 hiện xử lý.

1. **Đọc theo nhóm câu.** Hệ thống giữ bản gốc và vị trí từng câu. Model nhận văn bản kèm mã ngắn như `S021`.
2. **Trả nhiều quyết định cùng lúc.** Model chỉ rõ câu cần tìm án, câu không cần tìm và chỗ cần thêm ngữ cảnh. Khi một câu có nhiều ý, model phải trích đúng phần làm căn cứ cho từng nhu cầu.
3. **Kiểm tra trước khi chuyển bước.** Hệ thống đối chiếu các quyết định với nguyên văn. Nếu còn phần chưa được đánh giá, hệ thống giữ phần đó ở trạng thái chờ. Model có thể đọc thêm hoặc tiếp tục xử lý cùng câu.

Ví dụ, nếu một câu vừa nêu lập luận của đương sự vừa nêu kết luận của tòa, model phải chỉ ra phần nào làm căn cứ tìm án. Chỉ đánh dấu cả câu là đã đọc có thể khiến hai ý bị gộp nhầm.

## Vì sao đáng thử?

Trên cùng 5 query case, khi dùng lại các quyết định lịch sử để thử cách đóng gói mới, số liệu như sau.

| Chỉ số Phase 1 | Lượt chạy cũ đã đo | E1-Compact chạy lại ngoại tuyến |
|---|---:|---:|
| Lượt yêu cầu | 224 | 14 |
| Token đầu vào | 1.373.269 | 31.117 |
| Token đầu ra | 51.675 | 4.872 |

**14 lượt là kết quả mô phỏng có sẵn đáp án.** Thử nghiệm xác nhận hệ thống biểu diễn được 51 nhu cầu lịch sử và kiểm tra đủ vùng văn bản trên cả 5 query case. Khả năng model tự tìm đủ nhu cầu, thời gian thực tế và chất lượng truy hồi vẫn cần đo riêng.

## Đợt này dừng ở đâu?

Codex sẽ sửa lỗi cho phép bỏ trích dẫn nguyên văn khi một nhu cầu tham chiếu nhiều câu hoặc nhiều nhu cầu dùng chung một câu. Sau đó Codex kiểm tra lại cả trường hợp xử lý tiếp sau khi tạm dừng và chạy lại thử nghiệm ngoại tuyến.

Giữ nguyên model, phạm vi văn bản, cách tìm và xếp hạng candidate case. Không dùng từ khóa để loại đoạn. **Chưa chạy inference, chưa thay pipeline đang vận hành.** Quyết định thử với model thật được đưa ra sau khi xem kết quả kiểm tra.

[Phạm vi và tiêu chí nghiệm thu dành cho Codex](CM4_E1_CODEX.md)
