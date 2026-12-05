# Chấm đối chứng nguồn và search query

## Phạm vi

Đây là diagnostic riêng cho Qwen3.8, không replay nguyên production và không so chất lượng Qwen3.6 với Qwen3.8. N dùng nguyên các excerpt từng được giao, nhưng selector/schema/prompt được dựng riêng; C bổ sung context cùng lựa chọn hợp lệ. Vì vậy N/C đo can thiệp quyền tiếp cận context và refs. S cấp một lựa chọn nguồn tham chiếu, không cung cấp đáp án pháp lý đã chứng minh. Hai lần ở temperature 0 là kiểm tra ổn định, không phải hai mẫu ngẫu nhiên độc lập.

## Khóa trước khi gọi provider

Chỉ dùng bốn packets N03, N10, N13, N15 đã seal. Không sửa sau khi xem thứ hạng retrieval. Các search queries tham chiếu là nguyên văn source span hoặc toàn đoạn, không tối ưu bằng gold. Reference do assistant review từ nguồn thật và audit, được đánh dấu hypothesis; chưa phải nhãn pháp lý do chuyên gia hay gold COLIEE xác nhận. Khi có bất đồng, ghi alternative và unresolved, không ép theo reference.

Context C gộp các interval giao nhau để không lặp lại focal text. N03/N10 có N=C về context nên là null-context controls; chỉ N13/N15 thực sự kiểm tra thêm context. Không tính cả bốn thành bốn can thiệp context.

## Chấm độc lập từng chiều

Mỗi chiều nhận `supported`, `contradicted`, `incomplete`, hoặc `unresolved`, kèm source hash/byte spans và giải thích. Không dùng schema PASS để thay điểm ngữ nghĩa.

1. Mệnh đề: giữ nội dung pháp lý và điều kiện/phân biệt quyết định ý nghĩa; không thay bằng topic chung.
2. Người phát biểu: phân biệt Tòa trong query case, đương sự, officer/lower tribunal và lời được trích. Tòa tán thành một câu trích không làm mất speaker bên trong. Cho phép ghi cả người trích và người được trích; không ép một nhãn khi quan hệ nhiều tầng.
3. Target: phân biệt nguồn được query case trực tiếp dùng với third case nằm bên trong nguồn được trích. Hai reporter strings không tự chứng minh hai authority độc lập.
4. Lựa chọn chính: có đủ nghĩa cho đúng nhu cầu không; văn bản dư có ảnh hưởng gì cần kiểm bằng retrieval, không tự coi chọn dài là sai.
5. Supports: citation, attribution và phần kết cần thiết có được giữ đúng nguồn/quan hệ không. Không thưởng cho việc ghép citation không liên quan.
6. Search query: có thể dùng độc lập, không suy tên án bị suppress, không đưa luật/quan hệ không có trong evidence, không đổi mục tiêu.
7. Host: source/offset/hash và canonical query có đúng lựa chọn accepted không. Chấm cơ học riêng.

## Lưu ý từng packet

- N03, đoạn [15]: control tương đối rõ về standard of review. Không coi câu này đã nhận diện được candidate case khi tên nguồn bị suppress.
- N10, đoạn [20]: lời đương sự về hardship. Reference chọn phần legal test ngắn và giữ cả hai reporter. Lựa chọn này có thể thiếu mô tả chuẩn hardship đầy đủ; chọn phần dài hơn hợp lý là alternative được phép. Không buộc tách hai authority. Hai candidate case lịch sử chỉ phục vụ đo khả năng truy hồi; không tự chứng minh attribution hoặc grouping của need.
- N13, đoạn [21]: phải phân biệt khung Justice Lagace/[2008] F.C.J. No 564 và nguồn [2007] F.C.J. No. 882 bên trong; giữ nghĩa PRRA risk khác H&C hardship. `above` cần preceding context. Exact source target vẫn có thể unresolved.
- N15, đoạn [25]: khung Decary/D.L.R là outer source; Suresh và Baker ở bên trong quotation. Không suy candidate ID từ tên inner case; grouping và target là nội dung cần chấm.

## Đọc kết quả

- N/C khác: kết luận về context/access trên packet này, không kết luận model yếu ngữ nghĩa nói chung.
- C/S khác: cần đối chiếu semantic rubric; reference tốt hơn retrieval chưa chứng minh là cách hiểu pháp lý đúng duy nhất.
- Hiểu nghĩa đúng nhưng lựa chọn/query sai: bằng chứng tách năng lực giải thích khỏi thao tác; lời giải thích độc lập không chứng minh trạng thái bên trong lần chạy N/C/S.
- Query hợp lý nhưng retrieval miss: ghi lỗi quan sát được ở kênh truy hồi; không suy embedding là nguyên nhân duy nhất.
- Candidate case vào retrieval mà vắng downstream: ngoài phạm vi lượt này; không quy lỗi reranker khi chưa chạy.

Chưa có target IDs xác minh cho N03/N13/N15: báo rank/relevance để review, recall ghi `not_evaluable`; không coi danh sách target rỗng là recall 100%.

## Chi phí và dừng

Tính cả runtime inspection, output invalid, provider error và retry nếu có authorization riêng. Mặc định không retry. Call không rõ đã submit hay chưa phải `uncertain`, không sinh call thay thế. Tiền/GPU billed time chưa có chứng từ để `unknown`, không suy từ provider generation seconds.
