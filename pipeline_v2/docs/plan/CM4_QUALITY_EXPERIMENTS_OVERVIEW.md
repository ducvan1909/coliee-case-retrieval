# CM4 · Tăng số án tìm đúng và giảm số án chọn nhầm

**25/12/2026 · [R3.6c dự kiến](CM4_R36C_QUALITY_PILOT.md)**. Với 3 truy vấn thuộc 2 bản án, kiểm xem bổ sung ngữ cảnh khi xếp hạng có giúp Agent chọn đúng án và đưa ra căn cứ chính xác không. So sánh kết quả từng cặp, số chọn sai và chi phí. Thử nghiệm nhỏ này chưa thể kết luận F1 toàn hệ thống.

**24/12/2026 · [Đo tác động của M1](CM4_P12_M1_PAIRED.md)**. Trên dữ liệu thử, thời gian chuẩn bị tăng từ 42,39 lên 481,89 ms khi lịch sử tăng từ 53 lên 2.005 event. Đo lại trên cùng dữ liệu sau khi áp dụng bản sửa kiểm ngân sách đã có. Chưa suy ra thời gian tiết kiệm khi chạy thật.

**24/12/2026 · [P1.2](CM4_P12_CONTROLLED_BENCHMARK.md)**. Cả 48 mẫu lịch sử đều thiếu bằng chứng hoặc gặp lỗi tương thích. Dùng dữ liệu thử có kiểm soát để tách ảnh hưởng của độ dài lịch sử, số bản án ứng viên và kích thước ngữ cảnh. Sau B3 vẫn ưu tiên đánh giá chất lượng truy hồi và viện dẫn.

**24/12/2026 · [Kiểm 48 mẫu trước khi đo hiệu năng](CM4_P11_READINESS.md)**. Xác định lượt nào có đủ dữ liệu để dựng lại đầu vào. Khi đo sau này, dùng điều kiện cache đã biết và báo riêng thời gian chạy lịch sử.

**24/12/2026 · [B2 và B3 song song](CM4_R36B3_P1_OFFLINE.md)**. Trong lúc B2 kiểm bản sửa race, Codex được viết code B3 và chạy test nhẹ cách ly. AG có thể nhận các lượt kiểm offline chưa chạy. Vẫn chờ B2 đạt trước khi đo B3 đầy đủ và quyết định chọn đường chạy.

**23/12/2026 · [Đo chi phí chuẩn bị context](CM4_P11_CONTEXT_PROFILING.md)**. Trace lịch sử của query case 053591 ghi khoảng 27,6 phút chuẩn bị context trong 427 lượt. Cần đo từng phần trước khi quyết định sửa gì. Codex làm công cụ, AG đối chiếu dữ liệu và đo độc lập. Việc này chạy song song với runner.

**Đã chốt ngày 23/12/2026 · [R3.6b.3 và P1](CM4_R36B3_P1_OFFLINE.md)**. Trong lịch chạy liên tiếp, giữ worker làm trung vị mỗi lượt tăng từ 173,43 lên 268,93 giây. Codex hoàn tất kiểm R3.6b.2 rồi thử tối ưu thêm đúng một vòng. AG song song xác định chi phí nào thực sự có trong production Review. Sau đó ưu tiên đánh giá chất lượng, có thể dùng cold nếu an toàn và hiệu quả hơn. Chưa chạy thật.

**23/12/2026** · [Kế hoạch R3.6b.2](CM4_R36B2_OFFLINE.md) · [Kết quả R3.6b.1](CM4_R36B1_OFFLINE.md)

## Sau pilot 5 nhóm

Pilot chạy 5/51 search query. Theo phân tích bổ sung của AG, chỉ 2/12 quan hệ gold có căn cứ thuộc nhu cầu đầu. Cả hai biến thể đưa được 1/2 vào shortlist. Trong ba nhóm hoàn tất cả hai phía, CONTEXT dùng 72 request so với 71 và tốn thêm khoảng 5,2% phí mới. Cả ba nhóm này đều thiếu gold gắn với nhu cầu đầu theo bảng phân tích. Giữ nguyên nhãn chính thức.

AG mất gần 54 phút để kiểm ba vòng trên sáu phiên HTTP giả ở R3.6b.1. R3.6b.2 sẽ thử giữ worker giữa các lượt của một phiên và giảm chi phí kiểm trạng thái. So sánh cả thời gian từng lượt và toàn phiên, kể cả khởi động lại. Mỗi lệnh vẫn chỉ được gửi tối đa một request giả. AG kiểm độc lập sau bàn giao. Giữ Review gốc và hoãn inference. Các số B2 dưới đây tính trên 51 search query.

## B2 đã hoàn tất

Trong 5 query case, BASELINE và PROPOSITION đưa 7/12 án gold vào Top 10. CONTEXT đưa được 8/12, thêm `036378.txt` ở query case `053591.txt` từ hạng 17 lên 10. Không mất án gold ở cấp query case. Số cặp dự kiến cho Review giảm từ 473 xuống 457.

Có 4 án gold vẫn trong Top 10 nhưng tụt hạng. Cả 51 search query đều thay đổi ít nhất một passage. Chưa xác định Review có chọn đúng án mới, giữ được các án cũ hoặc tốn ít tài nguyên hơn hay không.

## R3.1 đã đối chiếu · Còn thiếu đầu vào Review

Cả 102 shortlist khớp. Trong 237 cặp chung chỉ một cặp giữ nguyên refs, thứ tự và điểm. Chưa thể lấy kết luận Review cũ để chấm CONTEXT.

Ba trong bốn án từng được chọn đúng chỉ được nhận ra ở lần đánh giá sau, khi nhu cầu đã đổi. Giữ từng lần đánh giá theo need. Kiểm khả năng dùng lại đoạn đã đọc và chi phí từng thao tác riêng.

## Lịch sử khớp nội dung gửi, pilot còn thiếu kiểm chứng OpenRouter

- Cả 5 prefix đạt kiểm delivery lịch sử. [Đã duyệt kiểm OpenRouter offline](CM4_R32B5_OPENROUTER_GUARD.md). Khi Codex và AG cùng xác nhận đạt trên ba phiên bản, Codex tiếp tục tích hợp ba worker, không cần xin lại xác nhận.
- AG chấm mù 2/45 gợi ý candidate case hữu ích và 43/45 dư. Đây là nhận định của AG, chưa đo tác động lên verdict. Giữ advisory OFF.

Giữ cách chấm theo ID chính thức. [AG được chuẩn bị và chạy pilot](CM4_R32B_PILOT_AG.md) sau khi kiểm đủ điều kiện kỹ thuật và runtime. So BASELINE với CONTEXT trên Review gốc, Case Profile OFF và advisory OFF. Chỉ chạy search query đầu của mỗi trong 5 query case. Dừng sau pilot, chưa duyệt mở rộng hoặc tích hợp Review cải tiến.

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

## Phạm vi đã đóng

AG đã hoàn thành B2 bằng một lượt thay thế. Giữ nguyên chi phí chưa rõ của attempt 101. Không chạy lại B2.

## Quyết định dựa trên kết quả nào?

Ưu tiên thêm án đúng và giảm án sai. Đo TP, FP, FN, precision, recall và F1 cùng số cặp, requests, token, chi phí và thời gian. Nếu chất lượng tương đương, ưu tiên phương án ít tốn tài nguyên hơn. Nếu chất lượng tăng kèm chi phí tăng, báo phí cho mỗi án đúng tăng thêm và các lỗi mới để quyết định.

Chưa đặt mục tiêu tiết kiệm theo phần trăm. Chưa có kết quả Review sau B2. Giữ E1, tắt codec M2c.2 mặc định, hoãn M2c.3 và việc cắt context M2b.2.
