# Prompt AG · R2.7a đánh giá mù mức phù hợp của passage

Chạy song song với Codex. AG là điều phối viên, chịu trách nhiệm chuẩn bị dữ liệu và chấm kết quả sau khi khóa nhãn. Dùng main E:/Git/coliee-case-retrieval, đọc AGENTS.md, CM4_CURRENT.md, CASE_TERMINOLOGY.md và [kế hoạch](CM4_QUALITY_EXPERIMENTS_CODEX.md) mục 2, 6–8. Chỉ đọc lịch sử và artifact R2.5 tại commit `18327772dac28fac2de27b23b2d8fc40961dd132` của codex/retrieval-quality, thư mục pipeline_v2/reviews/cm4_quality_r2_5. Nếu nhánh tiến, dùng git show hoặc bản xuất cách ly. Không phụ thuộc kết quả R2.6.

## Phạm vi và cách ly

Chỉ ghi tại pipeline_v2/reviews/cm4_r27a_blind_passage_20261217/ trên main. Dùng Python venv repo. Không sửa Git, nguồn, code production, audit cũ, label, Qdrant, campaign, pins hoặc checkpoint. Không chạy retrieval, embedding, reranker mới, inference provider, deploy hoặc chuẩn bị run. Không gửi nguồn ra dịch vụ ngoài.

Điều phối viên có thể biết gold. Người chấm passage phải là người hoặc agent độc lập với ngữ cảnh mới, không thừa hưởng chat, kế hoạch hay báo cáo có đáp án. Chỉ cấp rubric và gói mù. Không chuyển toàn bộ prompt này cho người chấm. Nếu không cách ly được, hoàn tất bộ gói và kiểm leakage, đánh dấu phần chưa mù, không báo BLIND PASS.

## 1. Dựng mẫu và khóa quy tắc

- Điều phối viên kiểm DATA_MANIFEST, GOLD_JOURNEY, SEARCH_QUERY_QUALITY, PASSAGE_ALIGNMENT, RERANKER_DIAGNOSTICS, actual admissions và nguồn. Lập inventory đủ 86 search query. Tách Production, E1 ghép cặp và partial. Xác định mapping actual input tới need, search query, source hash, document và span. Không thay full document bằng preview. Không tự suy truncation hoặc ghép 13 mapping mơ hồ bằng text trùng nhau.
- Ưu tiên mọi đường gold đã chấm nhưng rớt Top 10 ở hai nhóm hoàn chỉnh, thêm đường gold trong Top 10 làm đối chứng. Kiểm kỹ 097343, 026334, 073772 và 030760. Với mỗi đường, lấy passage của cùng search query ở rank 1, 5, 10, ngay trên passage mục tiêu và gần nhất theo độ tương đồng từ vựng đã định trước. Gộp trùng ref nhưng giữ mapping. Thiếu thì ghi lý do. Không tạo document hoặc score giả cho án ngoài pool. Partial báo riêng.
- Chốt tiêu chí lấy mẫu, seed, thang chấm, quy tắc loại trùng và cách tính trước khi xem nhãn mới. Lưu mapping riêng ngoài gói mù. Ẩn ID file, thứ hạng, score, gold, TP/FN, verdict, cờ mục tiêu, tên cohort và gợi ý từ đường dẫn. Dùng mã ngẫu nhiên, trộn thứ tự. Bảo toàn tên, citation và nội dung vốn nằm trong văn bản. Không sửa byte gốc. Kiểm rò qua metadata, filename, thứ tự, kích thước nhóm và hướng dẫn.

## 2. Hai nhiệm vụ chấm tách biệt

1. Người dựng mô tả nhu cầu chỉ đọc query case, need và evidence cùng ngữ cảnh hợp lệ tại thời điểm đó. Ghi vấn đề pháp lý, mệnh đề cần kiểm, chủ thể, trích dẫn trực tiếp/lồng, phần bị che và chi tiết còn thiếu. Không xem candidate case, gold, rank hoặc kết quả. Khóa nội dung, refs và checksum trước khi ghép passage.
2. Người chấm chỉ nhận mã mù, văn bản câu hỏi và passage. So hai điều kiện dùng đầu vào truy vấn reranker lịch sử và mô tả nhu cầu đã khóa, cùng document. Dùng người chấm độc lập cho hai điều kiện nếu có thể. Nếu cùng người, đảo thứ tự và báo rủi ro nhớ nội dung. Không cho xem đồng thời đáp án hoặc nhãn cũ. Chấm lại độc lập ít nhất 20% nếu khả thi. Lưu bất đồng và cách xử lý trước khi mở mapping.

Rubric cho người chấm gồm 0 không liên quan, 1 cùng chủ đề, 2 có hỗ trợ một phần, 3 trực tiếp giải quyết mệnh đề cần kiểm. Tách riêng thiếu ngữ cảnh, không đủ căn cứ chấm, sai chủ thể, trích dẫn lồng, lập luận của các bên, quyết định đang bị xem xét và nhận định của tòa. Thiếu input ghi UNKNOWN. Mỗi nhãn cần đoạn trích ngắn hoặc vị trí trong document và lý do. Điểm liên quan không phải kết luận án được viện dẫn.

## 3. Khóa nhãn rồi mới phân tích

- Khóa SHA-256 hai bộ nhãn, rubric, packet, script và mapping trước unblind. Sau đó mới ghép rank, gold, outcome. Không sửa nhãn sau mở mapping. Báo số đã kiểm, không đủ dữ liệu và độ đồng thuận. Đối chiếu spans với byte nguồn.
- Tách trường hợp thiếu thông tin trong need, mất ngữ cảnh khi tạo input, passage không có lập luận cần tìm, passage tốt nhưng rank thấp, hoặc thiếu bằng chứng. Nếu cần xem đoạn tốt hơn trong cùng candidate case sau mở nhãn, ghi là phân tích bổ sung và giữ score UNKNOWN. Không dùng kết quả đó làm điểm chấm mù.
- Báo paired delta giữa hai điều kiện, số passage mục tiêu và đối chứng tăng/giảm/giữ, mẫu số, tỷ lệ UNKNOWN và từng nhóm. Không suy điểm reranker sẽ tăng từ đánh giá của agent. Không coi gold ngoài pool là lỗi reranker. Chọn tối đa một thử nghiệm tiếp theo và ghi rõ có cần rerank thật không.

Giao REPORT.md, SAMPLE_INVENTORY.csv, RUBRIC.md, QUERY_CONTEXT_LOCK.json, BLIND_LOCK.json, LEAKAGE_CHECK.json, ANNOTATIONS.jsonl, DISAGREEMENTS.csv, PAIRED_DELTA.csv, ROOT_CAUSES.csv, CHECKSUMS.sha256, script, tests và lệnh tái hiện. Giữ mapping, tài liệu gốc và dữ liệu lớn ở local. Báo giới hạn cách ly và phần không kiểm được. Không commit/push. **Dừng sau R2.7a.**
