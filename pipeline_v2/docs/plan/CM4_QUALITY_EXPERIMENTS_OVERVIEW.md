# CM4 · Tăng số án tìm đúng và giảm số án chọn nhầm

**18/12/2026** · [Kế hoạch chi tiết](CM4_QUALITY_EXPERIMENTS_CODEX.md) · [Codex R2.7e.1](CM4_R27E1_REPLACEMENT_CODEX.md) · [AG B2](CM4_R27E1_B2_AG.md)

## Ưu tiên khôi phục B2

B2 bị ngắt sau khi lưu 100 kết quả GPU và 23 lượt dùng lại kết quả. Bốn query case đã đủ. `028250.txt` mới có 9/39 lượt. Lượt gửi dự kiến thứ 101 đã ghi ý định nhưng chưa tìm thấy mã cuộc gọi. Gửi lại ngay có nguy cơ tính phí hai lần và làm sai đối chứng.

## Hai việc bắt đầu song song

| Người thực hiện | Tiếp tục từ | Bàn giao |
|---|---|---|
| Codex Retrieval Quality | `c28e6b0` | Bổ sung quyền gửi thay thế đúng một lần, kiểm bằng mock cả khi crash hoặc hai tiến trình cùng chạy |
| AG | Bản sao đối soát phần A | Kiểm chỉ đọc ngay. Đợi CLI mới đạt nghiệm thu rồi tiếp tục phần còn thiếu |

**Đã chốt B ngày 18/12.** Ưu tiên thu kết quả gốc. Nếu vẫn chỉ có ý định gửi như phần A và đạt mục 6.3, AG được gửi thay thế đúng một lần. Chấp nhận nguy cơ tính thêm tối đa 1 request cho 89 cặp, 12 batches. Giữ chi phí gốc UNKNOWN đến khi có chứng cứ. Nếu lượt mới lỗi hoặc chưa rõ kết quả, dừng. Chỉ chấm sau khi khóa đủ 153 lượt logic, mỗi lượt dùng đúng một kết quả.

## Review sẽ nhận thêm gì khi bật thử nghiệm?

Q2.3d tại `0fc8c7a` đã qua 64/64 test. Trên fixture 5.000 sự kiện, tổng thời gian thu thập và lưu 10 checkpoint giảm từ 60,97 xuống 11,07 giây. Peak RAM tăng từ 129,7 lên 170,2 MiB. Quét metadata và lưu snapshot vẫn tăng theo lịch sử. Tạm đóng nhánh Review, giữ Compact Profile OFF mặc định.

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

Phạm vi B2 không đổi. Nếu dùng B hoặc xác nhận lượt 101 chưa gửi, dự kiến còn 24 request và 6 alias. Nếu thu được receipt của lượt 101 thì dự kiến còn 23 request và 6 alias. Không đặt trần USD, vẫn ghi đủ chi phí và không tự retry. Không chạy E1, partial, Survey, retrieval mới hoặc toàn pipeline.

## Quyết định dựa trên kết quả nào?

Ưu tiên thêm án đúng và giảm án sai. Đo TP, FP, FN, precision, recall và F1 cùng số cặp, requests, token, chi phí và thời gian. Nếu chất lượng tương đương, ưu tiên phương án ít tốn tài nguyên hơn. Nếu chất lượng tăng kèm chi phí tăng, báo phí cho mỗi án đúng tăng thêm và các lỗi mới để quyết định.

Chưa đặt mục tiêu tiết kiệm theo phần trăm. Chưa có kết luận chất lượng B2. Giữ E1, tắt codec M2c.2 mặc định, hoãn M2c.3 và việc cắt context M2b.2.
