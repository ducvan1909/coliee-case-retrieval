# Prompt AG · Tạo tập tham chiếu độc lập mới cho Q2.2b

Chạy song song với Codex. Đọc AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md, [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 3, 5, 8 và [quy trình tham chiếu cũ](CM4_PROFILE_REFERENCE_AG.md) ở main `E:/Git/coliee-case-retrieval`. Chỉ xây và kiểm tập tham chiếu offline. Không xem code, fixture, dự đoán hay output Q2.2b. Không gọi extractor cũ hay mới. Không đưa ID, đáp án hoặc đường dẫn từng án cho Codex đang phát triển.

## Cách ly và lấy mẫu

1. Chỉ ghi dưới `pipeline_v2/reviews/cm4_profile_reference_q22b_20261217/` ở main. Dùng venv repo, corpus local và danh sách loại trừ kỹ thuật từ các audit cũ. Không sửa dữ liệu cũ, Git, Qdrant, production, pins, campaign hoặc snapshot. Không gọi inference, provider, retrieval mới, deploy hoặc prepare.
2. Trước khi gán nhãn, cố định phiên bản nguồn, seed, quy tắc phân tầng, chuẩn hóa, định nghĩa nhãn, cách chấm và quy tắc xử lý thiếu mẫu. Loại toàn bộ 120 án cũ, 514 ID lịch sử có trong corpus cùng các nguồn phát triển khác đã biết. Dùng hợp các tập ID, không cộng trùng. Ghi riêng ID ngoài corpus. Chặn trùng hash, bản khác của cùng án và near-duplicate 5-gram Jaccard ≥ 0,70 với tập loại trừ và giữa các án mới. Không bỏ so sánh chỉ vì khác độ dài. Công bố cách tokenize, số loại và phần chưa xác minh.
3. Mục tiêu đề xuất 120 án mới gồm 60 đại diện ngẫu nhiên và 60 thử thách. Chọn nhóm đại diện trước, giữ nguyên phân bố quan sát được. Nhóm khó ưu tiên hội đồng nhiều thẩm phán, tác giả khác thành viên, citation thật còn rõ, Indexed As, nhiều ngày, marker che một phần, chữ ký, footnote, quyết định bị kiện, tiếng Pháp và song ngữ thật. Dùng tín hiệu cấu trúc để tìm mẫu khó rồi kiểm văn bản. Tránh coi nhiều tên trong quotation là hội đồng. Ghi số ca thật từng nhóm, cho phép giao nhau. Thiếu dạng nào báo thiếu, không lấy lại án cũ hoặc trộn fixture tổng hợp vào tập độc lập.
4. Giữ nhật ký chọn, loại, lý do và số mẫu thực. Tách hoàn toàn hai nhóm khi báo cáo. Không tối ưu mẫu theo lỗi từng án của phiên bản đang chấm.

## Gán nhãn và kiểm tra

- Kiểm P0 từng án gồm case_name, decision_date, decision_year, court, judges, neutral_citation và reporter_citations. Kiểm thêm judgment_author, parties và language để phân tích chủ thể. Giữ trường P1 chưa xét ở unchecked. Dùng hai trục trạng thái như tập cũ. Không suy nội dung bị che hoặc điền từ nguồn ngoài.
- Lưu từng giá trị, nguyên văn tối thiểu, byte UTF-8 nửa mở, source_hash, version, chủ thể và lý do. Cho phép nhiều span tương đương hỗ trợ một giá trị. Phân biệt đúng giá trị nhưng khác vị trí với sai chủ thể. Tách năm dẫn xuất khỏi quan sát độc lập. Không suy hội đồng từ một chữ ký. Nếu chỉ biết người viết mà chưa biết đủ hội đồng, ghi mức kiểm tra tương ứng.
- Tạo hard negatives có span thật cho từng nhóm lỗi dễ nhầm. Ghi rõ có giá trị đúng để đối chiếu hay cần từ chối. Khi chấm sau này phải phân biệt né bẫy do bỏ sót với nhận đúng chủ thể.
- Kiểm chéo độc lập ít nhất 20% nếu có người hoặc agent thứ hai, gồm ca khó. Ghi đúng nguồn nhãn, ai kiểm, bất đồng và kết quả phân xử. Nếu chỉ tự kiểm lại, nêu rõ. Không gọi nhãn agent là gold chuyên gia. Giữ unresolved riêng.
- Kiểm checksum, nguồn, slice, Unicode, trường thiếu, trùng lặp, overlap split, conflict, vai trò và nhiều giá trị. Viết test validator cả ca lỗi. Chuẩn bị protocol cho cả hai phiên bản với cùng normalization, P/R/F1, exact set, abstention, sai chủ thể, suppression và evidence. Để N/A khi mẫu số bằng 0.

## Điểm dừng

Giao REPORT.md, SAMPLE_INVENTORY.csv, LABELS.jsonl, EVIDENCE.jsonl, HARD_NEGATIVES.csv, DISAGREEMENTS.csv, FIELD_COVERAGE.csv, INDEPENDENCE_CHECK.json, SCORING_PROTOCOL.json, VALIDATION.json, CHECKSUMS.sha256, script, test và hướng dẫn tái hiện. Tính checksum cả quy tắc, script và dữ liệu. Chỉ gửi tóm tắt quy mô, độ phủ, giới hạn, checksum và vị trí thư mục. Không sửa nhãn sau khi xem dự đoán. Không commit/push. **Dừng sau khi cố định tập mới. Chỉ chấm khi có commit Q2.2b cố định và được giao riêng.**
