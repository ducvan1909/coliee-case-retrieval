# Prompt AG · Tập tham chiếu định danh Case Profile độc lập

Chạy ngay song song với Q2.2 và R2. Không chờ code mới. Đọc AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md và [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2, 3, 5 và 8 ở `E:/Git/coliee-case-retrieval`. Nhiệm vụ là xây dựng tập kiểm chứng offline từ nguyên văn nguồn, độc lập với extractor đang phát triển. Đây là tập tham chiếu thủ công, không phải gold COLIEE hoặc campaign.

## Cách ly và phạm vi

- Chỉ ghi trong `pipeline_v2/reviews/cm4_profile_reference_offline_20261216/` tại main. Đọc corpus local và metadata kỹ thuật tối thiểu để xác minh nguồn. Không xem code, output, test, benchmark của Q2.2 hay dự đoán extractor cũ trước khi chốt nhãn. Không dùng model verdict, gold, tìm kiếm ngoài corpus hoặc nguồn khác để phục hồi trường đã bị che.
- Không sửa production, audit cũ, nguồn, Qdrant, Git, campaign, pins hoặc snapshot. Không gọi inference, provider, retrieval, deploy, chuẩn bị hoặc resume run. Dùng Python venv repo. Không in credential hay sao chép cả bản án vào báo cáo.
- Thư mục chứa đáp án không chuyển cho Codex đang xây extractor. Bàn giao tóm tắt về quy mô, độ phủ, giới hạn và checksum. Không gửi đáp án từng án cho nhánh phát triển trước khi cố định phiên bản Q2.2.

## 1. Lấy mẫu tái hiện được

Lập danh sách nguồn local đủ điều kiện theo case ID, source version, hash nguyên văn. Mục tiêu 120 bản án, có thể trong khoảng 100–200 tùy nguồn và khả năng kiểm thủ công. Nếu thiếu dữ liệu, công bố số thực và lý do. Chọn seed và quy tắc lấy mẫu trước khi gán nhãn. Tách tập ngẫu nhiên đại diện khỏi tập thử thách, báo riêng hai nhóm. Khử trùng hash và đánh dấu near-duplicate. Tránh đưa các phiên bản của một bản án vào hai nhóm đánh giá độc lập.

Bao phủ văn bản tiếng Anh, Pháp hoặc song ngữ nếu có, nguồn thiếu marker, header ngắn/dài, nhiều ngày hoặc thẩm phán, chữ ký, footnote, tên bị che, quotation lồng, quyết định hành chính và tố tụng cấp dưới. Chỉ dùng quy tắc cấu trúc đơn giản cho phân tầng, không dùng predictor đang đánh giá. Đánh dấu riêng các án đã xuất hiện trong audit cũ, fixture hoặc ca nghiên cứu. Tách chúng thành tập hồi quy, không tính là kiểm chứng độc lập. Ghi rõ nếu chưa loại được mọi mẫu trùng.

## 2. Gán nhãn từ nguyên văn

- P0 gồm case_name, decision_date, decision_year, court, judges, neutral_citation, reporter_citations. P1 gồm docket_number, parties, case_aliases, judgment_author, language, decision_type. Kiểm P0 cho từng án, ưu tiên P1 khi có căn cứ. Không gán unknown cho trường chưa kiểm.
- Tách trạng thái kiểm tra unchecked, partially_checked, checked và trạng thái giá trị explicit, inferred, suppressed, conflicting, unknown. Ghi giá trị chuẩn hóa và bằng chứng nguyên văn tối thiểu, khoảng byte UTF-8 nửa mở, nguồn, chủ thể, mức chắc chắn và lý do ngắn. Với nhiều giá trị hoặc xung đột, giữ bằng chứng riêng. Nguồn rỗng, bị che và trích dẫn của án khác cần được xử lý riêng.
- Phân biệt ngày quyết định với ngày xét xử, ngày ký, ngày quyết định bị khiếu kiện hoặc ngày của án được viện dẫn. Phân biệt thẩm phán, tác giả, người ký và người được trích lời. Không suy thẩm phán từ tên đương sự hay tự điền citation qua file khác. Đánh dấu ví dụ dễ nhầm chủ thể để kiểm tỷ lệ gán sai.
- Khi có thể, cho người kiểm thứ hai gán nhãn độc lập ít nhất 20% mẫu, gồm tiếng Pháp và ca khó. Nếu chỉ có một người, ghi rõ kiểm lại cùng người. Lưu bất đồng và cách xử lý. Đánh dấu unresolved nếu chưa thống nhất. Không gọi kết quả regex thuần túy là MANUALLY_VERIFIED.

## 3. Phân biệt đáp án host và thông tin hữu ích với model

Bảng annotation nội bộ giữ case ID, source_hash, version, offsets, raw value, phương pháp, người kiểm và lý do để kiểm chứng. Không đưa dữ liệu này vào ví dụ prompt hoặc bộ input dùng thử model. Với mỗi trường, ghi quyết định đối chiếu nào có thể được hỗ trợ, khi nào nên bỏ và khi nào phải cảnh báo mâu thuẫn. Không biến nhãn tham chiếu thành gợi ý cho selector.

Lập ma trận gồm tên trường, lợi ích đối chiếu, điều kiện hiển thị, nguy cơ nhầm chủ thể, xử lý uncertainty và ví dụ giả lập ngắn. Ngày đầy đủ thay năm lặp. Thông tin thiếu được bỏ trừ trường hợp cần cảnh báo. Ref minh họa là ID ngắn. Không đưa hash, offsets, provenance kỹ thuật, raw JSON, trạng thái kiểm tra, timestamps, điểm xếp hạng hay bảng ánh xạ vào ví dụ. Chỉ dùng fixture giả lập để minh họa, không dựng prompt từ đáp án thật.

## 4. Kiểm và cố định tập tham chiếu

Viết validator độc lập kiểm source hash, byte slice, UTF-8, giá trị gốc, vai trò, bằng chứng cho explicit/suppressed, xung đột, nhiều giá trị, trùng ID, giao nhau giữa tập hồi quy và độc lập. Phát hiện thiếu trường P0, span sai nguồn và normalization mất thông tin. Không mặc định mọi trường có một giá trị đúng. Test cả trường hợp xấu. Báo số được kiểm, chưa kiểm và lỗi chưa giải quyết.

Tạo REPORT.md, EXECUTIVE_SUMMARY.md, SAMPLE_INVENTORY.csv, LABELS.jsonl, EVIDENCE.jsonl, FIELD_COVERAGE.csv, HARD_NEGATIVES.csv, DISAGREEMENTS.csv, MODEL_FIELD_UTILITY.md, VALIDATION.json, CHECKSUMS.sha256, SCRIPTS/ và TESTS/. Tính checksum file dữ liệu, quy tắc lấy mẫu và hướng dẫn gán nhãn. Đây chỉ là checksum tham chiếu offline, không phải seal vận hành. Không sửa nhãn sau khi xem kết quả extractor. Nếu phát hiện lỗi nhãn sau này, tạo bản mới và lưu lý do.

Chuẩn bị quy tắc chấm theo field và nhóm ngôn ngữ cho lượt sau gồm precision, recall, F1, độ phủ, tỷ lệ gán nhầm chủ thể, suppressed/conflicting, độ đúng evidence, số trường từ chối và mẫu số. Phân biệt exact set với partial match cho danh sách. Không dùng unchecked làm âm. Báo không xác định khi mẫu số bằng 0.

Báo cáo tiếng Việt, lệnh tái hiện, kết quả test và giới hạn. **Dừng khi chốt tập tham chiếu.** Chỉ chấm extractor sau khi đã có commit Q2.2 cố định và được giao bước đối chiếu. Không commit/push.
