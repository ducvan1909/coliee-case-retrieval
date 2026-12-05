# Tiêu chí đánh giá noticed case — COLIEE Task 1

Cập nhật: 05/11/2026. Đây là rubric nghiên cứu rút từ batch 3 query, 19 cặp gold; chưa phải bộ quy tắc chính thức hoặc đã kiểm chứng trên toàn corpus.

## Ý chính

**candidate case là nguồn mà query case thực sự viện dẫn và sử dụng trong một ngữ cảnh cụ thể.** Cùng chủ đề, cùng kết quả hoặc cùng câu chữ chưa đủ để xác nhận.

[Mô tả chính thức Task 1](https://coliee.org/COLIEE2026/tasks/task1) xác định noticed theo quan hệ được query viện dẫn. Khi chấm benchmark, **file nhãn chuẩn trong data/ vẫn quyết định đáp án**; rubric này không thay thế gold.

## Sáu câu hỏi cần kiểm tra

| Tiêu chí | Câu hỏi |
|---|---|
| Đúng án | query case dẫn đúng quyết định candidate case, hay một quyết định khác cùng tên? |
| Đúng vị trí query case | Citation nằm ở đâu trong query case, phục vụ vấn đề gì? |
| Đúng nội dung candidate case | Đoạn nào của candidate case cung cấp nguyên tắc hoặc lập luận query case sử dụng? |
| Đúng chức năng | query case nêu, áp dụng, phân biệt, bác bỏ hay dẫn candidate case để giải thích lịch sử tố tụng? |
| Đúng nguồn | query case dẫn candidate case, hay query case và candidate case chỉ cùng dẫn một án C? |
| Đủ phân biệt | Attribution, pinpoint hoặc chi tiết nào giúp chọn candidate case thay vì các án tương tự? |

**Làm theo thứ tự:** định vị citation trong query case → xác định candidate case → tìm đoạn nguồn trong candidate case → kiểm chủ thể và chuỗi trích dẫn. Không chọn đoạn candidate case giống nhất rồi suy ngược rằng query case đã dùng nó.

## Những điều dễ nhầm

- Noticed không bắt buộc cùng tình tiết, cùng kết quả hoặc được trích nguyên văn. Một đoạn query case có thể viện dẫn nhiều candidate case cho cùng nguyên tắc.
- candidate case có thể trích C mà vẫn được query case viện dẫn. Ghi riêng query case → candidate case và candidate case→C; không gán lời C cho candidate case.
- Đọc heading để phân biệt lời tòa với lập luận đương sự. Citation của đương sự không tự trở thành nguyên tắc tòa tiếp nhận.
- Số đoạn trong quotation có thể thuộc C, không phải candidate case. File song ngữ có thể lặp số đoạn.
- Citation index giúp xác định query case dẫn candidate case ở đâu; không tự xác nhận số đoạn nguồn trong candidate case.

## Cách kết luận

- **Có căn cứ mạnh:** attribution query case → candidate case và nội dung nguồn được kiểm chứng.
- **Có khả năng:** nội dung phù hợp nhưng còn thiếu dấu hiệu xác định nguồn.
- **Chỉ tương đồng:** chưa chứng minh được query case sử dụng candidate case.
- **Mapping bị phản chứng:** sai quyết định, chủ thể, pinpoint hoặc nguồn được quy thuộc.

“Chưa xác minh” không đồng nghĩa “không noticed”. Citation mạnh nhưng ngoài gold phải ghi riêng, không tự sửa nhãn.

## Hồ sơ tối thiểu và hướng thiết kế

Mỗi liên kết cần có: **đoạn query case + attribution → đoạn candidate case + tác giả/quote-chain → cách query case sử dụng nội dung**, kèm nguồn, nguyên văn, offsets và giới hạn. Hash/offset PASS chỉ xác nhận bytes, không xác nhận ngữ nghĩa.

Similarity hỗ trợ tìm kiếm; bước quyết định phải kiểm quan hệ nguồn. Sau đó tổng hợp các liên kết theo ngữ cảnh lên cấp bản án. Cách làm này còn cần kiểm chứng trên query mới trước khi dùng làm quy tắc dự đoán gold.

Tham khảo: [hồ sơ liên kết V3](coliee_task1_verified_gold_passages_v3/links.json), [bản đồ vị trí citation](coliee_task1_verified_gold_passages_v3/citation_location_map.json). Đây là annotation AI hỗ trợ, không phải passage-level human gold; cần kiểm với văn bản nguồn.
