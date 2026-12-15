# Giảm chi phí review sau E1-Compact

**15/12/2026 · M1 đã kiểm offline, tiếp theo là M2a.** [Kế hoạch chi tiết cho Codex](CM4_REVIEW_EFFICIENCY_CODEX.md)

Giữ mỗi lượt đánh giá tập trung vào **một candidate case cho một mục tiêu viện dẫn**. Cho phép model đọc thêm khi cần. Một candidate case có thể phù hợp với viện dẫn này và không phù hợp với viện dẫn khác.

## Vì sao ưu tiên cách này?

Trong hai query case E1, Phase 2 chiếm 669/704 lượt gọi và 94,38% phí OpenRouter đã biết. Trong input do tokenizer local đo, nguyên văn candidate case chỉ chiếm 10,39%. Tham chiếu bằng chứng chiếm 19,89%, schema trong prompt 12,54% và nội dung query case 11,96%. Vì vậy cần đo phần gửi trùng trước khi cắt nội dung bản án.

Mô phỏng với 40% cặp cần đọc thêm một lượt và không lỗi cho chi phí Phase 2 khoảng 0,07604 USD khi đánh giá riêng và 0,07646 USD khi ghép bốn candidate case. Cả hai đều giả định host thay toàn bộ điều hướng. **Mức giảm 68–75% chưa được xác nhận**. Chưa có bằng chứng về chất lượng hoặc thời gian chạy thật sau thay đổi.

## Thứ tự thực hiện

| Mốc | Thay đổi và điều kiện |
|---|---|
| M1 · Xong offline | Trên fixture 535 requests, thời gian kiểm usage giảm từ 1,59 giây xuống 0,022 giây. Chưa đo toàn pipeline sau sửa |
| **M2a · Làm ngay** | Kiểm tra vì sao model còn phải giải phóng yêu cầu đọc khi đoạn cần đọc có vẻ đã xuất hiện. Chỉ sửa khi chứng minh đủ bằng chứng ở đúng lượt |
| **AG · Song song M2a** | Dựng lại chi phí từng thay đổi trên lịch sử, giữ các lượt đọc thêm, retry và kết luận cần thiết |
| M2b → M2c | Sau audit, lần lượt bỏ đoạn trùng và rút gọn cách biểu diễn refs, hướng dẫn, schema. Đo riêng từng bước |
| M3a → M3b | Tự động hóa thao tác chỉ có một lựa chọn. Thử riêng phương án host quản lý toàn bộ hàng đợi nếu bảo toàn được công việc |
| M4 | Thử trích định danh và vị trí bằng CPU, có nguồn đối chiếu và cache trong một query case |
| M5 · Chất lượng | Theo [kế hoạch Citation Review](CM4_CITATION_REVIEW_OVERVIEW.md), đánh giá riêng cách xác định nguồn và phân biệt viện dẫn lồng |
| M6 · Tùy kết quả | Chỉ cân nhắc ghép nhiều candidate case khi có lợi ích bổ sung so với đánh giá riêng đã tối ưu |

## Vai trò của Case Profile

Giữ nguyên E1. Header trước đoạn đánh số có thể nằm ngoài phần survey gửi model. CPU có thể đọc nguồn đầy đủ để tìm ngày, tòa, thẩm phán và vị trí bằng chứng. Trường mơ hồ cần được xác minh. Không dùng metadata thiếu để loại án hoặc dùng lại kết luận của cặp khác.

Trong hai tập lịch sử mở rộng, khoảng 81–82% candidate case chỉ xuất hiện một lần. Hoãn tạo hồ sơ hàng loạt bằng model và cache xuyên query case. Đo lợi ích tăng thêm của profile sau khi đã bỏ đoạn trùng.

**Điểm dừng hiện tại là M2a.** Mỗi mốc tiếp theo cần được giao riêng. Giữ main, compact-survey và M1 làm đối chứng runtime. AG phụ trách mọi vận hành thật khi được giao.
