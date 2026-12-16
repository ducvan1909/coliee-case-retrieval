# CM4 · Tăng số án tìm đúng và giảm số án chọn nhầm

**Đề xuất ngày 16/12/2026** · [Kế hoạch chi tiết](CM4_QUALITY_EXPERIMENTS_CODEX.md) · [AG chấm Q2.2](CM4_Q22_EVALUATION_AG.md) · [Codex audit định danh](CM4_Q22_EXTENSION_AUDIT_CODEX.md) · [Codex R2.3](CM4_R23_EXPANSION_CODEX.md)

## Ba việc chạy song song khi được giao

| Người thực hiện | Tiếp tục từ | Bàn giao |
|---|---|---|
| AG | Q2.2 `f03d4a1` và tập tham chiếu đã cố định | Đo từng trường trên 50 án đại diện, 40 án thử thách và 30 án hồi quy, báo riêng từng nhóm |
| Codex Review Quality | Q2.2 `f03d4a1` | Kiểm cách khai thác đoạn đầu, chữ ký, footnote và parties bằng fixture riêng. Giữ nguyên extractor |
| Codex Retrieval Quality | R2.2 `33bf8df` | Thử dùng chỗ còn trống sau B4a + P1 cho candidate case mới, tối đa 10 passage mỗi search query |

## Khi nào đưa Case Profile vào Review?

Q2.2 qua 67/67 test kỹ thuật. Khả năng nhận đúng chủ thể vẫn cần đo. Trong 120 án tham chiếu, có thông tin thẩm phán ở 120 án, tòa ở 103 án (38 suy luận), ngày quyết định ở 67 án và tên án ở 8 án. Đây là độ phủ nhãn. Cần kiểm riêng tác giả và hội đồng xét xử. Có 60 án có parties, đủ lý do khảo sát trường này trước khi quyết định mở rộng.

Sau khi có cả hai báo cáo, chọn từng trường để sửa, thử ở Q2.3 hoặc tiếp tục giữ nội bộ. Một trường thường xuất hiện vẫn có thể ít giúp phân biệt hai candidate case.

## Model cần thấy gì?

Host giữ `source_hash`, phiên bản, khoảng byte và cách trích để kiểm tra từng dữ kiện. Q2.2 chưa gửi hồ sơ cho model. Ở Q2.3, chỉ gửi thông tin giúp đối chiếu một viện dẫn cụ thể, kể cả chi tiết có thể bác bỏ giả thuyết. Ví dụ khi cần phân biệt hai quyết định cùng tên, có thể chỉ cần tòa, ngày quyết định và ref ngắn. Bỏ năm trùng ngày, trường trống và thông tin đã thấy. Nếu các nguồn mâu thuẫn, giữ cảnh báo. Không có dữ kiện hữu ích thì bỏ cả mục.

Q1 đã sửa routing khi còn yêu cầu đọc. Trên fixture, model nhận hướng dẫn phù hợp thay vì rơi về profile full. Lỗi release alias ở đường legacy chuyển sang Q4. Chưa đo tác động lên chất lượng live.

## Tại sao cần cả hai hướng?

Trên **5 query case Production hoàn chỉnh**, cả 12 án gold đều có mặt trong pool của ít nhất một search query. Sau khi lấy 10 passage đứng đầu mỗi search query, chỉ 7 án gold đến được Review. Cuối cùng hệ thống chọn đúng 4 án và chọn nhầm 7 án. Trong 8 án bỏ sót, 5 án mất trước Review và 3 án đã được mở. Giữ nguyên danh sách này thì ngay cả Review hoàn hảo cũng chỉ đạt recall 7/12.

Trên **2 query case E1** đã có trong nhóm trên, 5/6 án gold vào pool, 4/6 vào Review và 2/6 được chọn. E1 giảm số án chọn nhầm từ 3 xuống 1 so với Production trên cùng hai query case. Số án chọn đúng vẫn là 2, phí OpenRouter đã biết tăng khoảng 26,7%. Không cộng hai nhóm như bảy query case độc lập.

| Số passage lấy cho mỗi search query | Production · án gold vào Review / số cặp | E1 · án gold vào Review / số cặp |
|---|---:|---:|
| 5 | 7/12 · 243 | 3/6 · 104 |
| 10 hiện tại | 7/12 · 473 | 4/6 · 203 |
| 20 | 10/12 · 918 | 4/6 · 387 |

Đây là replay thứ hạng. Án được đưa vào Review vẫn có thể bị bác. Tăng đồng loạt lên 20 gần gấp đôi số cặp của E1 mà không thêm án gold nào trên mẫu này.

## Kết quả thử shortlist và điều kiện chọn

| Chính sách | Production · gold / cặp | E1 · gold / cặp |
|---|---:|---:|
| B0 · Top 10 passage hiện tại | 7/12 · 473 | 4/6 · 203 |
| B4a · Thu hẹp theo điểm | 7/12 · 375 | 4/6 · 160 |
| B4d · Mở rộng theo candidate case duy nhất | 9/12 · 440 | 4/6 · 238 |

Audit passage cho thấy B4a làm mất một ref của `092108.txt` ở E1. P1 lấy lại mọi passage Top 10 của candidate case còn giữ trong cùng search query. Số passage tăng từ 405 lên 410 ở Production và từ 163 lên 166 ở E1. P1 không cứu được candidate case đã bị loại.

**Giữ mặc định B0.** B4a + P1 giảm khoảng 21% số cặp trên mẫu này. Chưa biết tác động lên TP, chi phí hay thời gian thực. B4d thêm hai án gold ở Production nhưng vượt giới hạn 10 passage trong một số search query khi áp dụng P1. R2.3 chỉ dùng B4d làm đối chứng offline. Chỉ đề xuất thử tiếp nếu giữ được các án gold cũ, có thêm cơ hội tìm đúng và báo rõ chi phí tăng thêm. Chỉ kết hợp hai nhánh sau đối chứng riêng.

## Quyết định dựa trên kết quả nào?

Ưu tiên thêm án đúng và giảm án sai. Đo TP, FP, FN, precision, recall và F1 cùng số cặp, requests, token, chi phí và thời gian. Nếu chất lượng tương đương, ưu tiên phương án ít tốn tài nguyên hơn. Nếu chất lượng tăng kèm chi phí tăng, báo phí cho mỗi án đúng tăng thêm và các lỗi mới để quyết định.

Chưa đặt mục tiêu tiết kiệm theo phần trăm. Chưa có kết quả inference cho thiết kế mới. Giữ E1, tắt codec M2c.2 mặc định, hoãn M2c.3 và việc cắt context M2b.2.
