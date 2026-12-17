# CM4 · Tăng số án tìm đúng và giảm số án chọn nhầm

**Đề xuất ngày 17/12/2026** · [Kế hoạch chi tiết](CM4_QUALITY_EXPERIMENTS_CODEX.md) · [Codex Q2.2c](CM4_Q22C_FIX_CODEX.md) · [Codex R2.6](CM4_R26_FUSION_CODEX.md) · [AG R2.7a](CM4_R27A_BLIND_PASSAGE_AG.md)

## Ba việc chạy song song khi được giao

| Người thực hiện | Tiếp tục từ | Bàn giao |
|---|---|---|
| Codex Review Quality | `e21ea84` | Q2.2c sửa lỗi nhận diện thông tin bị che, tên án, cấp tòa và thẩm phán. Kiểm lại hai tập 120 án |
| Codex Retrieval Quality | `1832777` | R2.6 thử cách hợp nhất thứ hạng để giữ thêm án đúng trong 50 candidate case trước reranking |
| AG | Dữ liệu lịch sử R2.5 đã cố định | R2.7a chấm mức phù hợp của passage khi chưa biết nhãn, thứ hạng và kết quả Review |

## Khi nào đưa Case Profile vào Review?

Trên tập mới, Q2.2b có 24 lỗi mới ở số hiệu báo cáo án. Trong đó 21 lần nhận citation chứa ngày bị che là thông tin rõ ràng và 3 lần loại nhầm citation hợp lệ. Tên án chưa khớp đầy đủ ở cả 40 án có đáp án. Ưu tiên sửa các lỗi này trước khi đưa dữ kiện vào Review.

Chỉ xem xét thử riêng neutral citation và ngày quyết định có ghi mức chắc chắn. Tên thẩm phán có thể thử riêng khi có bằng chứng trực tiếp. Không dùng tên thiếu hoặc khác để tự động bác candidate case. Token tăng khi thêm hồ sơ. Trước khi tích hợp phải kiểm chứng model nhận đúng bằng chứng sau khi giới hạn độ dài request.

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

**Giữ mặc định B0.** R2.3 điền hết chỗ trống tăng lên 475 cặp Production và 204 cặp E1, vẫn giữ 7/12 và 4/6 gold. Chỉ nhóm dở dang `006926` tăng từ 3/7 lên 4/7. Hai đường từng phục hồi gold ở hạng 19 và 14 đều đã đủ 10 hit. Với `016438.txt`, cả sáu search query đều đầy.

R2.4 thử sáu biến thể nhưng không tăng số án gold ở hai nhóm hoàn chỉnh. R2.5 cho thấy cùng một kết quả bỏ sót có thể xuất phát từ hai bước khác nhau. Trong E1, `036378.txt` có ở kết quả ban đầu nhưng đứng thứ 61 khi hợp nhất nên bị loại khỏi 50 án. Với các án đã vào nhóm 50, cần kiểm tra đoạn được chọn có chứa lập luận cần tìm hay không.

R2.6 đo từng án được thêm và bị đẩy ra. R2.7a kiểm tra riêng chất lượng đầu vào. Chỉ sau hai báo cáo mới quyết định cần thử lại bước hợp nhất, chọn đoạn hay chấm điểm. Chưa thay đổi cách chạy hiện tại.

## Quyết định dựa trên kết quả nào?

Ưu tiên thêm án đúng và giảm án sai. Đo TP, FP, FN, precision, recall và F1 cùng số cặp, requests, token, chi phí và thời gian. Nếu chất lượng tương đương, ưu tiên phương án ít tốn tài nguyên hơn. Nếu chất lượng tăng kèm chi phí tăng, báo phí cho mỗi án đúng tăng thêm và các lỗi mới để quyết định.

Chưa đặt mục tiêu tiết kiệm theo phần trăm. Chưa có kết quả inference cho thiết kế mới. Giữ E1, tắt codec M2c.2 mặc định, hoãn M2c.3 và việc cắt context M2b.2.
