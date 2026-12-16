# CM4 · Tăng số án tìm đúng và giảm số án chọn nhầm

**Đề xuất ngày 16/12/2026** · [Kế hoạch chi tiết](CM4_QUALITY_EXPERIMENTS_CODEX.md) · [Prompt chạy AG](CM4_ADAPTIVE_SHORTLIST_AG.md)

## Quyết định đề xuất

Khởi động song song hai việc offline. Codex kiểm tra model có nhận đúng hướng dẫn và có đường đọc đủ bằng chứng trong Review hay không. AG thử cách chọn candidate case từ các passage đã có điểm để đưa thêm án đúng vào Review với cùng khối lượng công việc. Mỗi hướng giữ nguyên phần còn lại để đo được tác động riêng.

## Tại sao cần cả hai hướng?

Trên **5 query case Production hoàn chỉnh**, cả 12 án gold đều có mặt trong pool của ít nhất một search query. Sau khi lấy 10 passage đứng đầu mỗi search query, chỉ 7 án gold đến được Review. Cuối cùng hệ thống chọn đúng 4 án và chọn nhầm 7 án. Trong 8 án bỏ sót, 5 án mất trước Review và 3 án đã được mở. Giữ nguyên danh sách này thì ngay cả Review hoàn hảo cũng chỉ đạt recall 7/12.

Trên **2 query case E1** đã có trong nhóm trên, 5/6 án gold vào pool, 4/6 vào Review và 2/6 được chọn. E1 giảm số án chọn nhầm từ 3 xuống 1 so với Production trên cùng hai query case. Số án chọn đúng vẫn là 2, phí OpenRouter đã biết tăng khoảng 26,7%. Không cộng hai nhóm như bảy query case độc lập.

| Số passage lấy cho mỗi search query | Production · án gold vào Review / số cặp | E1 · án gold vào Review / số cặp |
|---|---:|---:|
| 5 | 7/12 · 243 | 3/6 · 104 |
| 10 hiện tại | 7/12 · 473 | 4/6 · 203 |
| 20 | 10/12 · 918 | 4/6 · 387 |

Đây là replay thứ hạng. Án được đưa vào Review vẫn có thể bị bác. Tăng đồng loạt lên 20 gần gấp đôi số cặp của E1 mà không thêm án gold nào trên mẫu này.

## Làm gì trước?

| Giai đoạn | Review Quality | Retrieval Quality |
|---|---|---|
| Ngay khi giao việc | Q1 kiểm tra chọn prompt và công cụ đọc khi còn yêu cầu bằng chứng | AG tái tạo Top 10 và thử shortlist thích ứng trên điểm lịch sử |
| Sau kết quả đầu tiên | Q2–Q4 xác định nguồn trực tiếp, nguồn lồng và bổ sung ngữ cảnh còn thiếu, giữ nguyên văn đang có | R1–R3 kiểm tra phương án tốt nhất bằng fixture, giữ nguyên model và reranker |
| Đối chứng riêng | Q5 thử quyết định dựa vào định danh, nguồn phát biểu và bằng chứng. Q6 kiểm tra lại có điều kiện là thử nghiệm riêng | Đo recall shortlist, số cặp và kết quả cuối với Review đối chứng |
| Sau đối chứng | Chỉ kết hợp các thay đổi chứng minh được lợi ích riêng. Đo lại lỗi mới và tổng chi phí | Xét mở rộng pool hoặc thay search query riêng nếu còn án đúng nằm ngoài pool |

**Ví dụ cần giải quyết** — Với query case `053591.txt`, candidate case `030760.txt` có thể bị đối chiếu với viện dẫn năm 2007 nằm trong một quyết định năm 2008. Review cần phân biệt hai nguồn. Cũng trong query case này, `036378.txt` đứng thứ 61 ở một đường E1 có pool 50. Đổi thứ tự trong 50 án không thể phục hồi đường đó.

## Quyết định dựa trên kết quả nào?

Ưu tiên thêm án đúng và giảm án sai. Đo TP, FP, FN, precision, recall và F1 cùng số cặp, requests, token, chi phí và thời gian. Nếu chất lượng tương đương, ưu tiên phương án ít tốn tài nguyên hơn. Nếu chất lượng tăng kèm chi phí tăng, báo phí cho mỗi án đúng tăng thêm và các lỗi mới để quyết định.

Chưa đặt mục tiêu tiết kiệm theo phần trăm. Chưa có kết quả inference cho thiết kế mới. Giữ E1, tắt codec M2c.2 mặc định, hoãn M2c.3 và việc cắt context M2b.2. Không cần chờ AG để bắt đầu Q1 khi được giao.
