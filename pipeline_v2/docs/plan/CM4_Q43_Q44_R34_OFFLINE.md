# Q4.3, Q4.4 và R3.4 · Ba nhiệm vụ song song đã duyệt ngày 22/12/2026

## Tổng hợp sau nghiệm thu offline ngày 22/12

Main đối chiếu BENCHMARK.csv của Q4.3 tại `3f42806`, PREDICTIONS.jsonl của Q4.4 tại `a407fd9` và bảng R3.4 trong pipeline_v2/reviews/cm4_r34_need_coverage_20261222/ trên máy AG. Chưa có bằng chứng thay đổi verdict hoặc tiết kiệm live.

- Q4.3 tìm đúng cùng một thân Footnote 1 dài 64 byte ở hai snapshot BASELINE của 024310. Offer 213 byte, 149 byte ngoài đích, mỗi DTO tăng 92 token. Đây là nội dung từng giao nhưng vắng trong payload hiện tại. Ba snapshot 028250 không có offer bao trùm. Fitter vận hành, delivery và quyền cite chưa được xác nhận. Một fixture có trích dẫn trong chú thích bị bỏ sót.
- Q4.4 có 10 dòng cảnh báo trong một đoạn, phát hiện sau request 41. Hai đoạn còn lại luân phiên quyền cite hiện trên menu. Đếm action có 31 dòng, bắt 3/3 đoạn nhưng cảnh báo cả ở bước 10 và 27 khi coverage còn đổi. Cả hai không cảnh báo trong 170 request của bảy phiên hoàn tất. Không coi từng cảnh báo là một lần lặp độc lập hay request bỏ được.
- R3.4 có 24 liên kết. CONTEXT giữ 8, thêm 3, mất 1 so với BASELINE. Coverage đúng need theo quan hệ duy nhất tăng 5/12 lên 6/12 nhờ 016438 → 033345 ở search query thứ 5. Nhóm HIGH cùng đạt 5/7. Hai ID 003821 và 004608 vẫn là FP chính thức, chưa đủ căn cứ làm đối chứng âm ngữ nghĩa. Giữ nguyên bảng khóa gốc.

## Đã duyệt ngày 22/12 · [Phạm vi, nghiệm thu và prompt offline](CM4_Q43B_Q44B_R35_OFFLINE.md)

1. **Q4.3b · Codex Review.** Dùng fitter và schema native đúng revision trong môi trường cách ly, HTTP giả. Đo chênh lệch token toàn request, quyền đọc và cite, evidence mất sau fit, receipt mô phỏng và chi phí lượt đọc bổ sung nếu có. So đường cũ với offer hợp lệ. Không thu hẹp window vượt contract. Bổ sung đối chứng phân biệt chú thích của query case có chứa trích dẫn với chú thích thuộc văn bản được trích. Không đổi runtime hoặc tự cấp quyền.
2. **Q4.4b · Codex Runtime.** Tách cảnh báo quay lại các trạng thái từng thấy khỏi xác nhận có quyền mới. Đối soát sự kiện grant bền vững với menu, bằng chứng mới và chủ thể. Thiếu proof giữ UNKNOWN. So với cả hai đường cũ trên 270 attempt, giữ kiểm prefix và phản ví dụ bước 10/27, thêm fixture cấp lại quyền hợp lệ. Chỉ quan sát, không đổi menu hoặc dừng request.
3. **R3.5 · AG.** Kiểm khả thi bằng nguồn chỉ đọc cho 10 cặp ngoài pilot cũ thuộc 9 search query, tối đa 18 phiên logic nếu chạy cả hai phía. Đếm toàn shortlist thực tế. Xác minh prefix trước từng search query, ảnh hưởng Review trước đó, quyền, lineage và mức so sánh được khi cố định lịch sử. Controller tại a4544ef, controller.py dòng 138, ràng buộc 10 phiên cho 5 query case, mỗi query case một cặp. Báo khoảng cách hợp đồng và phạm vi nhỏ nhất hữu ích. Không sửa allowlist, tạo campaign, prepare, seal hoặc chạy thật. Tạo bảng phụ phân biệt âm theo ID và mơ hồ ngữ nghĩa, không sửa khóa cũ.

Các lệnh giao việc phía dưới ghi lại phạm vi ba mốc đã hoàn tất.

## Quy tắc chung

Đọc AGENTS.md, CM4_CURRENT.md trên main và [kết quả ba audit](CM4_POST_PILOT_AUDITS.md). Dùng đúng base riêng, không merge nhánh khác. Ba bên bắt đầu độc lập. Không dùng kết quả mới của bên khác để chỉnh trước khi khóa đầu ra riêng.

Chỉ offline. Hoãn inference, mở rộng 46 nhóm và mọi chạy lại hoặc resume ba phiên dở. Không prepare, seal, gọi provider, retrieval, rerank hoặc deploy. Giữ Case Profile và Advisory OFF. Không sửa runtime, prompt vận hành, guard, quyền, pins, snapshot, ledger, báo cáo lịch sử hoặc nhãn. Không khởi tạo controller trên pilot thật. Dùng nguồn dừng E:/r3b/p chỉ đọc nếu cần. Fixture và mock có root riêng.

Runtime tham chiếu a4544ef. Gói pilot tại 0d1d5b4, pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/. SHA-256 của LOCKED_OUTPUTS.json là 878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004. Loại p4_locked_final.json lỗi alias. Kiểm digest đầu vào. Nối theo query case, need, search query, candidate case, variant và session khi có. Với attempt thêm native request ID và attempt ID. Dữ liệu thiếu giữ UNKNOWN. Không dùng giá trị gold, ID cụ thể hoặc kết quả cuối làm điều kiện trong thuật toán.

Codex phân công implementer và tester độc lập theo AGENTS.md, ưu tiên tester_advanced cho trạng thái hoặc quyền. Kiểm bản cuối bằng .venv/Scripts/python.exe. Chỉ sửa trong hai thư mục được giao mỗi nhánh. Commit và push riêng. AG giữ gói mới tại máy vận hành. Mỗi bên bàn giao REPORT.md, CLI tái hiện, bảng máy đọc được, checksum đầu vào/đầu ra, kiểm độc lập và giới hạn. Không commit nguồn lớn hoặc credential. Main tổng hợp sau ba báo cáo. Dừng ở phạm vi được giao kể cả khi kết quả tốt.

## Prompt Codex Review · Q4.3 · Tìm evidence bổ trợ theo need

Nhánh codex/review-quality từ 93fe56c. Đọc reviews/cm4_q41_citation_audit/ dưới pipeline_v2. Chỉ ghi pipeline_v2/experiments/cm4_q43_targeted_read/ và pipeline_v2/reviews/cm4_q43_targeted_read/.

1. Dựng prototype chạy được. Đầu vào là need, dấu dẫn, nguồn và quyền tại thời điểm đang xét. Tái dùng Source Index nếu phù hợp. Tìm thân chú thích, câu dẫn và tiền ngữ liên quan. Giữ liên kết từ dấu dẫn đến đúng đích, source hash, byte offsets UTF-8, chủ thể và loại quan hệ ở host. Nếu có nhiều đích hợp lý, ghi mơ hồ. Không tự chọn theo từ khóa trùng. Không đưa hash hoặc metadata nội bộ vào phần cho model.
2. Tách trạng thái tìm thấy, có quyền đọc, còn sau fit, có receipt mô phỏng và đủ điều kiện cite. Nếu thiếu quyền, chỉ ghi nhu cầu xin đọc vào bảng chẩn đoán. Không đưa nguyên văn ngoài quyền vào payload. Không suy delivery từ metadata. Không biến việc thiếu số hiệu hoặc việc candidate case dẫn một án khác thành lý do tự loại.
3. Đối chiếu payload gốc với gợi ý đọc có mục tiêu trên 024310 → 064454. Kiểm riêng Footnote 1 và bốn nguyên tắc. BASELINE có quyết định, CONTEXT chưa kết luận nên không dựng verdict giả. Dùng 092108, nhóm 028250 và fixture để kiểm án cùng trích, trích gián tiếp, chú thích trùng số, sai nguồn, chỉ có heading, thiếu quyền, dấu UTF-8 và mất đoạn khi fit.
4. Báo từng ca đúng đích, sai đích, bỏ sót, mơ hồ, evidence mới, ref cũ bị đẩy khỏi payload, delta token trước/sau fit bằng tokenizer pin khi có, CPU và giới hạn. Tách replay lịch sử và fixture. Test độc lập phải phát hiện sai binding, không cho lộ text ngoài quyền hay ghi receipt cho đoạn bị cắt. Nếu không thể tái dựng fitter đúng phiên bản, ghi UNKNOWN ở tầng đó. Không tuyên bố tăng TP.

## Prompt Codex Runtime · Q4.4 · Phát hiện đọc lặp chỉ để đo

Nhánh codex/r32b-runtime-compat từ 508b26d. Đọc pipeline_v2/reviews/cm4_q42_review_loop_audit/ gồm TIMELINE.jsonl, INTERVALS.jsonl, SUMMARY.json và bằng chứng tiến triển. Chỉ ghi pipeline_v2/experiments/cm4_q44_progress/ và pipeline_v2/reviews/cm4_q44_progress/.

1. Dựng detector offline xử lý tuần tự 270 attempt của 10 phiên. Tách state theo session, need và candidate case. Ghi thời điểm cảnh báo sau bước t và dữ liệu sẵn có trước t+1. Không dùng next_action, nguyên nhân dừng, số bước còn lại, verdict tương lai hoặc nhãn đoạn lặp. Kiểm kết quả trên mọi prefix giống kết quả đến cùng bước khi chạy đủ phiên.
2. So với cách đơn giản chỉ so tên action. Theo dõi hợp khoảng byte theo nguồn và quyền, nội dung rời context rồi quay lại, thay đổi grant, quyền cite, mục tiêu, chủ thể, trạng thái và kết luận. Phân biệt luân phiên ref không tăng thông tin với đọc lại có ích. Không coi một bước điều hướng hoặc không có byte mới là đủ để kết luận. Ghi lý do và phạm vi bằng chứng từng cảnh báo. Không can thiệp menu, tự kết luận, chặn gửi hoặc cắt quyền.
3. Ghi cấu hình và ngưỡng trước khi chấm. Dùng ba đoạn Q4.2 làm mốc đối chiếu đã biết, không gọi là đánh giá mù. 024310 BASELINE 38–50, CONTEXT 11–17, 016438 CONTEXT 28–33. Báo cảnh báo đầu, độ trễ, cảnh báo trước đoạn, đoạn bỏ sót và cảnh báo trên bảy phiên hoàn tất. Kiểm từng phản ví dụ trước khi gọi cảnh báo sai. Đặc biệt kiểm bước 10 và 27 của hai phiên CONTEXT tương ứng có thay đổi coverage.
4. Test đổi alias, xoay target, grant mới, mở lại nội dung cần thiết, proof thiếu, chuyển session, thay đổi phần tương lai và replay xác định. Báo CPU, RAM, thời gian mỗi bước, chi phí quan sát từ cảnh báo đến cuối đoạn và mẫu số. 26 request, 0,00608634 USD là số quan sát của ba đoạn. Chưa có căn cứ bỏ request hoặc quy deadline cho vòng lặp.

## Prompt AG · R3.4 · Đo retrieval theo đúng need

Chỉ tạo pipeline_v2/reviews/cm4_r34_need_coverage_<date>/. Dùng capture B2 đã khóa, inventory PRE_REVIEW_SOURCES_51_GROUPS.csv và pipeline_v2/reviews/cm4_r33_gold_need_alignment_20261222/. SHA-256 của STAGE1_LOCK.sha256 là 196a453fba227b214e762c1761f332ef330bd99af7344c8eeb60852c9e0ff244. Kiểm bốn tệp khóa, lineage 51 search query và 12 quan hệ gold. Không sửa mapping để khớp kết quả.

1. Dựng bảng nhiều-nhiều theo matched_need_ids, matched_sq_orders và evidence trong bản chi tiết. Không ghép tích Descartes. Tách quan hệ trực tiếp, cùng trích nguồn khác và chưa chắc chắn. Ghi riêng căn cứ ở vùng no_search_needed. Nếu thiếu liên kết thì để UNKNOWN. Không coi mọi need không có nhãn là âm tính.
2. So BASELINE và CONTEXT trên cùng 51 search query đã lưu. Kiểm 102 shortlist và thứ tự hit ref theo artifact gốc. Cho mỗi quan hệ query case–gold, tách có ở đúng need, chỉ có ở need khác, vắng mặt và thiếu dữ liệu. Báo thứ hạng, passage, gain/loss, coverage theo mức tin cậy từng liên kết. Tách chỉ số theo search query khỏi tổng quan hệ duy nhất, mỗi quan hệ chỉ tính một lần dù khớp nhiều need. Đối chiếu lại số toàn query case 7/12 và 8/12, giải trình sai lệch.
3. Truy 016438 → 026334 tại search query đầu từ raw từng nguồn, union, pool, điểm, hạng và Top 10. Ghi tầng cuối xác minh được và tầng đầu chứng minh bị mất. Thiếu capture thì không quy nguyên nhân. Kiểm thêm 053591 → 036378 có vào đúng need và 028250 → 063754 có chỉ là hit chéo need hay không. Giữ 003821 và 004608 là hai ID riêng.
4. Đề xuất tập chẩn đoán gồm gold vào cả hai shortlist, gold chỉ vào một phía, hit chéo need và đối chứng có căn cứ nếu có. Khóa quy tắc, danh sách, SHA-256 trước khi nối verdict. Tách năm nhóm đã biết kết quả. Không dùng tập chọn theo nhãn để ước lượng F1 chung. Kiểm độc lập phép đếm và từng gain/loss. Không chạy Review mới.

## Quyết định sau khi có kết quả

Đối chiếu bằng chứng mới, nguy cơ mất evidence hoặc cảnh báo nhầm, chi phí và độ phủ đúng need. Báo riêng khả năng áp dụng trên dữ liệu thật và điều chỉ chứng minh bằng fixture. Việc tích hợp, đổi policy hoặc chạy pilot tiếp cần quyết định riêng.
