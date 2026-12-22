# Q4.3b, Q4.4b và R3.5 · Ba nhiệm vụ offline đã duyệt ngày 22/12/2026

## Kết quả ngày 22/12

- Q4.3b tại `3960204`. Hai đường đọc mô phỏng thêm một request mỗi đường, tăng 4.474 và 4.870 input token. Với 024310 → 064454, window chứa p.229 đi vào payload kế tiếp nhưng 437 byte [1053,1490) chứa p.299 biến mất. 092108 giữ ref cũ nhưng vốn không có p.299 trong query evidence. Chưa xác định tầng gây mất. Kiểm mutation sau freeze chưa chứng minh native partial cut hoặc đầy đủ quyền cite và Source Gate.
- Q4.4b tại `e690cb8`. Phát hiện nghi vấn sau bước 39, 16 và 31 trên ba đoạn đã biết. 17 dòng cảnh báo, không cảnh báo trên 170 request thuộc các phiên hoàn tất. Quyền bền vững UNKNOWN. Chỉ 14 bước còn lại sau cảnh báo đầu tiên trong ba đoạn, phí quan sát 0,002953560 USD. Không coi là tiết kiệm. Giữ prototype để đo offline.
- R3.5 tại pipeline_v2/reviews/cm4_r35_prefix_feasibility_20261222/. Main kiểm 7/7 checksum. Lọc 9 dòng UNEXPOSED_DIAGNOSTIC trong STAGE2_PREFIX_DEPENDENCIES.csv. Có 8 dòng current_top10_overlap_concluded khác rỗng và 7 dòng có ít nhất một danh sách khác rỗng trong target_prior_conclusions, khác số 7 và 6 trong REPORT.md. Đây là trùng ID qua nhu cầu, chưa chứng minh tái sử dụng verdict sai.
- Biên sự kiện có ở 9/9 dòng. run_r35_analysis.py gán cố định local_prefix_comparable=True, verify_r35.py kiểm giá trị này. manifest_boundary_check là N/A cho cả chín. Khả năng so sánh từ cùng state vẫn cần bằng chứng riêng. Chưa phê duyệt runner hoặc pilot.
- Phương án AG có 6 phiên, 58 lượt candidate case. 053591 SQ3 chưa trùng kết luận. 016438 SQ5 đã có not_select cho 033345 ở nhu cầu khác. 053591 SQ8 đã có select cho 038147, còn 036378 chưa có. SQ8 phải dùng prefix lịch sử độc lập nếu đo cục bộ. Không chuyển state mới từ SQ3 vào SQ8. Hai ID 003821 và 004608 vẫn là FP theo nhãn chính thức, không lấy làm đối chứng âm ngữ nghĩa.

## Đã duyệt ngày 22/12 · [Hướng dẫn Q4.3c và R3.5.1](CM4_Q43C_R351_OFFLINE.md)

1. **Q4.3c offline.** Xác định tầng đầu làm mất context từ chọn đoạn, dựng packet đến fitter và serialization. Trên fixture cách ly so đường cũ với giữ đồng thời dấu dẫn, thân chú thích và đoạn đối chiếu theo quyền. Kiểm cả trường hợp thiếu chỗ, native partial cut, Source Gate và quyền cite sau receipt giả. Nếu không giữ được, báo xung đột thay vì âm thầm thay evidence. Đếm đầy đủ request và token. Không thay runtime.
2. **R3.5.1 offline.** AG đối soát bằng gói bổ sung, giữ nguyên gói gốc. Tính lại overlap từ sự kiện và shortlist từng phía. Kiểm prefix gốc, hash theo định dạng, trạng thái trước admission, nguồn quyền, tác động kết luận cũ, ngân sách và khả năng tách hai phía. Tách dữ liệu sẵn có, khả năng replay và hỗ trợ runner. Thiếu proof giữ UNKNOWN. Ưu tiên ba nhóm đề xuất, đối chiếu cả chín. Không prepare hoặc chạy lại.
3. **Giữ Q4.4b ở chế độ quan sát offline.** Chưa đổi hành động model hoặc chính sách dừng. Hoãn R3.6 và inference đến khi đối soát xong và có quyết định mới.

Phần dưới ghi phạm vi đã giao của ba nhiệm vụ trước.

## Phạm vi chung

Đọc AGENTS.md, CM4_CURRENT.md và [kết quả vòng trước](CM4_Q43_Q44_R34_OFFLINE.md) từ main. Đọc kế hoạch bằng git show nếu nhánh riêng chưa có. Chạy độc lập, không merge các nhánh. Không dùng kết quả mới của bên khác để chỉnh trước khi khóa đầu ra.

Hoãn tích hợp runtime và inference. Không sửa prompt vận hành, menu, guard, quyền, pins, gold, dữ liệu lịch sử hoặc cấu hình chạy. Case Profile và Advisory OFF. Không prepare campaign, seal, resume, chạy lại ba phiên dở, mở rộng 46 nhóm, gọi provider, retrieval, rerank hoặc deploy. Không mở controller trên E:/r3b/p. Chỉ đọc dữ liệu đã dừng, xác minh digest trước và sau. Dùng root mới cách ly cho fixture.

Pilot tham chiếu a4544ef. Bảng đánh giá tại 0d1d5b4. Nối theo query case, need, search query, candidate case, variant và session khi có. Thêm native request ID và attempt ID khi đối chiếu attempt. Không nối chỉ theo alias. Tách dữ liệu quan sát, mô phỏng và UNKNOWN. Không dùng gold, mã án hoặc kết quả tương lai để điều khiển thuật toán.

Codex Main giao implementer và tester_advanced độc lập theo AGENTS.md, kiểm bản cuối bằng .venv/Scripts/python.exe. Chỉ thêm hoặc sửa trong hai thư mục mới mỗi nhánh. Giữ nguyên prototype cũ làm đối chứng. Commit và push nhánh riêng. AG lưu gói mới tại máy vận hành. Mỗi bên bàn giao REPORT.md, lệnh tái hiện, bảng máy đọc được, checksum, kiểm độc lập, chi phí đo được, giới hạn và đề xuất. Không commit bí mật, ledger, cache hoặc nguồn lớn. Báo blocker theo từng lớp và hoàn tất phần còn kiểm được. Dừng sau mốc được giao.

## Prompt Codex Review · Q4.3b

Nhánh codex/review-quality từ 3f428068f0756ee9a40abd1a989656bcd6027c74. Đọc REPORT.md, AG_HANDOFF.md, BENCHMARK.csv của cm4_q43_targeted_read và SCHEMA.md. Chỉ ghi pipeline_v2/experiments/cm4_q43b_native_read/ và pipeline_v2/reviews/cm4_q43b_native_read/.

**Câu hỏi.** Với một offer hợp lệ, model có thể nhận lại đúng evidence cần thiết trong giới hạn context và có quyền cite nào sau hành động?

1. Dựng harness cách ly. Dùng fitter, schema, tokenizer và mã nguồn native đúng revision của từng snapshot khi xác minh được. Chặn mạng và mock tại biên HTTP. Giữ nguyên đường xử lý receipt và commit trong fixture. Không dùng DTO để kết luận native PASS. Ghi digest phiên bản thực dùng và phần thay bằng mock.
2. Đối chiếu cùng trạng thái trước quyết định, cùng cap giữa payload gốc và đường đọc đúng offer. Tách đường không đọc, đường đọc lại và request tiếp theo chứa evidence. Nếu phải mô phỏng hành động thì ghi rõ. Không sửa ledger gốc. Báo token toàn request từng bước và tổng delta trên cùng phạm vi, số request bổ sung, ref cũ mất, bytes mới hiển thị và bytes nguồn mới. Tách chi phí thực thi local khỏi ước lượng provider.
3. Kiểm 024310 → 064454 và 092108 ở BASELINE. Dấu dẫn phải trỏ đúng thân Footnote 1 [1771,1835), trong window [1641,1854). Giữ quyền theo offer 213 byte. Không tự cấp window 64 byte. Đối chiếu bốn nguyên tắc, p.229 và p.299. Hai phiên bản ghi CONTEXT chưa có kết luận cho các cặp này. Không dựng verdict thay thế. Với 028250 → 003821, 004608, 063754 ở CONTEXT, không được thêm text khi thiếu offer.
4. Tách phát hiện đích, quyền đọc, text sau fit, receipt mô phỏng, delivery và quyền cite tại đúng bước. Thử cắt một phần hoặc toàn bộ, sai nguồn, thiếu proof, stale receipt, trùng số chú thích. Phân biệt chú thích của query case chứa quotation với chú thích nằm trong nguồn được trích. Giữ UNKNOWN nếu không xác minh được chủ thể.
5. Đối chiếu ma trận 20 ca cũ và ca mới. Không rò text ngoài quyền, không ghi delivery sai, không suy quyền cite từ việc nhìn thấy. Báo giới hạn khi không tái dựng được native. Nêu rõ có đủ căn cứ đề nghị thử tích hợp hay chưa. Không tuyên bố tăng TP.

## Prompt Codex Runtime · Q4.4b

Nhánh codex/r32b-runtime-compat từ a407fd91ea81ec4fa8443c384e0c5946436db359. Đọc cm4_q44_progress và cm4_q42_review_loop_audit, gồm cấu hình, prediction, timeline, interval và kiểm độc lập. Chỉ ghi pipeline_v2/experiments/cm4_q44b_cycles/ và pipeline_v2/reviews/cm4_q44b_cycles/.

**Câu hỏi.** Có nhận ra trạng thái lặp khi ref và menu luân phiên mà vẫn bảo vệ lần cấp quyền hoặc bổ sung evidence có ý nghĩa không?

1. Dựng observer chỉ ghi nhận. Tách thay đổi menu hiện tại, sự kiện cấp hoặc cấp lại quyền bền vững, nội dung hiện lại, coverage mới và tiến triển kết luận. Dùng journal chỉ đọc nếu cần để kiểm sự kiện quyền. Khi thiếu proof, giữ quyền UNKNOWN. Có thể báo nghi vấn chu kỳ riêng, không khẳng định quyền không đổi. Không dùng lịch sử đã thấy để tự cấp quyền.
2. Theo dõi trạng thái theo session, need, candidate case, chủ thể và nguồn. Chuẩn hóa ref qua binding và khoảng byte. Thử chu kỳ hai, ba mục tiêu, alias khác cùng span, grant hết hiệu lực rồi cấp lại, đổi chủ thể, đổi scope, context bị đẩy ra rồi cần đọc lại. Không coi mọi thay đổi menu là tiến triển hoặc mọi revisit là thừa.
3. Khóa cấu hình và mã trước khi chấm. Chỉ dùng thông tin có đến cuối bước t, cảnh báo trước t+1. Kiểm mọi prefix, thay đổi hậu tố, không rò giữa session. So với cả Q4.4 và baseline đếm action cũ trên cùng 270 attempt. Ghi mọi lần sửa sau chấm. Đây là tập chẩn đoán đã biết.
4. Báo vị trí và độ trễ ở 024310 BASELINE 38–50, 024310 CONTEXT 11–17 và 016438 CONTEXT 28–33. Kiểm riêng bước 10 và 27 của hai phiên CONTEXT, các cảnh báo sớm, 170 request của bảy phiên hoàn tất và phản ví dụ có quyền mới. Tách số đoạn khỏi số dòng cảnh báo, cảnh báo khả nghi khỏi phát hiện có đủ proof. Đo CPU, RAM, độ trễ và chi phí quan sát. Không quy thành savings.
5. Báo cả miss và cảnh báo dư. Chỉ đề xuất mức sử dụng phù hợp sau kiểm độc lập. Không thay hành động, chặn gửi, cắt quyền hoặc tự kết luận.

## Prompt AG · R3.5

Chỉ ghi gói mới pipeline_v2/reviews/cm4_r35_prefix_feasibility_<date>/. Đọc gói cm4_r34_need_coverage_20261222, khóa Stage 3, capture B2, lineage R3.3 và code tại a4544ef. Chỉ kiểm bằng tệp đã có. Không chạy CLI vận hành hoặc viết runner.

**Câu hỏi.** Những search query nào có thể so BASELINE với CONTEXT khi hai phía dùng cùng lịch sử đã xác minh, và còn thiếu gì để chuẩn bị pilot sau này?

1. Kiểm 15 cặp, tách 5 cặp đã tiếp xúc pilot. Đối chiếu 10 cặp còn lại với 9 search query duy nhất. Lập bảng từng phía, tối đa 18 phiên logic. Đếm toàn bộ candidate case trong từng shortlist, số passage, cặp chung và khác. Không lấy số cặp chẩn đoán làm số phiên hay request. Tách hit chéo need và điểm chính thức. Giữ 003821 và 004608 riêng, đánh dấu mơ hồ ngữ nghĩa trong bảng phụ.
2. Với từng search query xác minh runtime, PLAN, source, lineage, biên ngay trước request_admitted tương ứng, prefix digest, state, hồi phục, quyền và usage kế thừa. Ghi phụ thuộc Review trước đó, candidate case đã xử lý, evidence, quyết định, cache và ngân sách còn lại. Không kế thừa verdict của chính bước đang thử hay đọc tương lai. Không giả định hai phía có state giống nhau khi thiếu bằng chứng.
3. Phân biệt so sánh cục bộ trên prefix lịch sử cố định với hiệu ứng toàn luồng khi các quyết định trước thay đổi. Đánh dấu khả thi về dữ liệu, phụ thuộc chưa giải quyết hoặc UNKNOWN theo từng nhóm. Xác định nguồn trùng giữa các prefix lồng nhau để tránh cộng lặp chi phí. Tách usage lịch sử khỏi chi phí mới chưa biết.
4. Đọc controller.py tại a4544ef từ dòng 138 và lần theo allowlist, binding, session key, registry, validation và giới hạn một search query. Báo từng trở ngại code riêng với thiếu tài sản. Không vá để vượt kiểm. Không gọi nhóm khả thi về dữ liệu là READY.
5. Đề xuất tập nhỏ nhất có đối chứng và thay đổi đúng need nếu dữ liệu cho phép. Ghi lý do chọn và loại, scope ID, độ lệch chọn mẫu, số phiên và số candidate case. Đối chiếu độc lập các phép đếm và biên prefix. Không khởi chạy pilot.

## Điểm dừng chung

Main tổng hợp ba báo cáo trước khi quyết định tích hợp, chọn phạm vi hoặc cấp phép chạy thật. Chưa có quyền tự chuyển mốc kể cả khi mọi kiểm tra offline đạt.
