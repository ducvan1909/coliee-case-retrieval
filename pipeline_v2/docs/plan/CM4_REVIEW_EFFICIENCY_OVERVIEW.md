# Giảm chi phí review mà vẫn giữ đủ bằng chứng

**Bản đề xuất để đọc và duyệt · 15/12/2026** · [Kế hoạch kỹ thuật](CM4_REVIEW_EFFICIENCY_CODEX.md)

M1 và M2a đã hoàn thành kiểm tra offline trên nhánh thử. **Bước đề xuất tiếp theo là M2b.1, gửi phần nguyên văn trùng của candidate case một lần và giữ nguyên từng tham chiếu bằng chứng.** Chưa triển khai bước này.

## Điều gì sẽ thay đổi?

Ví dụ, hai đoạn mở đầu của cùng một candidate case chứa các byte từ 0 đến trước 900 và từ 0 đến trước 1.024. Model đang nhận phần đầu hai lần. Có thể gửi một đoạn 1.024 byte kèm hai tham chiếu, mỗi tham chiếu vẫn chỉ đúng khoảng ban đầu. Nếu một đoạn bị cắt hoặc không xác minh được, hệ thống giữ cách gửi cũ.

M2b.1 giữ nguyên các đoạn model được đọc. Việc chọn bớt ngữ cảnh của query case sẽ được đánh giá riêng vì có thể làm mất câu dẫn hoặc nhầm nguồn trong viện dẫn lồng.

## Bằng chứng hiện có

| Mốc | Kết quả và giới hạn |
|---|---|
| M1 · Kiểm ngân sách | Trên fixture 535 requests, thời gian kiểm usage giảm từ 1,59 giây xuống 0,022 giây. Chưa đo thời gian chạy thật |
| M2a · Menu đọc bằng chứng | Trong 64 lượt release, 44 lượt đủ ngay trong nội dung gửi model, 3 lượt đủ khi cộng phần đã nhận, 17 lượt thiếu vẫn bị chặn. 47 lượt đủ byte chưa cho biết sẽ giảm bao nhiêu request |
| Audit Single Review | Hai query case E1 có 669/704 lượt gọi ở Phase 2, chiếm 94,38% phí OpenRouter đã biết. Mô phỏng riêng việc gộp đoạn trùng của candidate case ước giảm 2,18% phí Phase 2. Cần đo lại sau khi tính chi phí giữ các tham chiếu |

## Thứ tự đề xuất

| Thứ tự | Công việc | Điều cần chứng minh |
|---|---|---|
| 1 · M2b.1 | Gửi nguyên văn trùng một lần | Mọi tham chiếu vẫn truy ngược được, số token thực sự giảm |
| 2 · M2b.2 | Loại phần của nhu cầu khác khi chứng minh được không liên quan | Giữ câu dẫn, chủ thể phát biểu, viện dẫn lồng và phần đang chờ đọc |
| 3 · M2c.1–3 | Lần lượt bỏ hướng dẫn lặp, rút gọn schema và tên tham chiếu | Đo từng thay đổi, giữ đủ lựa chọn và kiểm tra hợp lệ |
| 4 · M3a | Để host điều hướng khi chỉ có một lựa chọn hợp lệ | Không bỏ cặp, không đổi thứ tự cần model quyết định |
| 5 · Đối chứng lần đầu | AG so sánh phương án đã qua kiểm tra với đối chứng khi được giao | Đo phí, thời gian, recall, precision, F1 và lỗi đối chiếu trên cùng phạm vi |
| 6 · Sau đối chứng | Cân nhắc M2b.3 chọn bớt ngữ cảnh, M2c.4 schema tối giản và M3b host quản lý toàn hàng đợi | Chỉ thử riêng nếu lợi ích đủ lớn so với rủi ro bỏ sót |
| 7 · Chất lượng | M4 thử Case Profile bằng CPU theo nhu cầu, M5 theo [kế hoạch Citation Review](CM4_CITATION_REVIEW_OVERVIEW.md) | Đo khả năng phân biệt nguồn. Hoãn M6 ghép nhiều candidate case |

## Mức tiết kiệm nào đáng kỳ vọng?

**35–45% phí Phase 2 là khoảng tham khảo để nghiên cứu.** Kịch bản S11 giả định bỏ được 44 lượt release và 42 lượt điều hướng, đồng thời thay đổi cả nội dung gửi model. Hai bảng chi phí cho kết quả 43,54% và 44,70%. Các thay đổi thận trọng trước đối chứng có thể tiết kiệm ít hơn. Kịch bản 60,44% loại cả 17 lượt còn thiếu byte nên không dùng làm mục tiêu.

Giữ nguyên E1 và một candidate case mỗi lượt đánh giá. Sau khi gộp phần đầu trùng lặp, mô phỏng chèn Case Profile làm tăng khoảng 0,73% phí Phase 2. Vì vậy sẽ xem xét profile theo lợi ích đối chiếu và chỉ đưa thông tin hữu ích vào từng lượt.

**Điểm dừng hiện tại** là duyệt kế hoạch. Khi được giao M2b.1, Codex làm riêng mốc đó trên nền M2a rồi báo kết quả trước khi chuyển tiếp.
