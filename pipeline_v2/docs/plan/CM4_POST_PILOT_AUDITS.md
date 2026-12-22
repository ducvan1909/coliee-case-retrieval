# Ba audit offline sau pilot Review

## Tổng hợp ngày 22/12/2026

Q4.1 tại `93fe56c`, Q4.2 tại `508b26d`, R3.3 tại `pipeline_v2/reviews/cm4_r33_gold_need_alignment_20261222/` trên máy AG. SHA-256 của STAGE1_LOCK.sha256 là `196a453fba227b214e762c1761f332ef330bd99af7344c8eeb60852c9e0ff244`. Main kiểm 4/4 tệp khóa và 11/11 checksum. Khóa bảo toàn dữ liệu, không xác nhận mọi suy luận về án.

Đối chiếu PAIR_ROWS.csv với STAGE2_PILOT_94_PAIRS.csv bằng query case, need, search query, candidate case, variant và session. Đủ 94 khóa riêng, 2 select, 75 not_select, 17 chưa kết luận. Nối thêm native request ID với TIMELINE.jsonl khớp 77/77 kết luận trong 270 attempt.

Pilot chạy 5/51 search query, mỗi query case một search query. R3.3 gán 10/12 gold cho nhu cầu khác. Đây là đánh giá bổ sung theo need. Ở cả hai biến thể, shortlist có 1/2 gold theo need đầu, hoặc 1/1 nếu chỉ lấy HIGH. Không lấy tỷ lệ này làm ước lượng toàn hệ thống. Cả ba nhóm hoàn tất đôi đều không có gold gắn need đầu trong bảng này.

| Quan hệ | Kết quả và giới hạn |
|---|---|
| 024310 → 064454, HIGH | Footnote 1 có căn cứ định danh. BASELINE loại khi chỉ thấy dấu dẫn ở ngữ cảnh liên quan. CONTEXT chưa kết luận, đoạn lặp cuối ở 044929. Không khẳng định hết lặp sẽ tạo TP. |
| 016438 → 026334, MEDIUM_HIGH | Ngoài cả hai shortlist. Chưa xác lập tầng mất. Đoạn lặp CONTEXT ở 016657 không giải thích việc thiếu 026334. |
| 028250 → 063754 | AG gắn với nhu cầu khác. Việc loại ở nhu cầu đầu phù hợp với bằng chứng án cùng trích nguồn khác. |
| 028250 → 003821 và 004608 | Vẫn 2 FP chính thức. Hai bản gần trùng và phù hợp nguồn được trích. Bỏ marker che và chuẩn hóa khoảng trắng chỉ để so văn bản cho thấy chuỗi 3.198 từ giữ nguyên thứ tự trong chuỗi 3.201 từ. Cả hai tệp thiếu chuỗi 1387. Không xác nhận số hiệu từ tương đồng, gộp ID hoặc sửa nhãn. |

Ba đoạn lặp gồm 13 + 7 + 6 request, chi phí quan sát 0,00608634 USD. Không có bằng chứng bỏ được toàn bộ. 33 unresolved khác 17 chưa kết luận. Chấm kết quả quan sát theo ID bằng 2TP/(2TP+FP+FN) khi mẫu số dương. F1 quan sát bằng 0 dù precision có thể không xác định. Báo riêng số chưa kết luận và không suy điểm cuối của phiên dở.

## Đã duyệt ngày 22/12 · [Hướng dẫn triển khai offline](CM4_Q43_Q44_R34_OFFLINE.md)

1. **Q4.3 · Codex Review.** Thử tra đúng nội dung chú thích và câu dẫn theo need trước kết luận âm. Đối chiếu chỉ dẫn, đích, quyền, source hash, offsets, payload sau fit và receipt mô phỏng. So với hiện trạng trên 024310, thêm đối chứng chú thích sai, án cùng trích, dẫn gián tiếp, thiếu quyền và chú thích bị cắt. Báo evidence mới, token, khả năng chặn nhầm và phần UNKNOWN. Không bắt buộc số hiệu, không tự cấp quyền, không bật profile toàn cục.
2. **Q4.4 · Codex Runtime.** Chạy lại timeline bằng bộ phát hiện chỉ ghi nhận, dùng thông tin đến từng bước. Theo dõi vùng hiển thị, quyền, chủ thể, mục tiêu và kết luận kể cả khi xoay ref. Đo vị trí cảnh báo trên ba đoạn lặp và cảnh báo dư trên bảy phiên hoàn tất. Không cấm đọc, tự kết luận hay tính savings giả định. Tách trường hợp cần đổi nguồn đọc khỏi trường hợp chỉ thiếu bằng chứng định danh.
3. **R3.4 · AG.** Dùng bảng khóa và capture B2 cũ để truy 026334 từ raw đến shortlist, ghi tầng cuối có bằng chứng và UNKNOWN nếu thiếu. Đối chiếu coverage đúng need cho 12 gold trên 51 search query đã có, tách mức tin cậy và đếm một lần mỗi quan hệ query case–gold. Đề xuất mẫu đánh giá có dương tính và đối chứng dựa trên need, khóa trước verdict. Không chạy thêm Review, retrieval hoặc rerank. Nếu chọn theo nhãn thì chỉ dùng làm tập chẩn đoán.

Các prompt bên dưới là lịch sử của ba audit đã hoàn tất.

Đã duyệt 21/12/2026. Chạy song song, độc lập. Hoãn mở rộng 46 nhóm và hoãn cả resume lẫn chạy lại ba phiên dở. Case Profile và Advisory giữ OFF. Không sửa prompt, runtime, pins, nhãn hoặc gói vận hành. Không prepare, inference, retrieval, rerank hay deploy. Không tự chuyển sang triển khai sau audit.

## Đầu vào và quy tắc chung cho ba prompt

- Đọc AGENTS.md và CM4_CURRENT.md. Kế hoạch lấy từ main. Runtime của pilot tại `a4544ef`. Gói đánh giá tại `0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/`. Dùng git show hoặc checkout chỉ đọc. Không merge nhánh khác. Nguồn pilot dừng tại `E:/r3b/p`, chỉ đọc. Không khởi tạo controller hoặc gọi resume để lấy dữ liệu. Không dùng p4_locked_final.json có lỗi alias.
- Kiểm input digest và nguồn gốc trước khi nối. LOCKED_OUTPUTS.json có SHA-256 `878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004`. R3.3 chỉ mở file này sau khi khóa ánh xạ. Không đọc kết quả audit khác trước khi khóa đầu ra riêng. Ghi rõ nhãn hoặc kết quả từng biết, không tuyên bố đánh giá mù nếu đã tiếp xúc.
- Dùng query case ID, need_id, search_query_id, candidate case ID, variant và session_id khi có. Với attempt thêm native request ID và attempt ID. Giữ hash nguồn, byte offsets UTF-8 và ref trong bằng chứng host. Không nối chỉ bằng alias hay native request ID. Thiếu liên kết thì ghi UNKNOWN cùng nguyên nhân.
- Mỗi bên xuất REPORT.md, bảng máy đọc được, checksum, lệnh tái hiện, giới hạn và kiểm độc lập trong thư mục riêng. Không commit dữ liệu nguồn lớn, credential, cache hoặc ledger. Codex dùng .venv/Scripts/python.exe, phân công implementer và tester độc lập theo AGENTS.md, chỉ sửa trong thư mục được giao, commit và push nhánh riêng. AG giữ gói mới tại máy vận hành. Main cập nhật trạng thái chung sau khi nhận đủ báo cáo.

## Prompt Codex Review · Q4.1

Tiếp tục trên codex/review-quality tại c039e3c. Chỉ ghi pipeline_v2/reviews/cm4_q41_citation_audit/. Mục tiêu là xác định model có căn cứ nào để quy một đoạn trích cho đúng candidate case.

1. Dựng bảng 49 + 45 cặp từ shortlist và kết luận chính tắc. Đối chiếu 43 + 34 kết luận và 6 + 11 cặp chưa kết luận. Tách select, not_select, chưa kết luận. Kiểm lại chênh lệch nếu số liệu khác.
2. Phân tích sâu 028250 với 003821, 004608, 063754 và 024310 với 064454, 092108 ở cả hai biến thể khi có. Ghi rõ nếu ngoài shortlist. Kiểm cả các quyết định khác nhau trên cùng candidate case.
3. Truy từ need đến citation và chủ thể, đối chiếu nguyên văn với evidence sau fit, receipt, quyền cite và reason tại thời điểm quyết định. Phân biệt chính án, án được trích, nhận định của tòa và lập luận các bên. Đối chiếu số hiệu, ngày, tên, thẩm phán, pinpoint. Không suy cùng án từ câu chữ giống nhau. Ghi riêng thông tin chỉ tìm thấy khi kiểm nguồn offline.
4. Khóa bảng nhận định trước khi nối EVALUATION.json. Dùng Case Profile hiện có offline để kiểm trường nào bổ sung bằng chứng phân biệt, trường sai hoặc xung đột, phần chưa xác định. Không coi thông tin thêm là verdict đã đổi. Trả bảng giả thuyết, bằng chứng ủng hộ và phản bác, thay đổi nhỏ nhất đáng thử.

## Prompt Codex Runtime · Q4.2

Tiếp tục trên codex/r32b-runtime-compat tại a4544ef. Chỉ ghi pipeline_v2/reviews/cm4_q42_review_loop_audit/. Không sửa worker. Mục tiêu là tìm nguyên nhân đọc lặp và phân biệt chi phí quan sát với chi phí có thể tránh.

1. Dựng timeline 270 attempt của 10 phiên từ registry, journal, payload sau fit, action, receipt và state. Đối chiếu REGISTRY_AUDIT.json và EFFICIENCY.json. Tính prefix riêng một lần. Kiểm 1.086.810 input, 18.224 output, 121.600 cached token và 0,10330083 USD mới. Ghi HTTP elapsed riêng với wall, CPU, RAM. Dữ liệu không có giữ UNKNOWN.
2. Tại từng bước đo hợp khoảng byte theo đúng nguồn, chủ thể và quyền. Tách đang hiển thị, từng giao nhưng đã ra khỏi context, mới một phần, mới hoàn toàn và thiếu proof. Kiểm thay đổi về grant, quyền cite, menu, pending, evidence, kết luận và need. Phân biệt host lặp nội dung với model chủ động đọc lại. Đọc trùng có thể cần thiết.
3. Phân tích 024310 BASELINE 50 request, CONTEXT 17 và 016438 CONTEXT 33. Xác định thời điểm đầu tiên không tiến triển, lệnh trước/sau, lý do dừng, deadline và giới hạn. Không mặc định deadline do vòng lặp. So với 7 phiên hoàn tất. Kiểm trường hợp quy tắc chống lặp có thể cản trở đọc hợp lệ.
4. Tổng hợp 10 phiên, tách riêng 3 nhóm hoàn tất đôi 053591, 038947, 028250. Giữ lỗi, retry và UNKNOWN. Không tính dừng sớm là tiết kiệm. Báo khoảng chi phí liên quan từng nguyên nhân và mức chắc chắn. Không tuyên bố request bỏ được nếu thiếu đối chứng. Không mở lại đề xuất bỏ 12 thao tác.

## Prompt AG · R3.3

Chỉ ghi gói mới pipeline_v2/reviews/cm4_r33_gold_need_alignment_<date>/. Dùng nguồn Survey đã khóa của 5 query case, inventory PRE_REVIEW_SOURCES_51_GROUPS.csv, corpus đúng hash và gold chính thức. Không dùng shortlist, verdict, reason hoặc nhãn suy luận từ Review để lập ánh xạ ban đầu.

1. Kiểm đủ 5 query case, 12 quan hệ gold và danh sách need đầy đủ sau Survey. Nối từng need với search query theo lineage. Xác định search query đầu theo inventory. Không đồng nhất số need với số search query.
2. Với từng gold, tìm bằng chứng nguyên văn cho mọi need có thể liên quan. Cho phép quan hệ nhiều-nhiều. Ghi citation, chủ thể, pinpoint, hash, offsets, căn cứ và mức chắc chắn. Phân loại có căn cứ cho need đầu, chỉ có căn cứ cho need khác, chưa thấy need tương ứng hoặc chưa đủ bằng chứng. Không suy vắng mặt từ regex hoặc từ việc thiếu hit.
3. Kiểm độc lập các liên kết, ghi bất đồng và khóa bảng bằng SHA-256 trước khi nối kết quả pilot. Đây là nhãn phân tích bổ sung. Giữ nguyên gold chính thức. Nếu thiếu nguồn, khóa phần xác minh được, nêu rõ phần chưa thể chấm.
4. Sau khóa mới nối 94 cặp với output chính tắc, so với EVALUATION.json. Tách ngoài shortlist, đã loại, chưa kết luận và đã chọn. Báo cả 12 gold theo query case và tập có căn cứ theo need đầu với mẫu số rõ ràng, không ép UNKNOWN thành âm tính. Nếu không có mẫu số hợp lệ ghi N/A. Không suy F1 toàn pipeline. Không mở thêm 46 nhóm Review.

## Điểm hội tụ

Main đối chiếu ba bảng đã khóa theo khóa chung. Ưu tiên sửa vấn đề có bằng chứng trên đúng need, có thể kiểm hồi quy và không cắt quyền đọc cần thiết. Báo riêng chất lượng, chi phí, rủi ro bỏ sót và bất đồng. Chỉ trình lựa chọn tiếp theo sau khi phân biệt sai phạm vi chấm, thiếu candidate case, thiếu evidence, sai attribution và vòng lặp.
