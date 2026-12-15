# Giảm thời gian chờ và chi phí review sau E1-Compact

**15/12/2026 · Đề xuất cho nhánh compact-survey.** [Hướng dẫn triển khai](CM4_REVIEW_EFFICIENCY_CODEX.md)

Survey đã rẻ hơn, nhưng toàn bộ hai query case thử nghiệm tốn thêm 26,7% chi phí OpenRouter đã biết so với đối chứng. Số án đúng tìm được vẫn là 2/6. Có hai vấn đề cần xử lý riêng.

| Vấn đề | Bằng chứng | Thay đổi đề xuất |
|---|---|---|
| Máy mất nhiều thời gian kiểm ngân sách | Trên `053591.txt`, dựng context mất 73 phút. Khoảng từ lúc kết thúc chờ model tới lúc thực thi action chiếm thêm khoảng 76 phút. Profiling cho thấy việc sao chép lịch sử request rất tốn thời gian | Khi kiểm ngân sách, chỉ đọc các con số cần thiết. Giữ nguyên giới hạn, cách tính tiền và lịch sử gốc |
| Model nhận lại dữ liệu và phải điều hướng nhiều lần | 263/669 lượt Phase 2 dùng để mở candidate case, chuyển trang hoặc đóng search query | Bỏ phần gửi trùng khi vẫn giữ đủ dẫn chứng. Để máy thực hiện thao tác chỉ còn một lựa chọn hợp lệ |

## Ba con số cùng đúng

Trên hai query case E1, tổng phí OpenRouter đã biết là **0,25592 USD**. Riêng các lượt đánh giá và kiểm tra định danh chiếm **80,43%**. Cộng mở candidate case là **90,81%**. Cộng cả chuyển trang và đóng search query là **94,38%**. Còn ba lần gọi chưa rõ phí và chi phí Modal chưa được xác định.

## Giữ điều gì khi tối ưu?

Vẫn đánh giá từng nguồn được viện dẫn với từng candidate case. Một candidate case có thể đúng cho nguồn này và sai cho nguồn khác. Ví dụ, `053591.txt` trích quyết định năm 2008 của Lagacé, bên trong có viện dẫn năm 2007. Bác `030760.txt` cho nguồn năm 2007 không giải quyết câu hỏi về nguồn năm 2008.

Không tự đổi kết quả chưa rõ thành âm, không bỏ bằng chứng cần phân biệt hai nguồn, không gộp nhiều candidate case vào một lượt. [Kế hoạch hồ sơ và bằng chứng viện dẫn](CM4_CITATION_REVIEW_OVERVIEW.md) vẫn là thử nghiệm chất lượng riêng.

## Khi nào coi là có tiến bộ?

Đo riêng thời gian máy xử lý và số token đã gửi. Bước đầu phải cho cùng quyết định kiểm ngân sách và cùng nội dung gửi model. Các bước làm thay đổi prompt hoặc thứ tự tương tác cần so sánh với model thật trước khi kết luận chất lượng được giữ nguyên. Mức giảm chi phí 36–43% trong các mô phỏng có phạm vi khác nhau, chưa phải cam kết.
