# Hai pipeline để so sánh cách tìm nhu cầu viện dẫn

**Kế hoạch ngày 14/12/2026.** Codex sẽ tạo nhánh Git `codex/cm4-e1` và xây pipeline mới trong `pipeline_e1/`. Pipeline hiện tại tiếp tục hoạt động như cũ.

| | Pipeline hiện tại | Pipeline E1 |
|---|---|---|
| Vai trò | Cung cấp kết quả đối chứng và code để tham khảo | Thử cách tìm nhu cầu mới, chạy đến kết quả cuối |
| Phase 1 | Đánh giá từng vùng nhỏ qua nhiều lượt | Đọc nhiều câu mỗi lượt, chỉ đọc thêm khi cần |
| Các bước sau | Giữ nguyên | Giữ cùng cách tìm, xếp hạng và đánh giá án |
| Trạng thái chạy | Giữ nguyên lịch sử hiện có | Lệnh chạy, cấu hình, nhật ký, điểm lưu và kết quả riêng |

E1 phải chạy được khi không có mã nguồn pipeline cũ. Nếu tìm thấy lỗi trong lúc phát triển, Codex sửa ở nhánh E1 và ghi nhận khác biệt để người đọc biết kết quả nào còn so sánh được.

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

## Khi nào có thể đánh giá E1?

Codex sẽ kiểm tra hai chế độ. Chế độ đầu dừng khi tìm xong nhu cầu để đo riêng Phase 1. Chế độ đầy đủ đi đến danh sách candidate case được dự đoán, giúp kiểm tra liệu tiết kiệm token có đi kèm bỏ sót án hay không.

Đợt triển khai kết thúc khi E1 chạy độc lập bằng dữ liệu thử và đã có hướng dẫn vận hành. AG hoặc người dùng sẽ chạy model thật riêng. Khi có kết quả, so sánh trên cùng query case về thời gian, chi phí, số án đúng tìm được và số án bị bỏ sót. **Chưa có quyết định thay thế pipeline hiện tại.**

[Chỉ dẫn triển khai cho Codex](CM4_E1_CODEX.md)
