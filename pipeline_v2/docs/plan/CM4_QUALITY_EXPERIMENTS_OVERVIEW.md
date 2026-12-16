# CM4 · Tăng số án tìm đúng và giảm số án chọn nhầm

**Đề xuất ngày 17/12/2026** · [Kế hoạch chi tiết](CM4_QUALITY_EXPERIMENTS_CODEX.md) · [Codex Q2.2b](CM4_Q22B_REFINEMENT_CODEX.md) · [Codex R2.4](CM4_R24_BUDGET_CODEX.md) · [AG tập độc lập mới](CM4_Q22B_REFERENCE_AG.md)

## Ba việc chạy song song khi được giao

| Người thực hiện | Tiếp tục từ | Bàn giao |
|---|---|---|
| Codex Review Quality | `0aa5d67` | Q2.2b sửa nhận diện tên, citation, ngày và thẩm phán. Đo lại trên 120 án cũ |
| Codex Retrieval Quality | `4e028aa` | R2.4 thử phân bổ passage giữa các search query của cùng query case |
| AG | Corpus local, loại các nguồn đã dùng | Tạo tập tham chiếu mới, ưu tiên ca nhiều thẩm phán, citation, thông tin bị che và tiếng Pháp |

## Khi nào đưa Case Profile vào Review?

Trên 50 án đại diện, Q2.2 lấy đúng 25/33 ngày, 27/43 tòa và 27/50 nhóm thẩm phán. Trên 40 án thử thách, kết quả là 10/12, 11/32 và 11/40. Các ngày lấy được đều là suy luận. Tên và hai loại citation chưa có kết quả đúng. Trong 28 bẫy P0, bộ trích chỉ nhận đúng chủ thể ở 4 ca, từ chối đúng 13 ca và bỏ sót 11 ca.

Q2.2b ưu tiên sửa lỗi có thể kiểm chứng ở header, đoạn đầu và chữ ký. Tập 120 án cũ dùng để phát triển và kiểm hồi quy. Chỉ quyết định trường nào đủ tin cậy cho Q2.3 sau khi chấm phiên bản cố định trên tập mới. Việc chấm sẽ được giao riêng.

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

R2.4 thử chuyển phần ngân sách chưa dùng giữa các search query trong cùng query case. Ví dụ hai lượt có thể dùng 6 và 14 hit nếu tổng B0 là 20. Tách thử nghiệm chạy tuần tự khỏi mô phỏng biết trước toàn bộ điểm. Khi mọi lượt đều đầy, muốn thêm án phải đánh đổi bằng chứng đã chọn. Đo riêng rủi ro này. Tổng hit bằng nhau vẫn có thể phát sinh thêm lượt Review.

## Quyết định dựa trên kết quả nào?

Ưu tiên thêm án đúng và giảm án sai. Đo TP, FP, FN, precision, recall và F1 cùng số cặp, requests, token, chi phí và thời gian. Nếu chất lượng tương đương, ưu tiên phương án ít tốn tài nguyên hơn. Nếu chất lượng tăng kèm chi phí tăng, báo phí cho mỗi án đúng tăng thêm và các lỗi mới để quyết định.

Chưa đặt mục tiêu tiết kiệm theo phần trăm. Chưa có kết quả inference cho thiết kế mới. Giữ E1, tắt codec M2c.2 mặc định, hoãn M2c.3 và việc cắt context M2b.2.
