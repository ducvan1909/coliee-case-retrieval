# R3.6c · Đánh giá lựa chọn án sau khi bổ sung ngữ cảnh vào bước xếp hạng

**Dự thảo 25/12/2026. Chỉ được duyệt lập kế hoạch.** Các prompt dưới đây dùng sau khi có quyết định tương ứng. Không tạo campaign, chọn thêm dữ liệu, khóa pins, seal, triển khai transport hoặc gọi provider trong bước lập kế hoạch.

## Câu hỏi và thiết kế

Khi giữ nguyên lịch sử trước từng search query và cùng chính sách Review, thay danh sách kết quả BASELINE bằng CONTEXT có giúp chọn thêm candidate case đúng với căn cứ viện dẫn hợp lệ không? Theo dõi cả trường hợp mất lựa chọn đúng, thêm lựa chọn sai và tăng chi phí.

Dùng hai bộ kết quả đã khóa từ thử nghiệm reranking. CONTEXT bổ sung lập luận nguyên văn và tối đa hai đoạn hỗ trợ vào truy vấn khi xếp hạng. Không chạy lại retrieval hoặc reranker. Giữ khác biệt thực về thứ tự, đoạn văn và candidate case sau xếp hạng. Không ép hai danh sách giống nhau. Không đưa nhãn, tên mục tiêu, kết quả cũ hoặc gợi ý chẩn đoán vào input.

| Query case | Search query | Seq cuối trước admission | Runtime nguồn | BASELINE / CONTEXT | Chẩn đoán sau khóa kết quả |
|---|---:|---:|---|---:|---|
| 016438.txt | 5 | 723 | a250c88 | 10 / 10 | 033345 từ hạng 15 lên 3. Kiểm xem có được đọc, dẫn đúng và chọn không |
| 053591.txt | 3 | 385 | 638ebda | 10 / 10 | 038147 là đối chứng, kiểm bảo toàn quyết định và căn cứ |
| 053591.txt | 8 | 957 | 638ebda | 9 / 9 | 036378 vào Top 10 ở truy vấn khác vấn đề. Tách đúng ID khỏi đúng nhu cầu |

Sáu phiên, 29 lượt candidate case mỗi phương án. 58 là số khóa phiên và candidate case, không phải số án duy nhất hay số quyết định đã hoàn tất. Đối chiếu full ID, need, lineage, hash, byte offsets theo [R3.6a–b](CM4_R36AB_OFFLINE.md) và R351_PREFIX_CONDITIONS.csv. Đọc gói cm4_r34_need_coverage_20261222 và cm4_r351_prefix_reconciliation_20261222 khi thiết kế đánh giá. Chỉ bộ chấm truy cập nhãn. Không lấy thứ tự SQ làm khóa.

SQ8 giữ prefix lịch sử của chính nó, gồm kết luận lịch sử của SQ3. Không đưa event mới của SQ3 sang SQ8. Chỉ tính quyết định mới sau biên, báo riêng ảnh hưởng đã kế thừa. Ba nhóm được chọn để chẩn đoán theo kết quả trước nên không đại diện toàn COLIEE.

## Điều kiện trước khi đề nghị chạy thật

1. B2 đã đạt kiểm offline. Gói cm4_r36b_2_ag_validation_20261224 có bốn benchmark và 8/8 kịch bản lỗi. Kết quả ag_official_parity_20261225/RESULT.json của derived_hash_parity_v2 tại e7a16f8 xác minh 24 phiên, 84 bước, 42 cặp. Đó là bằng chứng tương đương từng bước. Kiểm riêng terminal của sáu workflow và đối soát 58 khóa. Nếu thiếu, đề xuất kiểm bổ sung bằng mock trước khi mở thật. Không suy ra quyền chạy từ operational_ready=false.
2. Dùng cold làm mốc. Xem báo cáo B3 khi có, kiểm đúng revision, parity, recovery, tổng thời gian gồm status, restart, RAM và tỷ lệ fallback. Chỉ chọn warm nếu đủ bằng chứng an toàn và có lợi thế trên lịch thực dùng. Khi không đủ chứng cứ cho warm, ưu tiên cold nếu đạt điều kiện. Dùng cùng backend cho cả hai phương án. Không mở B4. P1.2d không nằm trên đường bắt buộc và không tự đưa M1 vào pilot.
3. Xác minh khoảng cách giữa runner HTTP mock và transport thật. Kiểm renderer, schema, model/provider, token, quyền đọc, final fit, delivery, quyền cite, Source Gate, receipt, accounting và STOP. Cần cơ chế tách hẳn fixture và run thật, từ chối receipt mock trong run thật. Không chuyển cờ để dùng root fixture cho live. Nếu thiếu code, Codex chỉ triển khai trong phạm vi được duyệt sau này.
4. Giữ Review gốc, Case Profile và Advisory OFF, không thêm Targeted Read hay Cycle Detector thử nghiệm. Giữ model, tokenizer, policy, giới hạn token theo PLAN đã kiểm. Đối chiếu giới hạn request theo từng phiên và toàn gói với ngân sách kế thừa trước khi đề nghị duyệt. Không suy từ 58 khóa ra 58 request, không tự dùng cap của pilot khác. Không đặt trần USD mới. Chưa xác định hạn mức request mới trong bản này.

## Prompt dự kiến cho Codex Runtime · Chỉ sau khi duyệt phần code offline

Đọc AGENTS.md, CM4_CURRENT.md, kế hoạch này và bàn giao B2/B3. Xác định runner được chọn, full SHA và diff tối thiểu. Trước hết lập bảng chức năng đã có, bằng chứng terminal từng phiên và thiếu sót transport. Tận dụng tool cũ. Chỉ đề xuất hoặc sửa phần được giao trên nhánh riêng. Không sửa runtime lịch sử, pins, seal hay dữ liệu cũ.

Thiết kế CLI kiểm trước khi chạy và bộ chấm tách biệt. Kiểm bằng fixture sáu phiên, gồm tình huống hoàn tất, dở dang, candidate vắng mặt, nhiều đoạn cùng án, nhãn chéo nhu cầu, alias, timeout sau gửi, crash sau receipt, lỗi cleanup và STOP. Xác minh chống gửi trùng, reservation, quyền, trạng thái và cách tính điểm. Mỗi execute tối đa một request. Không gửi lại UNKNOWN. Dùng tester_advanced kiểm bản cuối. Bàn giao SHA, schema, REPORT, AG_HANDOFF, lệnh có placeholder, giới hạn và test. Dừng trước mọi bước vận hành thật.

## Prompt dự kiến cho AG · Chỉ sau khi duyệt phần vận hành tương ứng

Theo [runbook](../CM4_AG_RUNBOOK.md) và [giám sát](../CM4_AG_MONITORING.md). Kiểm full SHA, assets, prefix, runtime, quyền, queue và in-flight. Đối chiếu lịch sử để tránh gửi lại request đã có. Đề xuất lineage mới cho nhánh thử nghiệm chỉ khi có cơ chế được kiểm, không chạy lại query case từ đầu. Ghi bảng hạn mức còn lại, dự báo số lượt, thời gian, chi phí và cách dừng. Không có quyền execute mặc định từ preflight.

Sau duyệt live, chạy từng cặp trên root riêng, cùng điều kiện, một chủ điều phối. Đề xuất SQ3 đối chứng trước, sau đó SQ5 rồi SQ8. Đảo thứ tự BASELINE/CONTEXT giữa các cặp, ghi lịch trước khi chạy. Kiểm receipt đầu và state trước khi tiếp tục. Không xem điểm nhãn giữa chừng để đổi kế hoạch. Giám sát tiến triển theo need và candidate case. Dừng theo guard khi lỗi, lặp đã xác nhận, sai quyền, vượt hạn mức, UNKNOWN hoặc nguy cơ gửi trùng. Giữ artifact, in-flight, request ID và chi phí. Không vá, reset, mở rộng mẫu hay tự gửi lại.

## Cách chấm và quyết định

1. Khóa đầu ra trước khi nối nhãn. Lưu hash, revision và căn cứ cho từng quyết định. Phân biệt không có trong shortlist, có nhưng chưa đọc, đọc thiếu bằng chứng, không chọn, chọn, chưa kết luận và bị chặn. COMPLETE cần native conclude_search_query và registry khớp. Báo tỷ lệ hoàn tất trên 6 phiên và số cặp hoàn tất cả hai phía trên 3.
2. Đơn vị chính là từng cặp search query. Đếm TP và FP mới theo ID chính thức, khử trùng candidate case trong mỗi phiên. Đánh dấu riêng đúng nhu cầu theo bảng đối chiếu đã khóa và độ tin cậy. Với 036378, đúng ID ở SQ8 không tự động là đúng nhu cầu. Kiểm nguyên văn, chủ thể phát biểu, nguồn thực sự được dẫn và quyền cite. Mỗi kết luận đánh giá bằng chứng ghi rõ người hoặc phương pháp đánh giá và mức chưa chắc chắn.
3. Chỉ tính FN cục bộ khi có tập mục tiêu phù hợp được xác định trước cho search query. Không có gold chính thức theo SQ thì ghi rõ đây là đối chiếu nghiên cứu. Không lấy toàn bộ 12 nhãn của 5 query case làm mẫu số. Precision = TP/(TP+FP), Recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN). Mẫu số 0 ghi N/A. Báo từng cặp hoàn tất, kèm bảng đủ 6 phiên. Phiên dở giữ pending/UNKNOWN, không quy thành kết luận âm hoặc savings. Không so trực tiếp với F1 toàn pipeline.
4. Báo thời gian host, chờ provider, wall, token vào/ra/cache, request vật lý và logic, retry, lỗi, UNKNOWN, USD đã biết và reservation. Tách lịch sử 421 request gồm 3 retry, 1.787.459 input và 45.129 output token, khử trùng prefix SQ3 nằm trong SQ8. Báo chi phí mới theo từng phiên và trên mỗi kết luận hoàn tất. Không tính phần chưa biết bằng 0.
5. Đề xuất mở rộng đánh giá khi đủ ba cặp hoàn tất, có thêm ít nhất một quan hệ đúng nhu cầu với bằng chứng hợp lệ, không mất TP đã có và không tăng FP. Nếu kết quả trái chiều, báo từng trường hợp và chi phí để thảo luận. Thiếu cặp hoặc bằng chứng thì chưa kết luận. Không tự đổi mặc định với ba nhóm này.

Đầu ra dự kiến gồm bảng sáu phiên, 58 khóa, chênh lệch từng cặp, căn cứ từng lỗi, bảng tài nguyên và đề xuất tiếp theo. Cần quyết định riêng cho triển khai offline và cho phép vận hành thật.
