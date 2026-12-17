# CM4 · Tăng số án tìm đúng và giảm số án chọn nhầm

**Đề xuất ngày 17/12/2026** · [Kế hoạch chi tiết](CM4_QUALITY_EXPERIMENTS_CODEX.md) · [AG R2.7d chạy B2](CM4_R27D_B2_AG.md) · [Codex R2.7c.1](CM4_R27C1_COMPAT_CODEX.md) · [Codex Q2.3d](CM4_Q23D_TELEMETRY_CODEX.md)

## Ba việc có thể bắt đầu song song

| Người thực hiện | Tiếp tục từ | Bàn giao |
|---|---|---|
| AG | Phần B và `015320c` | Tải tokenizer, cài môi trường riêng, kiểm đầu vào rồi tự chạy B2 khi đạt điều kiện kỹ thuật |
| Codex Retrieval Quality | `015320c` | Kiểm import, ánh xạ và chống gửi trùng bằng mock. Chỉ sửa lỗi tái hiện được |
| Codex Review Quality | `a667941` | Q2.3d chỉ xử lý phần telemetry thay đổi, so với tính lại toàn bộ. Không chặn B2 |

## Review sẽ nhận thêm gì khi bật thử nghiệm?

Q2.3c đã nối CLI, Engine và checkpoint. Compact Profile vẫn OFF mặc định. Mỗi checkpoint hiện đọc lại toàn bộ lịch sử để tổng hợp telemetry. Q2.3d sẽ giảm số lần đọc lặp và kiểm kết quả sau khi tiếp tục run. B2 chỉ chạy reranker nên không dùng tính năng này.

CORE chỉ xét số hiệu trung lập có căn cứ trực tiếp và ngày quyết định, ghi rõ ngày suy luận. CORE_WITH_JUDGES bổ sung thẩm phán có bằng chứng trực tiếp. Nếu thiếu chỗ hoặc làm thay đổi evidence hay menu, bỏ gợi ý. Không đổi cấu hình của run đang có.

## Model cần thấy gì?

Host giữ hash, phiên bản, khoảng byte và cách trích. Model chỉ thấy dữ kiện được chọn và vai trò nguồn khi cần phân biệt. Không gửi trường trống, năm lặp ngày, thông tin đã thấy hay dữ liệu vận hành. Gợi ý từ hồ sơ không cấp quyền kết luận.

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

R2.6 không tăng số án gold trong pool. Giữ cách hợp nhất hiện hành. R2.7a cho thấy trên 49 đường đến án gold ở Production, ngữ cảnh bổ sung giúp giảm số đường chưa thể đánh giá từ 9 xuống 2. Ở E1, cả hai điều kiện đều có 0/23 đường chưa thể đánh giá. Đây là điểm do agent chấm, chưa cho biết thứ hạng thực sẽ thay đổi thế nào.

## Thử nghiệm kế tiếp sẽ trả lời câu hỏi gì?

Giữ nguyên các passage và chỉ thay cách diễn đạt nhu cầu gửi reranker có giúp thêm án đúng vào Top 10 không? PROPOSITION khác đầu vào cũ ở 85/86 search query. CONTEXT có thêm 45 đầu vào khác biệt. ATTRIBUTION trùng CONTEXT cả 86 lượt nên không thử riêng.

**Đã chốt B2.** AG chạy mới cả ba biến thể trên 51 search query thuộc 5 query case Production khi kiểm tra kỹ thuật đạt. Dự kiến 124 request vật lý cho 153 lượt so sánh, tái sử dụng các kết quả trùng đã xác minh. Không đặt trần USD. Ghi chi phí, dừng ngay khi lỗi, không rõ kết quả hoặc có nguy cơ gửi trùng. Không tự retry. Không chạy E1, partial, Survey, retrieval mới hay toàn pipeline.

## Quyết định dựa trên kết quả nào?

Ưu tiên thêm án đúng và giảm án sai. Đo TP, FP, FN, precision, recall và F1 cùng số cặp, requests, token, chi phí và thời gian. Nếu chất lượng tương đương, ưu tiên phương án ít tốn tài nguyên hơn. Nếu chất lượng tăng kèm chi phí tăng, báo phí cho mỗi án đúng tăng thêm và các lỗi mới để quyết định.

Chưa đặt mục tiêu tiết kiệm theo phần trăm. Chưa có kết quả inference cho thiết kế mới. Giữ E1, tắt codec M2c.2 mặc định, hoãn M2c.3 và việc cắt context M2b.2.
