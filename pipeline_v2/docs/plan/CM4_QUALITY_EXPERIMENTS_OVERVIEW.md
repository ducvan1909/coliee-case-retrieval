# CM4 · Tăng số án tìm đúng và giảm số án chọn nhầm

**Đề xuất ngày 16/12/2026** · [Kế hoạch chi tiết](CM4_QUALITY_EXPERIMENTS_CODEX.md) · [Prompt chạy AG](CM4_ADAPTIVE_SHORTLIST_AG.md)

## Ba việc chạy song song khi được giao

[Codex Q2.1](CM4_Q2_SOURCE_INDEX_CODEX.md) · [Codex R1](CM4_R1_SHORTLIST_CODEX.md) · [AG audit passage](CM4_PASSAGE_EVIDENCE_AG.md)

| Người thực hiện | Điểm bắt đầu | Bàn giao |
|---|---|---|
| Codex Review Quality | Tiếp tục Q1 tại `56c0d8e` | Q2.1 lập chỉ mục toàn query case, gồm header và footnote. Chưa đưa thêm nội dung vào prompt |
| Codex Retrieval Quality | Nhánh độc lập từ `f9c1ce4` | R1 tách logic Top 10 và chứng minh kết quả không đổi |
| AG | Dùng score, passage và receipt lịch sử | Kiểm tra khi giữ candidate case nhưng đổi passage thì model còn đủ bằng chứng nào |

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

B4d đưa thêm `036378.txt` và `097343.txt` vào Review ở Production. Trên E1, B4d thêm 35 cặp và không thêm án gold. B4a giảm khoảng 21% số cặp trên cả hai nhóm nhưng với `092108.txt` ở E1 chỉ giữ 4/5 passage refs. Cần xác minh đoạn bị loại có góp phần vào kết luận đúng trước đây hay không.

**Giữ mặc định B0.** Sau khi có R1 và kết quả AG, R2 sẽ kiểm tra cách giữ passage cho các án được chọn. R3 chỉ thử B4a/B4d khi được bật riêng. Review Quality có thể tiếp tục Q2.2–Q2.3 sau nghiệm thu Q2.1, độc lập với R2. Sau đó mới thử nhận diện mục tiêu viện dẫn, bổ sung bằng chứng và kiểm tra lại. Chỉ kết hợp hai nhánh sau đối chứng riêng.

## Quyết định dựa trên kết quả nào?

Ưu tiên thêm án đúng và giảm án sai. Đo TP, FP, FN, precision, recall và F1 cùng số cặp, requests, token, chi phí và thời gian. Nếu chất lượng tương đương, ưu tiên phương án ít tốn tài nguyên hơn. Nếu chất lượng tăng kèm chi phí tăng, báo phí cho mỗi án đúng tăng thêm và các lỗi mới để quyết định.

Chưa đặt mục tiêu tiết kiệm theo phần trăm. Chưa có kết quả inference cho thiết kế mới. Giữ E1, tắt codec M2c.2 mặc định, hoãn M2c.3 và việc cắt context M2b.2.
